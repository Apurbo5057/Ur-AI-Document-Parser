"""Reader B, path 3B of notebooks/reader_b_free_t4.ipynb: PaddleOCR-VL-1.6 through transformers in float32
(the T4 has no bfloat16). Same model, prompts, crop and image size as the notebook cell.

Run from the repo root: python reader_tf32.py RUN_LOG.json
"""
from __future__ import annotations

import glob
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_peak import GpuPeak, gpu_used_mib  # noqa: E402

idle = gpu_used_mib()
import torch  # noqa: E402
import transformers  # noqa: E402
from PIL import Image  # noqa: E402
from transformers import AutoModelForImageTextToText, AutoProcessor  # noqa: E402

MODEL = "PaddlePaddle/PaddleOCR-VL-1.6"
DTYPE = torch.float32          # T4: no bf16. float16 is faster; switch only if its output matches float32.
t0 = time.time()
# transformers 5 names this argument `dtype` (the notebook's `torch_dtype` is the old name), and its default is
# the checkpoint's own dtype (bf16), so the float32 cast is checked explicitly.
model = AutoModelForImageTextToText.from_pretrained(MODEL, dtype=DTYPE).to("cuda").eval()
if model.dtype != DTYPE:
    model = model.to(DTYPE)
processor = AutoProcessor.from_pretrained(MODEL)
load_seconds = time.time() - t0
generations = []


def run_task(image, prompt, max_new_tokens=4096):
    messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": prompt}]}]
    inputs = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=True,
        return_tensors="pt", images_kwargs={"size": {"shortest_edge": processor.image_processor.min_pixels,
                                                     "longest_edge": 1280 * 28 * 28}}).to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens)
    n_in = inputs["input_ids"].shape[-1]
    generations.append({"prompt": prompt, "new_tokens": int(out.shape[-1] - n_in), "max_new_tokens": max_new_tokens})
    return processor.decode(out[0][n_in:-1])


OUT_B = "vlm_out/paddleocr_vl_16_tf32"
os.makedirs(OUT_B, exist_ok=True)
images = sorted(glob.glob("vlm_in/*.png"))
torch.cuda.reset_peak_memory_stats()
with GpuPeak() as g:
    for img in images:
        page = Image.open(img).convert("RGB")
        top = page.crop((0, 0, page.width, int(page.height * 0.17)))   # title + unit line
        text = run_task(top, "OCR:", 512) + "\n\n" + run_task(page, "Table Recognition:")
        open(f"{OUT_B}/{pathlib.Path(img).stem}.md", "w", encoding="utf-8").write(text)
log = g.log(len(images), idle)
log.update(model=MODEL, dtype=str(model.dtype), load_seconds=round(load_seconds, 1), generations=generations,
           torch_max_allocated_mib=round(torch.cuda.max_memory_allocated() / 2**20),
           torch=torch.__version__, transformers=transformers.__version__)
pathlib.Path(sys.argv[1]).write_text(json.dumps(log, indent=1), encoding="utf-8")
print(json.dumps(log))
