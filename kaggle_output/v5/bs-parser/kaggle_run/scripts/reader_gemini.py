"""Reader B, path 3C of notebooks/reader_b_free_t4.ipynb: Gemini API free tier, as a frontier reference.

Reads the key from the GEMINI_API_KEY environment variable. The notebook asks the user to pick a model from
the list; unattended, the newest Pro model is tried first, then the newest Flash, until one call succeeds.
Run from the repo root: python reader_gemini.py RUN_LOG.json
"""
from __future__ import annotations

import glob
import json
import os
import pathlib
import re
import sys
import time

from google import genai
from google.genai import types

PROMPT = ("Transcribe the financial table on this page exactly as printed. First write the page title and the unit line "
          "(単位) as plain text, then output ONE HTML <table>. One <tr> per printed row, in order, including rows with no "
          "numbers. First <td> = the row label (keep leading full-width spaces for indentation); then one <td> per value column. "
          "Header row: the column headings with their dates. Copy every number character by character, including commas, △ and －. "
          "Never compute, correct, merge or skip anything.")
NAME = re.compile(r"models/gemini-(\d+(?:\.\d+)?)-(pro|flash)(-preview(?:-[\d-]+)?)?")

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
available = [m.name for m in client.models.list() if "gemini" in m.name]
candidates = sorted((n for n in available if NAME.fullmatch(n)),
                    key=lambda n: (-float(NAME.fullmatch(n)[1]), NAME.fullmatch(n)[2] != "pro", bool(NAME.fullmatch(n)[3])))
images = sorted(glob.glob("vlm_in/*.png"))
failed, texts, model = [], None, None
for model in candidates[:6]:
    try:
        t0 = time.time()
        texts = {}
        for img in images:
            resp = client.models.generate_content(model=model, contents=[
                types.Part.from_bytes(data=open(img, "rb").read(), mime_type="image/png"), PROMPT])
            if not resp.text:
                raise RuntimeError("empty response")
            texts[img] = resp.text
        seconds = time.time() - t0
        break
    except Exception as e:  # free tier: some models are not allowed or rate-limited
        failed.append({"model": model, "error": f"{type(e).__name__}: {str(e)[:300]}"})
        texts = None
log = {"available": available, "failed_attempts": failed, "gpu": "none (API)"}
if texts:
    OUT_C = "vlm_out/gemini"
    os.makedirs(OUT_C, exist_ok=True)
    for img, text in texts.items():
        open(f"{OUT_C}/{pathlib.Path(img).stem}.md", "w", encoding="utf-8").write(text)
    log.update(model=model, seconds_total=round(seconds, 1), seconds_per_page=round(seconds / max(len(images), 1), 2))
pathlib.Path(sys.argv[1]).write_text(json.dumps(log, indent=1), encoding="utf-8")
print(json.dumps(log)[:3000])
sys.exit(0 if texts else 1)
