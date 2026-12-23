"""Draw the Showcase's printed matter: the shelf cards, the finding cards and the ledger's pages (media only; Pillow).

    python -I Tools/showcase/make_textures.py      -> GameplayLint/ArtSource/generated/textures/*.png

T_CardNames     one cell per shelf item: the name of the asset it stands for (black = ink, white = paper);
T_CardFindings  one cell per finding of the recorded full scan: rule id and message, word for word from the report
                (archive_items.json); then one cell per rule (for the incremental view) and one for the stock warning;
T_LedgerPages   the open ledger: the tag dictionary with the eight tags of the file that mutation M2 deletes, struck out.
Type: Inter (SIL Open Font License, Tools/fonts).
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L  # noqa: E402

FONTS = os.path.join(HERE, "..", "fonts")
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "GameplayLint", "ArtSource", "generated", "textures"))


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def fit(draw, text, name, size, width):
    """The text in the largest size up to `size` that fits; long messages end in an ellipsis at 60 % of it."""
    f = font(name, size)
    while draw.textlength(text, font=f) > width and f.size > size * 0.6:
        f = font(name, f.size - 1)
    while draw.textlength(text, font=f) > width:
        text = text.rstrip("\u2026")[:-2] + "\u2026"
    return text, f


def names(items):
    w, h = 8192, 2048
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    cw, ch = w / L.CARD_TOP_COLS, h / L.CARD_TOP_ROWS
    f = font("Inter-SemiBold.ttf", 40)
    for i, item in enumerate(items):
        cx, cy = (i % L.CARD_TOP_COLS + 0.5) * cw, (i // L.CARD_TOP_COLS + 0.5) * ch
        d.text((cx, cy), item["asset"], font=f, fill=20, anchor="mm")
    img.save(os.path.join(OUT, "T_CardNames.png"))


def findings(items):
    w, h = 8192, 4096
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    cw, ch = w / L.CARD_RULE_COLS, h / L.CARD_RULE_ROWS
    rows = [(i["rule"], i["message"]) for i in items if i["rule"]]
    rows += [(r, "new finding after the change") for r in L.RULES] + [("Load warning", "unknown gameplay tag; the asset stays valid")]
    assert len(rows) <= L.CARD_RULE_COLS * L.CARD_RULE_ROWS
    for i, (rule, message) in enumerate(rows):
        x, y = (i % L.CARD_RULE_COLS + 0.5) * cw, (i // L.CARD_RULE_COLS) * ch
        text, f = fit(d, rule, "Inter-SemiBold.ttf", 74, cw - 60)
        d.text((x, y + ch * 0.35), text, font=f, fill=0, anchor="mm")
        text, f = fit(d, message, "Inter-Medium.ttf", 42, cw - 50)
        d.text((x, y + ch * 0.75), text, font=f, fill=0, anchor="mm")
    img.save(os.path.join(OUT, "T_CardFindings.png"))


def ledger():
    w, h = 3072, 2048
    rnd = random.Random(4)
    img = Image.new("RGB", (w, h), (232, 219, 190))
    d = ImageDraw.Draw(img)
    for _ in range(2600):                                   # foxing: small faint spots
        x, y, r = rnd.random() * w, rnd.random() * h, rnd.random() ** 3 * 9 + 1
        t = rnd.randint(4, 14)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(232 - t, 219 - t - 3, 190 - t - 6))
    ink, red, rule = (44, 32, 24), (170, 22, 18), (178, 160, 128)
    half = w // 2
    for page in (0, 1):
        x0, x1 = page * half + 150, (page + 1) * half - 150
        d.text(((x0 + x1) / 2, 170), "TAG DICTIONARY", font=font("Inter-SemiBold.ttf", 54), fill=ink, anchor="mm")
        d.text(((x0 + x1) / 2, 245), "Config / Tags / GLSeedRemovable.ini" if page else "Config / Tags / GLSeedPermanent.ini", font=font("Inter-Regular.ttf", 40), fill=ink, anchor="mm")
        d.line([x0, 300, x1, 300], fill=ink, width=5)
        f = font("Inter-Medium.ttf", 62)
        for k in range(8):
            y = 420 + k * 185
            d.line([x0, y + 78, x1, y + 78], fill=rule, width=3)
            d.text((x0 + 20, y), f"Fixture.Removable.{k:02d}" if page else f"Fixture.Tag.{k:02d}", font=f, fill=ink, anchor="lm")
            if page:
                d.line([x0, y + rnd.randint(-8, 8), x0 + 760, y + rnd.randint(-10, 10)], fill=red, width=11)
                d.text((x1 - 10, y), "deleted", font=font("Inter-Medium.ttf", 46), fill=red, anchor="rm")
    img.save(os.path.join(OUT, "T_LedgerPages.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    shelf = json.load(open(os.path.join(HERE, "archive_items.json"), encoding="utf-8"))["items"]
    names(shelf)
    findings(shelf)
    ledger()
    print("OK", os.listdir(OUT))
