"""Windows process counters and host paging activity for a single local run."""

import ctypes as ct
from ctypes import wintypes as w
import threading
import time


class Memory(ct.Structure):
    _fields_ = [("length", w.DWORD), ("load", w.DWORD)] + [
        (n, ct.c_ulonglong) for n in "total avail page availpage virt availvirt ext".split()]


class Counters(ct.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [
        (n, ct.c_size_t) for n in "peak_ws ws peak_pool pool peak_np np commit peak_commit private".split()]


class RawCounter(ct.Structure):
    _fields_ = [("status", w.DWORD), ("time", w.FILETIME), ("first", ct.c_longlong),
                ("second", ct.c_longlong), ("multi", w.DWORD)]


class Monitor:
    def __init__(self, runtime):
        self.runtime = runtime
        self.done = threading.Event()
        self.samples = []
        self.thread = threading.Thread(target=self.collect, daemon=True)
        self.query = w.HANDLE()
        self.counter = w.HANDLE()
        self.pdh = ct.windll.pdh

    def collect(self):
        counter_ok = (self.pdh.PdhOpenQueryW(None, 0, ct.byref(self.query)) == 0 and
                      self.pdh.PdhAddEnglishCounterW(self.query, r"\Memory\Pages Input/sec",
                                                     0, ct.byref(self.counter)) == 0)
        try:
            while True:
                m = Memory()
                m.length = ct.sizeof(m)
                if not ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(m)):
                    raise OSError("GlobalMemoryStatusEx")
                sample = {"t": time.monotonic(), "available": m.avail}
                p = self.runtime.proc
                c = Counters()
                if p and ct.windll.psapi.GetProcessMemoryInfo(w.HANDLE(int(p._handle)), ct.byref(c), ct.sizeof(c)):
                    sample.update(peak_ws=c.peak_ws, private=c.private, peak_commit=c.peak_commit, faults=c.faults)
                raw = RawCounter()
                if (counter_ok and self.pdh.PdhCollectQueryData(self.query) == 0 and
                        self.pdh.PdhGetRawCounterValue(self.counter, None, ct.byref(raw)) == 0
                        and raw.status in (0, 1)):
                    sample["host_pages_in"] = raw.first
                self.samples.append(sample)
                if self.done.wait(.2):
                    break
        finally:
            if self.query:
                self.pdh.PdhCloseQuery(self.query)

    def finish(self):
        self.done.set()
        self.thread.join()
        return self.samples
