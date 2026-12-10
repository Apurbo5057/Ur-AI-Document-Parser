"""Draw the verifier's view onto the page image: what a reviewer would see.

green  = every check this number takes part in holds
orange = in a failing check, but not a prime suspect
red    = prime suspect (re-read this cell first)
blue   = underlined in the source (on a correction notice: a corrected figure)
"""
from __future__ import annotations

import pdfplumber
from PIL import Image, ImageDraw


def draw(pdf_path: str, page_index: int, table: dict, report: dict, out_png: str,
         dpi: int = 150, caption: str | None = None) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        img = pdf.pages[page_index - 1].to_image(resolution=dpi).original.convert("RGB")
    s = dpi / 72
    d = ImageDraw.Draw(img)
    failing = {tuple(x) for c in report["checks"] if c["status"] == "fail"
               for x in c.get("cells", [[c["target"], c["column"]]] if "column" in c else [])}
    suspects = {(x["row"], x["column"]) for x in report["suspects"]}
    for r in table["rows"]:
        for col, cell in r["cells"].items():
            if not cell.get("bbox"):
                continue
            x0, y0, x1, y1 = (v * s for v in cell["bbox"])
            box = (x0 - 3, y0 - 2, x1 + 3, y1 + 2)
            color = (210, 30, 30) if (r["id"], col) in suspects else \
                (235, 140, 0) if (r["id"], col) in failing else (20, 150, 60)
            d.rectangle(box, outline=color, width=3 if color != (20, 150, 60) else 2)
            if cell.get("underlined"):
                d.rectangle((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), outline=(30, 90, 220), width=2)
    if caption:
        bar = Image.new("RGB", (img.width, 40), "white")
        ImageDraw.Draw(bar).text((12, 12), caption, fill=(0, 0, 0))
        canvas = Image.new("RGB", (img.width, img.height + 40), "white")
        canvas.paste(bar, (0, 0))
        canvas.paste(img, (0, 40))
        img = canvas
    img.save(out_png)
    return out_png
