"""Draws docs/images/pipeline.png: the technical pipeline in the same visual style as problem.png and
solution.png (cream background, Jeevani leaf title, dark rounded pills, photo tiles cropped from solution.png).

    python docs/make_diagrams.py
Uses Windows fonts (Segoe UI / Georgia) when present, otherwise DejaVu.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

IMG = Path(__file__).parent / "images"
S = 2                      # supersampling factor
W, H = 2000, 1040          # final size

NAVY = (31, 45, 69)
SLATE = (63, 70, 82)
GREEN = (47, 93, 58)
TEAL = (44, 122, 107)
GOLD = (196, 132, 30)
RED = (153, 27, 27)
INK = (40, 40, 44)
MUTED = (105, 102, 98)
CREAM_TOP, CREAM_BOT = (248, 243, 236), (238, 229, 218)

FONTS = Path("C:/Windows/Fonts")


def font(name: str, size: int, fallback: str = "DejaVuSans.ttf") -> ImageFont.FreeTypeFont:
    for cand in (FONTS / name, Path(name), Path(fallback)):
        try:
            return ImageFont.truetype(str(cand), size * S)
        except OSError:
            continue
    return ImageFont.load_default()


F_SUB = font("segoeui.ttf", 27)
F_PILL = font("segoeuib.ttf", 25, "DejaVuSans-Bold.ttf")
F_ITEM = font("segoeuib.ttf", 19, "DejaVuSans-Bold.ttf")
F_DESC = font("segoeui.ttf", 16)
F_BADGE_T = font("segoeuib.ttf", 21, "DejaVuSans-Bold.ttf")
F_BADGE_D = font("segoeui.ttf", 17)
F_LOOP = font("segoeuib.ttf", 20, "DejaVuSans-Bold.ttf")
F_SYM = font("seguisym.ttf", 32)
F_CHEV = font("segoeuib.ttf", 54, "DejaVuSans-Bold.ttf")


def s(*v):
    return tuple(int(x * S) for x in v)


STAGES = [
    ("1", "Voice in", SLATE, (40, 300, 470, 620), [
        ("Family just talks", "any of 22 Indian languages, code-mixed"),
        ("Browser mic", "voice detection, interrupt anytime"),
        ("Real phone call", "ElevenLabs agent on Exotel +91"),
    ]),
    ("2", "Speech to text", TEAL, (560, 320, 770, 470), [
        ("Sarvam Saaras v3", "22 languages + auto-detect"),
        ("Wispr Flow API", "optional, uses call context"),
        ("Browser speech", "fallback when no keys are set"),
    ]),
    ("3", "Understand", GREEN, (770, 300, 1060, 500), [
        ("LLM: sarvam-105b", "answer, symptoms, labs, emergency"),
        ("Lexicon + lab rules", "local words; Hb < 11 = anaemia"),
        ("HPO grounding", "19,178 terms + family's own words"),
    ]),
    ("4", "Reason", NAVY, (598, 540, 1046, 752), [
        ("HPO + Orphanet", "4,355 rare diseases, ~116k features"),
        ("Bayesian ranking", "live differential, absent = penalty"),
        ("Next best question", "max information gain over top-20"),
    ]),
    ("5", "Speak & record", GOLD, (1430, 280, 1672, 560), [
        ("Question writer", "short yes/no in their language"),
        ("Sarvam Bulbul v3", "11 native + 11 nearest-script voices"),
        ("Doctor brief", "timeline, top-3, tests, PDF"),
    ]),
]


def rounded_image(im: Image.Image, size: tuple[int, int], radius: int, contain: bool = False) -> Image.Image:
    tw, th = size
    if contain:  # fit the whole crop, pad with its own edge colour
        sc = min(tw / im.width, th / im.height)
        fitted = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        im = Image.new("RGB", size, im.getpixel((im.width // 2, 4)))
        im.paste(fitted, ((tw - fitted.width) // 2, (th - fitted.height) // 2))
    sc = max(tw / im.width, th / im.height)
    im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1), Image.LANCZOS)
    left, top = (im.width - tw) // 2, (im.height - th) // 2
    im = im.crop((left, top, left + tw, top + th))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=radius, fill=255)
    out = Image.new("RGBA", size)
    out.paste(im, (0, 0), mask)
    return out


def shadowed_card(base: Image.Image, box, radius, fill=(255, 255, 255, 255), blur=14, alpha=60):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 8 * S, x1, y1 + 8 * S), radius=radius, fill=(60, 40, 20, alpha))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur * S)))
    ImageDraw.Draw(base).rounded_rectangle(box, radius=radius, fill=fill)


def pill(d: ImageDraw.ImageDraw, cx, cy, text, color, f=F_PILL, padx=26, h=48):
    tw = d.textlength(text, font=f)
    d.rounded_rectangle((cx - tw / 2 - padx * S, cy - h * S / 2, cx + tw / 2 + padx * S, cy + h * S / 2),
                        radius=h * S / 2, fill=color)
    d.text((cx, cy), text, font=f, fill="white", anchor="mm")


def main() -> None:
    src = Image.open(IMG / "solution.png").convert("RGB")
    canvas = Image.new("RGBA", s(W, H))
    g = ImageDraw.Draw(canvas)
    for y in range(canvas.height):  # warm cream gradient
        t = y / canvas.height
        g.line([(0, y), (canvas.width, y)],
               fill=tuple(int(a + (b - a) * t) for a, b in zip(CREAM_TOP, CREAM_BOT, strict=True)) + (255,))

    # header: the Jeevani leaf logo from solution.png + subtitle
    logo = src.crop((600, 10, 1090, 105))
    logo = logo.resize((int(logo.width * 0.9 * S), int(logo.height * 0.9 * S)), Image.LANCZOS)
    bg = logo.getpixel((3, 3))
    alpha = Image.new("L", logo.size)
    alpha.putdata([min(255, max(0, (sum(abs(a - b) for a, b in zip(px, bg, strict=True)) - 18) * 6))
                   for px in logo.getdata()])
    canvas.alpha_composite(Image.merge("RGBA", (*logo.split(), alpha)),
                           ((canvas.width - logo.width) // 2, 12 * S))
    d = ImageDraw.Draw(canvas)
    d.text((W * S / 2, 118 * S), "Technical pipeline: how a family's voice becomes a doctor's brief",
           font=F_SUB, fill=NAVY, anchor="mm")

    # stage cards
    cw, gap, top, ch = 352, 45, 168, 600
    left = (W - (5 * cw + 4 * gap)) / 2
    for i, (num, title, color, crop, items) in enumerate(STAGES):
        x0 = left + i * (cw + gap)
        shadowed_card(canvas, s(x0, top, x0 + cw, top + ch), radius=26 * S)
        tile = rounded_image(src.crop(crop), s(cw - 32, 220), 18 * S, contain=(num == "4"))
        canvas.alpha_composite(tile, s(x0 + 16, top + 62))
        d = ImageDraw.Draw(canvas)
        pill(d, (x0 + cw / 2) * S, (top + 34) * S, f"{num}.  {title}", color)
        y = top + 310
        for t, desc in items:
            d.ellipse(s(x0 + 24, y + 7, x0 + 36, y + 19), fill=color)
            d.text(s(x0 + 48, y), t, font=F_ITEM, fill=INK)
            d.text(s(x0 + 48, y + 30), desc, font=F_DESC, fill=MUTED)
            y += 94
        if i < 4:
            d.text(s(x0 + cw + gap / 2, top + 160), "›", font=F_CHEV, fill=NAVY, anchor="mm")

    # loop back: next turn
    d = ImageDraw.Draw(canvas)
    ly = top + ch + 44
    x_start, x_end = left + 4 * (cw + gap) + cw / 2, left + cw / 2
    for seg in ((x_start, top + ch + 4, x_start, ly), (x_start, ly, x_end, ly), (x_end, ly, x_end, top + ch + 20)):
        d.line(s(*seg), fill=GOLD, width=5 * S)
    d.polygon(s(x_end - 13, top + ch + 26, x_end + 13, top + ch + 26, x_end, top + ch + 6), fill=GOLD)
    msg = "Next turn: the best next question is spoken back to the family in about 2-5 seconds"
    tw = d.textlength(msg, font=F_LOOP) / S
    d.rounded_rectangle(s(W / 2 - tw / 2 - 24, ly - 22, W / 2 + tw / 2 + 24, ly + 22), radius=22 * S, fill=GOLD)
    d.text((W * S / 2, ly * S), msg, font=F_LOOP, fill="white", anchor="mm")

    # bottom badges (styled like the "Earlier Diagnosis" badge in solution.png)
    bw, bh, by = 600, 108, top + ch + 92
    bx = (W - (3 * bw + 2 * 30)) / 2
    badges = [("☎", SLATE, "Real phone calls", "ElevenLabs voice agent on an Exotel +91 number;\nplans the 4 best questions before dialling"),
              ("!", RED, "Safety on every turn", "consent first, never names a disease,\ndanger words -> 108 / 112 + red flag"),
              ("✓", GREEN, "Tested on 1,000 real patients", "right disease ranked #1 in 58.8% of cases,\ntop-10 in 75.8%, out of 8,463 diseases")]
    for k, (sym, color, t, desc) in enumerate(badges):
        x0 = bx + k * (bw + 30)
        shadowed_card(canvas, s(x0, by, x0 + bw, by + bh), radius=22 * S, fill=(255, 255, 255, 240), blur=10, alpha=45)
        d = ImageDraw.Draw(canvas)
        cx, cy = x0 + 58, by + bh / 2
        d.ellipse(s(cx - 34, cy - 34, cx + 34, cy + 34), fill=color)
        d.text((cx * S, cy * S), sym, font=F_CHEV if sym == "!" else F_SYM, fill="white", anchor="mm")
        d.text(s(x0 + 108, by + 18), t, font=F_BADGE_T, fill=NAVY)
        d.multiline_text(s(x0 + 108, by + 50), desc, font=F_BADGE_D, fill=MUTED, spacing=4 * S)

    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    out.save(IMG / "pipeline.png", optimize=True)
    print("wrote", IMG / "pipeline.png")


if __name__ == "__main__":
    main()
