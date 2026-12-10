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
from transformers import (AutoModelForImageTextToText, AutoProcessor, StoppingCriteria,  # noqa: E402
                          StoppingCriteriaList)

MODEL = "PaddlePaddle/PaddleOCR-VL-1.6"
DTYPE = torch.float32          # T4: no bf16. float16 is faster; switch only if its output matches float32.
MAX_SECONDS = 900              # cap per generate() call, so one stuck reading cannot use up the session
t0 = time.time()
# transformers 5 names this argument `dtype` (the notebook's `torch_dtype` is the old name), and its default is
# the checkpoint's own dtype (bf16), so the float32 cast is checked explicitly.
model = AutoModelForImageTextToText.from_pretrained(MODEL, dtype=DTYPE).to("cuda").eval()
if model.dtype != DTYPE:
    model = model.to(DTYPE)
processor = AutoProcessor.from_pretrained(MODEL)
# The model card reads `image_processor.min_pixels`; current transformers keeps it in size["shortest_edge"] instead.
_ip = processor.image_processor
MIN_PIXELS = getattr(_ip, "min_pixels", None) or (_ip.size["shortest_edge"] if isinstance(_ip.size, dict) else _ip.size.shortest_edge)
EOS = model.generation_config.eos_token_id
EOS = set(EOS if isinstance(EOS, list) else [EOS])
load_seconds = time.time() - t0
generations = []


class Progress(StoppingCriteria):
    """Never stops generation; prints the speed every 256 new tokens so the log shows progress."""

    def __init__(self, n_in: int):
        self.n_in, self.t0 = n_in, time.time()

    def __call__(self, input_ids, scores, **kwargs):
        n = input_ids.shape[-1] - self.n_in
        if n and n % 256 == 0:
            print(f"  {n} new tokens, {n / (time.time() - self.t0):.1f} tokens/s", flush=True)
        return torch.zeros(input_ids.shape[0], dtype=torch.bool, device=input_ids.device)


def run_task(image, prompt, max_new_tokens=4096):
    messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": prompt}]}]
    inputs = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=True,
        return_tensors="pt", images_kwargs={"size": {"shortest_edge": MIN_PIXELS,
                                                     "longest_edge": 1280 * 28 * 28}}).to(model.device)
    n_in = inputs["input_ids"].shape[-1]
    t = time.time()
    with torch.no_grad():
        # The checkpoint's generation_config.json sets use_cache=false. Without the KV cache every new token
        # re-reads the whole sequence (1,000+ image tokens): over an hour per page on a T4 in float32 (run 2).
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, use_cache=True, max_time=MAX_SECONDS,
                             stopping_criteria=StoppingCriteriaList([Progress(n_in)]))
    new = out[0][n_in:]
    ended_with_eos = len(new) > 0 and new[-1].item() in EOS
    grid = inputs.get("image_grid_thw")
    generations.append({"prompt": prompt, "input_tokens": int(n_in), "new_tokens": len(new),
                        "max_new_tokens": max_new_tokens, "seconds": round(time.time() - t, 1),
                        "ended_with_eos": ended_with_eos, "image_grid_thw": grid.tolist() if grid is not None else None})
    print(prompt, generations[-1], flush=True)
    return processor.decode(new[:-1] if ended_with_eos else new)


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
           min_pixels=MIN_PIXELS, max_pixels=1280 * 28 * 28, max_seconds_per_call=MAX_SECONDS,
           checkpoint_generation_use_cache=model.generation_config.use_cache,
           torch_max_allocated_mib=round(torch.cuda.max_memory_allocated() / 2**20),
           torch=torch.__version__, transformers=transformers.__version__)
pathlib.Path(sys.argv[1]).write_text(json.dumps(log, indent=1), encoding="utf-8")
print(json.dumps(log))
