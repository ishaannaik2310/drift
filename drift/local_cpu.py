"""Single-slot, offline llama.cpp process for a bounded qualification run."""

from contextlib import contextmanager
from hashlib import file_digest, sha256
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import threading
import time
import zipfile

from .generation import ModelFailure


ROOT = Path(".drift/artifacts")
MODEL = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
TAG = "b13171"
ARCHIVE = "llama-b13171-bin-win-cpu-x64.zip"
ARCHIVE_SHA = "5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef"


def sha_file(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def verify_runtime(root):
    try:
        if sha_file(root / MODEL) != MODEL_SHA or sha_file(root / ARCHIVE) != ARCHIVE_SHA:
            raise ModelFailure("artifact_integrity")
        with zipfile.ZipFile(root / ARCHIVE) as z:
            names = {n for n in z.namelist() if n.endswith(".dll") or n == "llama-server.exe"}
            live = {p.name for p in (root / TAG).iterdir() if p.suffix.lower() in (".exe", ".dll")}
            if live != names or any(sha_file(root / TAG / n) != sha256(z.read(n)).hexdigest() for n in names):
                raise ModelFailure("artifact_integrity")
    except (OSError, zipfile.BadZipFile) as exc:
        raise ModelFailure("model_unavailable") from exc


class LocalCPU:
    def __init__(self, config):
        self.cfg = config
        self.lock = threading.Lock()
        self.key = secrets.token_hex(24)
        self.proc = None

    def request(self, method, path, body, timeout):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            payload = json.dumps(body).encode() if body is not None else None
            conn.request(method, path, payload, {"Content-Type": "application/json", "Authorization": "Bearer " + self.key})
            res = conn.getresponse()
            data = res.read(65537)
            if res.status != 200 or len(data) > 65536:
                raise ModelFailure("runtime_response_error")
            return json.loads(data)
        finally:
            conn.close()

    @contextmanager
    def running(self, root=ROOT, *, log_path=None):
        verify_runtime(root)
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            self.port = reserve.getsockname()[1]
        c = self.cfg
        args = ["-m", str((root / MODEL).resolve()), "--host", "127.0.0.1", "--port", str(self.port),
                "-ngl", "0", "-c", str(c["context"]), "-n", str(c["max_tokens"]), "-t", str(c["threads"]),
                "-tb", str(c["threads"]), "-b", str(c["batch"]), "-ub", str(c["batch"]), "-np", "1",
                "--offline", "--no-ui", "--no-ui-mcp-proxy", "--no-cache-prompt", "--no-context-shift",
                "--cache-ram", "0", "--fit", "off"]
        self.args = args
        # Strip inherited runtime settings, including tool config and proxy/model credentials.
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "NUMBER_OF_PROCESSORS"}}
        log = log_path if log_path is not None else root.parent / "qualification-runtime.log"
        with log.open("wb") as out:
            start = time.perf_counter()
            self.proc = subprocess.Popen([str((root / TAG / "llama-server.exe").resolve()), *args, "--api-key", self.key],
                                         cwd=root / TAG, env=env, stdout=out, stderr=out,
                                         creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                while time.perf_counter() - start < c["startup_seconds"]:
                    if self.proc.poll() is not None:
                        raise ModelFailure("model_unavailable")
                    try:
                        self.request("GET", "/health", None, 1)
                        break
                    except (OSError, HTTPException, ModelFailure):
                        time.sleep(.1)
                else:
                    raise ModelFailure("startup_timeout")
                self.load_seconds = time.perf_counter() - start
                yield self
            finally:
                self.proc.kill()
                self.proc.wait(timeout=10)

    def complete(self, messages, *, schema=None):
        if not self.lock.acquire(blocking=False):
            raise ModelFailure("model_busy")
        expired = threading.Event()
        def expire():
            expired.set()
            self.proc.kill()
        timeout = self.cfg["request_seconds"]
        watchdog = threading.Timer(timeout, expire)
        try:
            watchdog.start()
            body = {"messages": messages, "temperature": 0, "seed": self.cfg["seed"], "stream": False,
                    "max_tokens": self.cfg["max_tokens"], "cache_prompt": False,
                    "response_format": {"type": "json_object"}}
            if schema is not None:
                body["response_format"]["schema"] = schema
            res = self.request("POST", "/v1/chat/completions", body, timeout)
            return res["choices"][0]["message"]["content"], res["timings"]
        except (OSError, HTTPException, KeyError, IndexError, ValueError, TypeError) as exc:
            if expired.is_set() or isinstance(exc, TimeoutError):
                self.proc.kill()
                raise ModelFailure("model_timeout") from exc
            raise ModelFailure("model_unavailable") from exc
        finally:
            watchdog.cancel()
            watchdog.join()
            self.lock.release()
