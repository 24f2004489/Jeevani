"""Draws the technical pipeline diagram used in the README (white background PNG).

    python docs/make_diagrams.py   ->  docs/images/pipeline.png
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).parent / "images"
plt.rcParams["font.family"] = "DejaVu Sans"

INK = "#1c1917"
MUTED = "#57534e"
GREEN, GREEN_BG = "#15803d", "#ecfdf3"
ORANGE, ORANGE_BG = "#c2410c", "#fff4ea"
BLUE, BLUE_BG = "#1d4ed8", "#eef4ff"
PURPLE, PURPLE_BG = "#6d28d9", "#f4efff"
RED, RED_BG = "#b91c1c", "#fdecec"
GREY, GREY_BG = "#57534e", "#f5f5f4"


def box(ax, x, y, w, h, title, body="", edge=GREEN, fill=GREEN_BG, tsize=15, bsize=11.5, lw=2.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.22",
                                linewidth=lw, edgecolor=edge, facecolor=fill, zorder=2))
    if body:
        ax.text(x + w / 2, y + h - 0.42, title, ha="center", va="top", fontsize=tsize,
                fontweight="bold", color=edge, zorder=3)
        ax.text(x + w / 2, y + h - 0.95, body, ha="center", va="top", fontsize=bsize,
                color=INK, linespacing=1.45, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=tsize,
                fontweight="bold", color=edge, zorder=3)


def arrow(ax, a, b, color=MUTED, rad=0.0, lw=2.4, style="-|>", ls="-", label=None, lpos=0.5,
          loff=(0, 0.22), lsize=10.5, lcolor=None):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=22, linewidth=lw, color=color,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls, zorder=1,
                                 shrinkA=4, shrinkB=4))
    if label:
        mx = a[0] + (b[0] - a[0]) * lpos + loff[0]
        my = a[1] + (b[1] - a[1]) * lpos + loff[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=lsize, color=lcolor or color,
                style="italic", zorder=4,
                bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="none"))


def canvas(w, h):
    fig = plt.figure(figsize=(w, h), dpi=170, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w * 1.6)
    ax.set_ylim(0, h * 1.6)
    ax.axis("off")
    return fig, ax


# --------------------------------------------------------------------------- technical pipeline
def panel(ax, x, y, w, h, head, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.3",
                                linewidth=2.6, edgecolor=color, facecolor="white", zorder=1))
    ax.add_patch(FancyBboxPatch((x, y + h - 1.05), w, 1.05, boxstyle="round,pad=0,rounding_size=0.3",
                                linewidth=0, facecolor=color, zorder=1.5))
    ax.text(x + w / 2, y + h - 0.53, head, ha="center", va="center", fontsize=14.5, fontweight="bold",
            color="white", zorder=3)


PIPE_COLS = [
    ("1  VOICE IN", ORANGE, ORANGE_BG, [
        ("Caregiver speaks", "any of 22 Indian languages,\nmixed with English words"),
        ("Browser microphone", "voice-activity detection,\ninterrupt anytime (barge-in)"),
        ("16 kHz audio clip", "sent for each answer"),
    ]),
    ("2  SPEECH TO TEXT", PURPLE, PURPLE_BG, [
        ("Sarvam Saaras v3", "22 languages + auto-detect,\ncode-mixed speech"),
        ("Wispr Flow API", "optional; uses the question\njust asked as context"),
        ("Browser speech", "fallback with no API keys"),
    ]),
    ("3  UNDERSTAND", GREEN, GREEN_BG, [
        ("LLM: sarvam-105b", "yes / no / unsure, symptoms,\nlab values, consent, emergency"),
        ("Lexicon + lab rules", "local words in many languages;\nHb < 11 = anaemia"),
        ("HPO grounding", "map to 19,178 medical terms,\nkeep the family's own words"),
    ]),
    ("4  REASON", BLUE, BLUE_BG, [
        ("Knowledge base", "HPO + Orphanet: 4,355 diseases,\n~116k features with frequency"),
        ("Bayesian ranking", "partial matches up the HPO tree,\npenalty for 'absent' answers"),
        ("Next best question", "max information gain over top-20,\nonly things visible at home"),
    ]),
    ("5  SPEAK & RECORD", ORANGE, ORANGE_BG, [
        ("Question writer", "short yes/no question in\nthe family's language"),
        ("Sarvam Bulbul v3 voice", "11 native + 11 nearest-script\nlanguages"),
        ("Database + doctor brief", "timeline, top-3, tests,\nverbatim quotes, PDF"),
    ]),
]


def pipeline():
    fig, ax = canvas(18, 11)  # 28.8 x 17.6 units
    ax.text(14.4, 16.95, "Jeevani — technical pipeline", ha="center", fontsize=28, fontweight="bold", color=INK)
    ax.text(14.4, 16.3, "Every caregiver answer flows left to right; the best next question loops back to the family",
            ha="center", fontsize=13.5, color=MUTED)

    W, Y0, PH, GAP = 4.9, 6.9, 8.6, 0.88
    xs = [0.55 + i * (W + GAP) for i in range(5)]
    iw, ix, ih = W - 0.5, 0.25, 2.2
    for x, (head, c, f, items) in zip(xs, PIPE_COLS):
        panel(ax, x, Y0, W, PH, head, c)
        for j, (t, b) in enumerate(items):
            iy = Y0 + PH - 1.05 - 0.3 - (j + 1) * ih - j * 0.3
            box(ax, x + ix, iy, iw, ih, t, b, edge=c, fill=f, tsize=12.5, bsize=10.5, lw=1.6)
    for i in range(4):
        arrow(ax, (xs[i] + W + 0.05, Y0 + PH / 2), (xs[i + 1] - 0.05, Y0 + PH / 2), color=INK, lw=3.2)

    # loop back under the panels
    arrow(ax, (xs[4] + W / 2, Y0 - 0.05), (xs[0] + W / 2, Y0 - 0.05), color=ORANGE, rad=-0.075, lw=2.8,
          label="next turn: Jeevani speaks the question and listens again",
          lpos=0.5, loff=(0, -0.95), lsize=12.5, lcolor=ORANGE)

    # phone lane
    ly, lh = 2.85, 1.75
    ax.text(0.55, ly + lh + 0.3, "REAL PHONE CALLS   (ElevenLabs voice agent on an Exotel +91 number)",
            fontsize=12.5, fontweight="bold", color=MUTED)
    lane = [("Before dialling", "plan 4 best questions (step 4)"),
            ("Agent calls the family", "asks them in their language"),
            ("After the call", "transcript goes to step 3"),
            ("Brief updates", "same ranking and red flags")]
    lw_, lx = 6.3, [0.55 + i * 7.2 for i in range(4)]
    for k, (t, b) in enumerate(lane):
        box(ax, lx[k], ly, lw_, lh, t, b, edge=GREY, fill=GREY_BG, tsize=12, bsize=10.5, lw=1.6)
        if k < 3:
            arrow(ax, (lx[k] + lw_, ly + lh / 2), (lx[k + 1], ly + lh / 2), color=GREY, lw=2.4)

    box(ax, 0.55, 0.35, 10.2, 1.85, "Emergency rule (any step)",
        "danger words  ->  \"go to hospital / call 108 or 112\"  ->  red flag",
        edge=RED, fill=RED_BG, tsize=12.5, bsize=11)
    box(ax, 11.25, 0.35, 17.0, 1.85, "Tested on 1,000 real published patients (GA4GH phenopacket-store)",
        "right disease ranked #1 in 58.8% of cases, in the top 10 in 75.8%, out of 8,463 diseases",
        edge=GREY, fill=GREY_BG, tsize=12.5, bsize=11)
    fig.savefig(OUT / "pipeline.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    pipeline()
    print("wrote", OUT / "pipeline.png")
