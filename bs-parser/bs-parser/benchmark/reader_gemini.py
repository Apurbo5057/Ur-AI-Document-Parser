"""Frontier reference reader for the benchmark: a Gemini model on the same page images the other readers saw.

  GEMINI_API_KEY=... python benchmark/reader_gemini.py VLM_IN_DIR OUT_DIR [--model gemini-3.1-pro-preview] [--workers 4]

Sends every VLM_IN_DIR/<page>.png with the same transcription prompt as kaggle_run/scripts/reader_gemini.py and
writes OUT_DIR/<page>.md (the model's text, parsed later by benchmark/score.py like any other reader) and
OUT_DIR/run.json (model, seconds per page, tokens). Pages already in OUT_DIR are skipped, so a rate-limited run
can be resumed. It calls an API and needs no GPU.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import time
from concurrent.futures import ThreadPoolExecutor

from google import genai
from google.genai import types

PROMPT = ("Transcribe the financial table on this page exactly as printed. First write the page title and the unit line "
          "(単位) as plain text, then output ONE HTML <table>. One <tr> per printed row, in order, including rows with no "
          "numbers. First <td> = the row label (keep leading full-width spaces for indentation); then one <td> per value column. "
          "Header row: the column headings with their dates. Copy every number character by character, including commas, △ and －. "
          "Never compute, correct, merge or skip anything.")


def read_page(client, model: str, png: pathlib.Path, out: pathlib.Path, tries: int = 6) -> dict:
    config = types.GenerateContentConfig(media_resolution=types.MediaResolution.MEDIA_RESOLUTION_HIGH)
    for attempt in range(tries):
        try:
            t0 = time.time()
            resp = client.models.generate_content(model=model, config=config, contents=[
                types.Part.from_bytes(data=png.read_bytes(), mime_type="image/png"), PROMPT])
            if not resp.text:
                raise RuntimeError("empty response")
            (out / f"{png.stem}.md").write_text(resp.text, encoding="utf-8")
            usage = resp.usage_metadata
            return {"page": png.stem, "seconds": round(time.time() - t0, 1), "attempts": attempt + 1,
                    "input_tokens": usage.prompt_token_count, "output_tokens": usage.candidates_token_count,
                    "thinking_tokens": usage.thoughts_token_count}
        except Exception as e:  # rate limits and overloads: wait and retry; other errors will not go away
            error = f"{type(e).__name__}: {str(e)[:200]}"
            if not any(code in str(e)[:40] for code in ("429", "500", "503", "504")) and "empty" not in error:
                break
            time.sleep(min(60, 5 * 2 ** attempt))
    return {"page": png.stem, "error": error}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("vlm_in")
    ap.add_argument("out")
    ap.add_argument("--model", default="gemini-3.1-pro-preview")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="read only the first N pages (smoke test)")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pngs = sorted(pathlib.Path(a.vlm_in).glob("*.png"))
    todo = [p for p in pngs if not (out / f"{p.stem}.md").exists()][: a.limit or None]
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as pool:
        pages = list(pool.map(lambda p: read_page(client, a.model, p, out), todo))
    log_path = out / "run.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"model": a.model, "pages": []}
    log["pages"] = [p for p in log["pages"] if p["page"] not in {q["page"] for q in pages}] + pages
    done = [p for p in log["pages"] if "seconds" in p]
    log.update(pages_read=len(done), failed=[p for p in log["pages"] if "error" in p],
               seconds_per_page_mean=round(sum(p["seconds"] for p in done) / max(len(done), 1), 1),
               wall_seconds_last_run=round(time.time() - t0, 1), workers=a.workers)
    log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in log.items() if k != "pages"}, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
