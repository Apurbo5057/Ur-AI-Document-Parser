"""Wall time and peak GPU memory of a block, by polling nvidia-smi (works for any framework).

Same as the GpuPeak class in notebooks/reader_b_free_t4.ipynb, plus absolute numbers. The notebook's
`peak_gpu_mib` is the rise over what is in use when the block starts. The block starts after the model
is loaded, so that number leaves out the weights. `peak_used_mib` is everything in use at the peak;
minus `idle_before_reader_mib` it is the reader's whole footprint.
"""
from __future__ import annotations

import subprocess
import threading
import time


def gpu_used_mib() -> int:
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout.split()
    return sum(int(x) for x in out) if out else 0


def gpu_name() -> str:
    out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True)
    return ", ".join(line.strip() for line in out.stdout.splitlines() if line.strip()) or "none"


class GpuPeak:
    def __enter__(self):
        self.base, self.peak, self._stop = gpu_used_mib(), 0, False

        def poll():
            while not self._stop:
                self.peak = max(self.peak, gpu_used_mib())
                time.sleep(0.2)
        self._t = threading.Thread(target=poll, daemon=True)
        self._t.start()
        self.t0 = time.time()
        return self

    def __exit__(self, *exc):
        self.seconds = time.time() - self.t0
        self._stop = True
        self._t.join()
        self.peak_mib = max(0, self.peak - self.base)

    def log(self, pages: int, idle_mib: int) -> dict:
        return {"seconds_total": round(self.seconds, 1), "seconds_per_page": round(self.seconds / max(pages, 1), 2),
                "peak_gpu_mib": self.peak_mib, "peak_used_mib": self.peak, "used_at_start_mib": self.base,
                "idle_before_reader_mib": idle_mib, "gpu": gpu_name()}
