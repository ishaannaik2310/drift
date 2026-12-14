"""Sample Windows process and host memory for offline retrieval measurements."""

from contextlib import contextmanager
from types import SimpleNamespace

from drift.winmetrics import Monitor


@contextmanager
def monitor_current():
    # GetCurrentProcess returns the Windows pseudo-handle -1.
    monitor = Monitor(SimpleNamespace(proc=SimpleNamespace(_handle=-1)))
    monitor.thread.start()
    samples = []
    try:
        yield samples
    finally:
        samples.extend(monitor.finish())


def memory_summary(samples):
    available = [s["available"] for s in samples if "available" in s]
    return {"samples": len(samples), "available_start": available[0] if available else None,
            "available_min": min(available, default=None),
            **{k: max((s[k] for s in samples if k in s), default=None)
               for k in ("peak_ws", "private", "peak_commit")}}
