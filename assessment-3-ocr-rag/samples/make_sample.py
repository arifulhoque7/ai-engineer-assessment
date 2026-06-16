"""Generate a sample PNG containing mixed Bangla + English text.

Renders text with PIL onto a white image so the demo has an OCR-able sample
without shipping any binary asset. Picks a Bangla-capable font if one is found
on the system; otherwise it falls back to the PIL default font and prints a
clear note that Bangla glyphs may render as boxes (in which case Tesseract `ben`
won't recover the Bangla — the English line still works for the demo).

Run:  python samples/make_sample.py
Output: samples/sample_invoice.png
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(__file__), "sample_invoice.png")

# Candidate Bangla-capable fonts across macOS / Linux installs.
FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Bangla MN.ttc",
    "/System/Library/Fonts/Bangla Sangam MN.ttc",
    "/Library/Fonts/Bangla MN.ttc",
    "/usr/share/fonts/truetype/lohit-bengali/Lohit-Bengali.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
    "/usr/share/fonts/truetype/Noto/NotoSansBengali-Regular.ttf",
]

LINES = [
    ("eng", "INVOICE  /  চালান"),
    ("eng", "Invoice No: INV-2026-0042      Date: 2026-06-16"),
    ("ben", "প্রতিষ্ঠানের নাম: ঢাকা ট্রেডার্স লিমিটেড"),
    ("ben", "গ্রাহকের নাম: রহিম উদ্দিন আহমেদ"),
    ("eng", "Description: Annual software subscription"),
    ("ben", "বিবরণ: বার্ষিক সফটওয়্যার সাবস্ক্রিপশন ফি"),
    ("eng", "Amount: 25,000 BDT     Status: PAID"),
    ("ben", "মোট পরিমাণ: পঁচিশ হাজার টাকা মাত্র।"),
    ("eng", "Thank you for your business."),
    ("ben", "আপনার সহযোগিতার জন্য ধন্যবাদ।"),
]


def _find_font(size: int):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size), path
            except Exception:
                continue
    return ImageFont.load_default(), None


def main():
    font, font_path = _find_font(28)
    if font_path:
        print(f"[sample] Using Bangla-capable font: {font_path}")
    else:
        print(
            "[sample] WARNING: no Bangla font found; using PIL default font. "
            "Bangla glyphs may render as boxes and not be recoverable by OCR. "
            "Install a Noto Bengali / Lohit Bengali font for a full bilingual sample."
        )

    width, line_h, margin = 1000, 46, 40
    height = margin * 2 + line_h * len(LINES)
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    y = margin
    for _lang, text in LINES:
        draw.text((margin, y), text, fill="black", font=font)
        y += line_h

    img.save(OUT)
    print(f"[sample] Wrote {OUT} ({width}x{height}).")


if __name__ == "__main__":
    main()
