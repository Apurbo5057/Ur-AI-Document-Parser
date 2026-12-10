"""Reader B, path 3A of notebooks/reader_b_free_t4.ipynb: PaddleOCR-VL-1.6, official page-level pipeline.
Same calls as the notebook cell; the run log goes to a JSON file instead of a notebook variable.

Run from the repo root: python reader_paddle.py RUN_LOG.json
"""
from __future__ import annotations

import glob
import json
import os
import sys
import time
from importlib.metadata import version

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")   # skip the model-hoster connectivity check
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_peak import GpuPeak, gpu_used_mib  # noqa: E402

idle = gpu_used_mib()
import paddle  # noqa: E402
from paddleocr import PaddleOCRVL  # noqa: E402

OUT_A = "vlm_out/paddleocr_vl_16"
os.makedirs(OUT_A, exist_ok=True)
t0 = time.time()
pipeline = PaddleOCRVL(pipeline_version="v1.6")
images = sorted(glob.glob("vlm_in/*.png"))
_ = list(pipeline.predict(images[0]))          # warm-up (model download + compile), not timed
setup_seconds = time.time() - t0
with GpuPeak() as g:
    for img in images:
        for res in pipeline.predict(img):
            res.save_to_markdown(save_path=OUT_A)
            res.save_to_json(save_path=OUT_A)
log = g.log(len(images), idle)
log.update(pipeline_version="v1.6", setup_seconds_incl_download_and_warmup=round(setup_seconds, 1),
           device=paddle.device.get_device(), paddle=paddle.__version__, paddleocr=version("paddleocr"),
           paddle_cuda=paddle.version.cuda())
try:
    log["paddle_max_allocated_mib"] = round(paddle.device.cuda.max_memory_allocated() / 2**20)
except Exception as e:  # not every Paddle build exposes the allocator stats
    log["paddle_max_allocated_mib"] = f"n/a ({type(e).__name__})"
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(log, f, indent=1)
print(json.dumps(log))
