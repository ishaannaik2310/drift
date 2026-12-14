"""Pinned, offline BGE inference. The adapter accepts plain text and returns unit vectors."""

from hashlib import file_digest, sha256
from pathlib import Path
from threading import Lock

from .corpus import canonical


MODEL_DIR = Path(".drift/bge-small-en-v1.5")
FILES = {
    "model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "tokenizer_config.json": "9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3",
}
DIMENSION = 384
MAX_TOKENS = 512
BATCH_SIZE = 16
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
CONFIG = {
    "model": "BAAI/bge-small-en-v1.5", "revision": "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
    "files": FILES, "tokenizers": "0.22.1", "ort": "1.23.2", "numpy": "2.2.6",
    "provider": "CPUExecutionProvider", "intra_threads": 4, "inter_threads": 1,
    "batch_size": BATCH_SIZE, "dimensions": DIMENSION, "token_limit": MAX_TOKENS,
    "truncation": "right, including special tokens", "padding": "batch right, [PAD]",
    "query_prefix": QUERY_PREFIX, "passage": "subject newline heading newline exact snippet",
    "pooling": "last hidden state, CLS at position zero", "normalization": "float32 L2",
}
FINGERPRINT = sha256(canonical(CONFIG).encode()).hexdigest()


class EmbeddingError(Exception):
    """Stable public error code."""


def passage_text(record):
    return "\n".join((record["subject"], record["heading"], record["snippet"]))


class BGE:
    fingerprint = FINGERPRINT
    dimension = DIMENSION
    max_tokens = MAX_TOKENS

    def __init__(self, model_dir=MODEL_DIR):
        try:
            import numpy as np
            import onnxruntime as ort
            import tokenizers
        except (ImportError, OSError) as exc:
            raise EmbeddingError("embedding_runtime_unavailable") from exc
        if (np.__version__, ort.__version__, tokenizers.__version__) != (
            CONFIG["numpy"], CONFIG["ort"], CONFIG["tokenizers"]
        ):
            raise EmbeddingError("embedding_runtime_incompatible")
        try:
            for name, expected in FILES.items():
                with (model_dir / name).open("rb") as f:
                    if file_digest(f, "sha256").hexdigest() != expected:
                        raise EmbeddingError("embedding_model_integrity")
            raw = tokenizers.Tokenizer.from_file(str(model_dir / "tokenizer.json"))
            raw.no_truncation()
            raw.no_padding()
            bounded = tokenizers.Tokenizer.from_str(raw.to_str())
            bounded.enable_truncation(MAX_TOKENS, direction="right")
            bounded.enable_padding(direction="right", pad_id=raw.token_to_id("[PAD]"), pad_token="[PAD]")
            options = ort.SessionOptions()
            options.intra_op_num_threads = CONFIG["intra_threads"]
            options.inter_op_num_threads = CONFIG["inter_threads"]
            options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            session = ort.InferenceSession(str(model_dir / "model.onnx"), sess_options=options,
                                           providers=["CPUExecutionProvider"])
        except OSError as exc:
            raise EmbeddingError("embedding_model_missing") from exc
        except EmbeddingError:
            raise
        except Exception as exc:
            raise EmbeddingError("embedding_model_incompatible") from exc
        self.inputs = {entry.name for entry in session.get_inputs()}
        outputs = session.get_outputs()
        if (not {"input_ids", "attention_mask"} <= self.inputs
                or self.inputs - {"input_ids", "attention_mask", "token_type_ids"}
                or len(outputs) != 1 or len(outputs[0].shape) != 3 or outputs[0].shape[-1] != DIMENSION):
            raise EmbeddingError("embedding_model_incompatible")
        self.raw, self.bounded, self.session, self.np = raw, bounded, session, np
        self.lock = Lock()

    def encode(self, texts, *, query=False):
        np = self.np
        if query:
            texts = [QUERY_PREFIX + text for text in texts]
        lengths = []
        batches = []
        with self.lock:
            for i in range(0, len(texts), BATCH_SIZE):
                chunk = texts[i:i + BATCH_SIZE]
                lengths.extend(len(e.ids) for e in self.raw.encode_batch(chunk))
                encoded = self.bounded.encode_batch(chunk)
                attributes = {"input_ids": "ids", "attention_mask": "attention_mask", "token_type_ids": "type_ids"}
                arrays = {name: np.asarray([getattr(e, attributes[name]) for e in encoded], dtype=np.int64)
                          for name in sorted(self.inputs)}
                try:
                    values, = self.session.run(None, arrays)
                except Exception as exc:
                    raise EmbeddingError("embedding_inference_failed") from exc
                cls = np.ascontiguousarray(values[:, 0, :], dtype=np.float32)
                norms = np.linalg.norm(cls, axis=1)
                if not np.all(np.isfinite(norms) & (norms > 0)):
                    raise EmbeddingError("embedding_invalid_output")
                batches.append(cls / norms[:, None])
        return (np.concatenate(batches) if batches else np.empty((0, DIMENSION), dtype=np.float32)), lengths
