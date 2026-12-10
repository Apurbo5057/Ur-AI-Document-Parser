"""Build the Kaggle notebooks from scripts/*.py: kernel/ (everything in the repo, on the sample and image-only
pages) and kernel_benchmark/ (the held-out TDnet benchmark in benchmark/).

Each script goes into a %%writefile cell, so a notebook alone shows all the code that ran.
  python build_notebook.py
  kaggle kernels push -p kernel             (needs the private dataset <user>/bs-parser-code with the repo)
  kaggle kernels push -p kernel_benchmark   (also needs <user>/bs-parser-tdnet-sample: pdf/ and xbrl/)
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
USER = "mosharafapurbo"
SLUG = "bs-parser-kaggle-run"
SCRIPTS = ["gpu_peak.py", "cpu_checks.py", "reader_tf32.py", "reader_paddle.py", "reader_gemini.py", "score_readers.py"]

INTRO = r'''
# bs-parser: full run on a free Kaggle T4

Runs everything in the repo without anyone at the keyboard, on Kaggle (GPU T4, Internet on). The repo is attached as a private dataset.

1. **CPU**: the unit tests; reader A (PDF text layer) on the sample page and its speed; the two overlay images;
   the verifier stress test (1,851 injected errors, compared with the committed `results/inject_errors.json`).
2. **Reader B** from `notebooks/reader_b_free_t4.ipynb`: PaddleOCR-VL-1.6 through transformers in float32 (path 3B),
   the official PaddleOCR-VL-1.6 pipeline (path 3A), and Gemini (path 3C, only if a `GEMINI_API_KEY` secret is attached).
3. **Scoring** (CPU): every reader is parsed, checked, scored against the answer key and arbitrated with reader A.

Everything lands in `results.zip` and `summary.json` (Output panel).

Changes from `reader_b_free_t4.ipynb`, all needed for an unattended run:
- The repo is found anywhere under `/kaggle/input` (folder or archive), not only as `bs-parser.zip` one level down.
- Each reader runs as its own script (the `%%writefile` cells). A crash or library conflict in one cannot stop the rest,
  the GPU is empty when the next one starts, and no "restart session" is needed after installing.
- Both 3B and 3A run (the notebook runs 3B only if 3A fails), and 3B runs first, because installing PaddlePaddle
  replaces CUDA libraries that PyTorch uses.
- After installing PaddlePaddle, torch's own versions of those libraries are put back: PaddleOCR imports torch
  (through modelscope), and with Paddle's older NCCL torch does not load (`undefined symbol: ncclCommShrink`, run 1).
- 3B passes `dtype=float32` (transformers 5's name for `torch_dtype`; by default it would load the bf16 checkpoint
  as bf16) and checks the result. It reads the minimum image size from `image_processor.size["shortest_edge"]`:
  current transformers has no `image_processor.min_pixels` (run 1 failed on it).
- 3B calls `generate(..., use_cache=True)`. The checkpoint's `generation_config.json` turns the KV cache off, so
  every new token re-reads the whole sequence (1,000+ image tokens); on a T4 in float32 that ran for over an hour
  (run 2). Each call is also capped at 15 minutes and prints its speed.
- 3C picks its model itself (newest Pro, then Flash) instead of asking.
- Output is shown live (run 2 printed a step only when it ended); the 3-minute stress test can be switched off
  (`RUN_STRESS_TEST`).
- Reader B also reads the image-only pages in `data/extra/` (no text layer, so no reader A); each page is checked
  with identities found from its own numbers (`bsparse/generic.py`) and scored against `data/gold/<page>.gold.json`.
- GPU memory is logged as in the notebook (rise during the timed loop, which leaves out the weights) and also as the absolute peak.
- If the PaddleOCR run fails on `safetensors`, Paddle's own safetensors build (mentioned on the model card) is installed and the run retried once.
'''

SETUP = r'''
# 1. Get the repo from the attached dataset (a folder or an archive, at any depth under /kaggle/input)
import glob, json, os, pathlib, platform, shutil, signal, subprocess, sys, threading, time
from importlib.metadata import version
os.environ["PYTHONUNBUFFERED"] = "1"   # child scripts print straight into this log


def find_repo():
    def walk(top):
        for root, _, _ in os.walk(top):
            if os.path.isfile(os.path.join(root, "bsparse", "__init__.py")):
                return root
    found = walk("/kaggle/input")
    archives = [] if found else sorted(glob.glob("/kaggle/input/**/*.zip", recursive=True)
                                      + glob.glob("/kaggle/input/**/*.tar*", recursive=True))
    for arc in archives:
        shutil.unpack_archive(arc, "/tmp/unpacked")
        found = walk("/tmp/unpacked")
        if found:
            break
    if not found:
        raise FileNotFoundError("no bsparse/__init__.py under /kaggle/input: attach the bs-parser dataset")
    return found


REPO, S = "/kaggle/working/bs-parser", "/kaggle/working/run_scripts"
src = find_repo()
shutil.rmtree(REPO, ignore_errors=True)
shutil.copytree(src, REPO, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
os.makedirs(S, exist_ok=True)
os.chdir(REPO)
RUN = pathlib.Path("results/kaggle_run")
(RUN / "runs").mkdir(parents=True, exist_ok=True)
STEPS = {}
READER_TIMEOUT = 3600                  # seconds per image reader step


def sh(cmd, name=None, timeout=None):
    """Run a shell command, show its output live and log it. Never raises: one failed step must not stop the others."""
    t0, lines, killed = time.time(), [], []
    p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                         start_new_session=True)

    def kill():
        killed.append(True)
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    timer = threading.Timer(timeout, kill) if timeout else None
    if timer:
        timer.start()
    print(f"$ {cmd}", flush=True)
    for line in p.stdout:
        lines.append(line)
        if not any(bar in line for bar in ("━━", "it/s]", "s/it]")):   # download and progress bars go to the file only
            print(line, end="", flush=True)
    code = p.wait()
    if timer:
        timer.cancel()
    out, secs = "".join(lines), round(time.time() - t0, 1)
    if killed:
        out, code = out + f"\nTIMEOUT after {timeout} s", -9
    if name:
        (RUN / f"{name}.log").write_text(f"$ {cmd}\n{out}", encoding="utf-8")
        STEPS[name] = {"exit_code": code, "seconds": secs, **({"tail": out[-1500:]} if code else {})}
        (RUN / "steps.json").write_text(json.dumps(STEPS, indent=1), encoding="utf-8")
    print(f"[exit {code} after {secs} s]", flush=True)
    return code, out


def show(path, limit=6000):
    p = pathlib.Path(path)
    print(p.read_text(encoding="utf-8")[:limit] if p.exists() else f"(missing: {path})")


def ver(pkg):
    try:
        return version(pkg)
    except Exception:
        return None


print("repo:", src, "->", REPO)
sh(f"{sys.executable} -m pip install -q pdfplumber apted pytest", "pip_cpu", timeout=900)
sh("nvidia-smi")
ENV = {"python": sys.version.split()[0], "platform": platform.platform(), "cpus": os.cpu_count(),
       "gpu": subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader",
                             shell=True, capture_output=True, text=True).stdout.strip().splitlines(),
       "packages": {p: ver(p) for p in ("pdfplumber", "pypdfium2", "pillow", "apted", "pytest", "numpy", "torch", "transformers")}}
(RUN / "env.json").write_text(json.dumps(ENV, indent=1), encoding="utf-8")
print(ENV)
'''

SCRIPTS_MD = r'''
## Scripts
Each reader and each CPU stage is a plain script, so it runs in its own process. The comments at the top of each say which notebook cell it comes from.
'''

CPU = r'''
# 2. CPU: unit tests, reader A (PDF text layer) on the sample page, speed, overlays, and the verifier stress test
RUN_STRESS_TEST = True    # ~3 min; must still reproduce results/inject_errors.json exactly (regression check)
STEPS_CPU = "tests reader_a speed overlays" + (" stress_test" if RUN_STRESS_TEST else "")
sh(f"{sys.executable} {S}/cpu_checks.py {RUN} {STEPS_CPU}", "cpu_checks", timeout=5400)
show(RUN / "cpu_checks.json", 8000)
'''

RENDER = r'''
# 3. Render the PDF pages to PNG at 200 dpi (same images for every reader)
import pdfplumber
PDF = "data/sample/balance_sheet_after_correction.pdf"   # later: loop over the benchmark pages
pathlib.Path("vlm_in").mkdir(exist_ok=True)
with pdfplumber.open(PDF) as pdf:
    for i, page in enumerate(pdf.pages, 1):
        page.to_image(resolution=200).save(f"vlm_in/p{i}.png")
for img in sorted(glob.glob("data/extra/*.png")):   # image-only pages: no PDF text layer, so no reader A
    shutil.copy(img, "vlm_in/")
print(sorted(os.listdir("vlm_in")))
'''

READER_3B = r'''
# 4a. Reader B through transformers in float32 (notebook path 3B). It runs before 3A because installing
#     PaddlePaddle replaces CUDA libraries that PyTorch uses.
sh(f"{sys.executable} -m pip install -q 'transformers>=5.0.0'", "pip_transformers", timeout=1200)
sh(f"{sys.executable} {S}/reader_tf32.py {RUN}/runs/paddleocr_vl_16_tf32.run.json", "reader_tf32", timeout=READER_TIMEOUT)
show(RUN / "runs/paddleocr_vl_16_tf32.run.json")
'''

READER_3A = r'''
# 4b. Reader B, official PaddleOCR-VL-1.6 page-level pipeline (notebook path 3A); install commands from the model card
def nvidia_libs():
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    return dict(line.split("==", 1) for line in freeze.splitlines() if line.lower().startswith("nvidia-") and "==" in line)


TORCH_LIBS = nvidia_libs()
PIP_PADDLE = f"{sys.executable} -m pip install -q paddlepaddle-gpu==3.2.1 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/"
if sh(PIP_PADDLE, "pip_paddle", timeout=2400)[0] != 0:   # the Paddle index may not carry every dependency
    sh(PIP_PADDLE + " --extra-index-url https://pypi.org/simple", "pip_paddle_retry", timeout=2400)
sh(f"{sys.executable} -m pip install -q -U 'paddleocr[doc-parser]>=3.6.0'", "pip_paddleocr", timeout=1800)
# PaddlePaddle pins older CUDA libraries (cuDNN, NCCL, ...). PaddleOCR imports torch (through modelscope), and torch
# fails to load with the older NCCL, so put back torch's versions: same major versions, which are backward compatible.
now = nvidia_libs()
downgraded = {name: v for name, v in TORCH_LIBS.items() if now.get(name) != v}
print("restoring torch's CUDA libraries:", downgraded)
if downgraded:
    sh(f"{sys.executable} -m pip install -q --no-deps " + " ".join(f"{n}=={v}" for n, v in downgraded.items()),
       "pip_restore_cuda_libs", timeout=1800)
RUN_3A = f"{sys.executable} {S}/reader_paddle.py {RUN}/runs/paddleocr_vl_16.run.json"
code, out = sh(RUN_3A, "reader_paddle", timeout=READER_TIMEOUT)
if code != 0 and "safetensors" in out.lower():   # the model card asks for Paddle's own safetensors build
    sh(f"{sys.executable} -m pip install -q https://paddle-whl.bj.bcebos.com/nightly/cu126/safetensors/"
       "safetensors-0.6.2.dev0-cp38-abi3-linux_x86_64.whl", "pip_safetensors", timeout=600)
    sh(RUN_3A, "reader_paddle_retry", timeout=READER_TIMEOUT)
show(RUN / "runs/paddleocr_vl_16.run.json")
sh("find vlm_out -maxdepth 3 | head -50")
'''

READER_3C = r'''
# 4c. Optional: Gemini API free tier (notebook path 3C). Needs a GEMINI_API_KEY secret attached to this notebook.
try:
    from kaggle_secrets import UserSecretsClient
    os.environ["GEMINI_API_KEY"] = UserSecretsClient().get_secret("GEMINI_API_KEY")
except Exception as e:
    STEPS["reader_gemini"] = {"skipped": f"no GEMINI_API_KEY secret attached ({type(e).__name__})"}
    print("3C skipped:", STEPS["reader_gemini"]["skipped"])
if os.environ.get("GEMINI_API_KEY"):
    sh(f"{sys.executable} -m pip install -q google-genai", "pip_genai", timeout=600)
    sh(f"{sys.executable} {S}/reader_gemini.py {RUN}/runs/gemini.run.json", "reader_gemini", timeout=1800)
    del os.environ["GEMINI_API_KEY"]
'''

SCORE = r'''
# 5. Parse, verify, score and arbitrate every reader (CPU): the notebook's CLI calls, plus TEDS, each reader's own
#    verdict, and the score after arbitration with reader A
sh(f"{sys.executable} {S}/score_readers.py {RUN}/runs results/summary.json", "score_readers", timeout=1800)
show("results/summary.json", 15000)
'''

PACK = r'''
# 6. Everything in one file (also browsable in the Output panel)
import zipfile
(RUN / "steps.json").write_text(json.dumps(STEPS, indent=1), encoding="utf-8")
with zipfile.ZipFile("/kaggle/working/results.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for top in ("results", "vlm_out", "vlm_in"):
        for p in sorted(pathlib.Path(top).rglob("*")):
            if p.is_file():
                z.write(p)
if os.path.exists("results/summary.json"):
    shutil.copy("results/summary.json", "/kaggle/working/summary.json")
print(json.dumps(STEPS, indent=1))
'''


BENCH_INTRO = r'''
# bs-parser benchmark: balance-sheet pages from recent TDnet earnings releases

A held-out test. 30 earnings releases (決算短信) were drawn at random, with a fixed seed, from TDnet's last month
(`benchmark/collect.py`, `benchmark/manifest.json`): 20 JP GAAP consolidated, 5 JP GAAP non-consolidated,
5 IFRS. The answer keys come from each filer's own inline XBRL (`benchmark/xbrl_key.py`), made by no reader
and no model. Every reader reads every balance-sheet page: reader A (PDF text layer, CPU), and on a free T4
PaddleOCR-VL-1.6 through transformers (3B) and its official pipeline (3A); 3A is then arbitrated with reader A
(`benchmark/score.py`). Nothing in the parser was changed after seeing these pages.
'''

BENCH_DATA = r'''
# 2. The TDnet sample (PDFs and XBRL zips): a second private dataset
def find_data():
    for root, dirs, _ in os.walk("/kaggle/input"):
        if {"pdf", "xbrl"} <= set(dirs):
            return root
    raise FileNotFoundError("attach the bs-parser-tdnet-sample dataset (folders pdf/ and xbrl/)")


DATA = find_data()
READER_TIMEOUT = 7200                  # about 50 pages per image reader
print("data:", DATA, len(os.listdir(f"{DATA}/pdf")), "PDFs,", len(os.listdir(f"{DATA}/xbrl")), "XBRL archives")
'''

BENCH_KEYS = r'''
# 3. Answer keys from the filers' inline XBRL, one per balance-sheet page (benchmark/xbrl_key.py)
KEYS = "results/benchmark/keys"
sh(f"{sys.executable} benchmark/xbrl_key.py {DATA} {KEYS}", "bench_keys", timeout=1800)
PAGES = json.load(open(f"{KEYS}/pages.json", encoding="utf-8"))
print(len(PAGES["pages"]), "pages; keys that failed:", PAGES["failed"])
'''

BENCH_RENDER = r'''
# 4. Render every balance-sheet page to PNG at 200 dpi (the same images for every image reader)
import pdfplumber
pathlib.Path("vlm_in").mkdir(exist_ok=True)
for p in PAGES["pages"]:
    with pdfplumber.open(f"{DATA}/pdf/{p['doc']}.pdf") as pdf:
        pdf.pages[p["page"] - 1].to_image(resolution=200).save(f"vlm_in/{p['doc']}_p{p['page']}.png")
print(len(os.listdir("vlm_in")), "page images")
'''

BENCH_SCORE = r'''
# 6. Reader A on every page; every image reader's output parsed and checked; 3A arbitrated with A; all scored
sh(f"{sys.executable} benchmark/score.py {DATA} {KEYS} vlm_out results/benchmark", "bench_score", timeout=3600)
show("results/benchmark/report.md", 30000)
'''

BENCH_PACK = r'''
# 7. Everything in one file (also browsable in the Output panel)
import zipfile
(RUN / "steps.json").write_text(json.dumps(STEPS, indent=1), encoding="utf-8")
with zipfile.ZipFile("/kaggle/working/benchmark_results.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for top in ("results", "vlm_out"):
        for p in sorted(pathlib.Path(top).rglob("*")):
            if p.is_file():
                z.write(p)
for f in ("summary.json", "report.md"):
    if os.path.exists(f"results/benchmark/{f}"):
        shutil.copy(f"results/benchmark/{f}", f"/kaggle/working/benchmark_{f}")
print(json.dumps(STEPS, indent=1))
'''

KERNELS = {  # slug: (output folder, private datasets it reads)
    SLUG: ("kernel", [f"{USER}/bs-parser-code"]),
    "bs-parser-benchmark": ("kernel_benchmark", [f"{USER}/bs-parser-code", f"{USER}/bs-parser-tdnet-sample"]),
}


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip()}


def code(text: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip()}


def scripts(names: list[str]) -> list[dict]:
    return [code(f"%%writefile /kaggle/working/run_scripts/{name}\n" + (HERE / "scripts" / name).read_text(encoding="utf-8"))
            for name in names]


def build(slug: str) -> Path:
    if slug == SLUG:   # everything in the repo, on the sample page and the image-only pages
        cells = [md(INTRO), code(SETUP), md(SCRIPTS_MD)] + scripts(SCRIPTS)
        cells += [code(c) for c in (CPU, RENDER, READER_3B, READER_3A, READER_3C, SCORE, PACK)]
    else:              # the held-out benchmark (benchmark/)
        cells = [md(BENCH_INTRO), code(SETUP), code(BENCH_DATA), md(SCRIPTS_MD)]
        cells += scripts(["gpu_peak.py", "reader_tf32.py", "reader_paddle.py"])
        cells += [code(c) for c in (BENCH_KEYS, BENCH_RENDER, READER_3B, READER_3A, BENCH_SCORE, BENCH_PACK)]
    nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 4,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}}}
    folder, datasets = KERNELS[slug]
    meta = {"id": f"{USER}/{slug}", "title": slug.replace("-", " "), "code_file": f"{slug}.ipynb",
            "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": True,
            "enable_tpu": False, "enable_internet": True, "machine_shape": "NvidiaTeslaT4",
            "dataset_sources": datasets, "competition_sources": [], "kernel_sources": [], "model_sources": []}
    out = HERE / folder
    out.mkdir(exist_ok=True)
    (out / f"{slug}.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    for slug in KERNELS:
        print("wrote", build(slug))
