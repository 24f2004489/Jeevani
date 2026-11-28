"""Draws the two README diagrams as clean PNGs on a white background.

    python docs/make_diagrams.py   ->  docs/problem_solution_impact.png, docs/workflow.png, docs/pipeline.png
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).parent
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


def step_num(ax, x, y, n, color):
    ax.add_patch(Circle((x, y), 0.34, facecolor=color, edgecolor="white", linewidth=2.5, zorder=5))
    ax.text(x, y, str(n), ha="center", va="center", fontsize=14, fontweight="bold", color="white", zorder=6)


def canvas(w, h):
    fig = plt.figure(figsize=(w, h), dpi=170, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w * 1.6)
    ax.set_ylim(0, h * 1.6)
    ax.axis("off")
    return fig, ax


# --------------------------------------------------------------------------- 1. simple workflow
def workflow():
    fig, ax = canvas(16, 9)  # 25.6 x 14.4 units
    ax.text(12.8, 13.65, "Jeevani — how it works", ha="center", fontsize=28, fontweight="bold", color=INK)
    ax.text(12.8, 12.95, "A weekly phone check-in in the family's own language that builds the history a doctor needs",
            ha="center", fontsize=14, color=MUTED)

    W, H, Y = 4.6, 3.1, 5.9
    xs = [0.9, 7.0, 13.1, 19.2]
    steps = [
        ("Jeevani calls", "Every week, in the\nfamily's language\n(22 Indian languages)\nAny phone, no app", ORANGE, ORANGE_BG),
        ("Family just talks", "\"He had fever twice,\nhis legs hurt at night\"\nNo forms, no typing,\nno reading needed", ORANGE, ORANGE_BG),
        ("Jeevani understands", "Turns everyday words\ninto medical terms\nand compares with\n4,355 rare diseases", GREEN, GREEN_BG),
        ("Doctor gets a brief", "One page before the visit:\ntimeline, likely diseases,\ntests to confirm,\nfamily's own words", BLUE, BLUE_BG),
    ]
    for i, (x, (t, b, e, f)) in enumerate(zip(xs, steps)):
        box(ax, x, Y, W, H, t, b, edge=e, fill=f, tsize=16.5, bsize=12.5)
        step_num(ax, x + 0.15, Y + H - 0.1, i + 1, e)
    for i in range(3):
        arrow(ax, (xs[i] + W, Y + H / 2), (xs[i + 1], Y + H / 2), color=MUTED, lw=3)

    # learning loop (above the boxes, so nothing crosses it)
    arrow(ax, (xs[2] + W / 2, Y + H), (xs[0] + W / 2, Y + H), color=GREEN, rad=0.33, lw=2.6,
          label="Then asks the ONE next question that helps most   (e.g. \"Does he bruise easily?\")",
          lpos=0.5, loff=(0, 1.95), lsize=13, lcolor=GREEN)

    # emergency
    box(ax, 0.9, 1.0, 11.2, 2.2, "Danger words?   (\"not breathing\", \"fainted\")",
        "Jeevani immediately says: go to the nearest hospital\n"
        "or call 108 / 112  -  and raises a red flag for the doctor",
        edge=RED, fill=RED_BG, tsize=14, bsize=12)
    arrow(ax, (xs[1] + W / 2, Y), (xs[1] + W / 2 - 2.8, 3.2), color=RED, ls="--", lw=2.4)

    # promises
    box(ax, 13.1, 1.0, 11.6, 2.2, "Safe by design",
        "Asks permission first  •  never tells the family a disease name\n"
        "The doctor always decides  •  works on any basic phone",
        edge=GREY, fill=GREY_BG, tsize=14, bsize=12)
    fig.savefig(OUT / "workflow.png", facecolor="white")
    plt.close(fig)


# --------------------------------------------------------------------------- 2. technical pipeline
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


# --------------------------------------------------------------------------- 0. problem / solution / impact
def stat(ax, x, y, big, small, color, bsize=30):
    ax.text(x, y, big, ha="left", va="center", fontsize=bsize, fontweight="bold", color=color)
    ax.text(x, y - 0.72, small, ha="left", va="top", fontsize=12, color=INK, linespacing=1.35)


def hero():
    fig, ax = canvas(18, 9.5)  # 28.8 x 15.2 units
    ax.text(14.4, 14.45, "Jeevani: ending the rare-disease diagnosis wait in India", ha="center",
            fontsize=27, fontweight="bold", color=INK)
    ax.text(14.4, 13.7, "A weekly voice check-in, in the family's own language, that gives doctors the history they never had",
            ha="center", fontsize=14, color=MUTED)

    W, Y, H = 8.9, 3.35, 9.6
    xs = [0.55, 9.95, 19.35]
    heads = [("THE PROBLEM", RED), ("OUR SOLUTION", GREEN), ("THE IMPACT", BLUE)]
    for x, (h, c) in zip(xs, heads):
        panel(ax, x, Y, W, H, h, c)
    for i in range(2):
        arrow(ax, (xs[i] + W + 0.03, Y + H / 2), (xs[i + 1] - 0.03, Y + H / 2), color=INK, lw=3.4)

    # problem
    x = xs[0] + 0.55
    stat(ax, x, 11.0, "70 million", "Indians estimated to live with a rare disease", RED)
    stat(ax, x, 8.95, "5 - 7 years", "to get a diagnosis, often after visiting\n6+ hospitals", RED)
    stat(ax, x, 6.6, "10 minutes", "with each doctor, who sees scattered paper\nreports and no history", RED)
    ax.text(x, 4.35, "Most families live outside big cities, speak a regional\nlanguage and use a basic phone. Forms and apps\ndon't work for them.",
            ha="left", va="center", fontsize=11.5, color=MUTED, style="italic", linespacing=1.4)

    # solution
    x = xs[1] + 0.5
    sol = [("1", "A call every week", "in any of 22 Indian languages, on any phone"),
           ("2", "The family just talks", "\"He had fever twice, his legs hurt at night\""),
           ("3", "AI turns words into symptoms", "and compares them with 4,355 rare diseases"),
           ("4", "Asks the most useful next question", "the one that best narrows the possibilities"),
           ("5", "One-page brief for the doctor", "timeline, likely diseases, tests to confirm")]
    for k, (n, t, b) in enumerate(sol):
        yy = 11.15 - k * 1.48
        step_num(ax, x + 0.3, yy, n, GREEN)
        ax.text(x + 0.9, yy + 0.18, t, ha="left", va="center", fontsize=13.5, fontweight="bold", color=GREEN)
        ax.text(x + 0.9, yy - 0.38, b, ha="left", va="center", fontsize=11, color=INK)

    # impact
    x = xs[2] + 0.55
    stat(ax, x, 11.0, "Years  ->  months", "goal: from first call to the right\nconfirmatory test in under 6 months", BLUE, 25)
    stat(ax, x, 8.95, "58.8%", "right disease ranked #1, tested on 1,000\nreal published patients (top 10: 75.8%)", BLUE)
    stat(ax, x, 6.6, "Rs 50 lakh", "per patient of government support (NPRD 2021)\nopens up once a diagnosis is made", BLUE)
    ax.text(x, 4.35, "Fewer wasted hospital trips and tests for families.\nDoctors see the full picture, in the family's\nown words, before every visit.",
            ha="left", va="center", fontsize=11.5, color=MUTED, style="italic", linespacing=1.4)

    # timeline strip
    ax.text(0.55, 2.55, "Time to diagnosis", fontsize=12.5, fontweight="bold", color=MUTED)
    ax.add_patch(FancyBboxPatch((4.4, 2.25), 24.0, 0.6, boxstyle="round,pad=0,rounding_size=0.3",
                                facecolor=RED_BG, edgecolor=RED, linewidth=1.6))
    ax.text(16.4, 2.55, "Today: 5 - 7 years of repeated visits, lost reports and retold history",
            ha="center", va="center", fontsize=12, color=RED, fontweight="bold")
    ax.text(0.55, 1.25, "With Jeevani", fontsize=12.5, fontweight="bold", color=MUTED)
    ax.add_patch(FancyBboxPatch((4.4, 0.95), 4.0, 0.6, boxstyle="round,pad=0,rounding_size=0.3",
                                facecolor=GREEN_BG, edgecolor=GREEN, linewidth=1.6))
    ax.text(6.4, 1.25, "goal: < 6 months", ha="center", va="center", fontsize=12, color=GREEN, fontweight="bold")
    ax.text(8.8, 1.25, "weekly calls build the history, so the doctor can order the right test sooner",
            ha="left", va="center", fontsize=11.5, color=MUTED, style="italic")
    fig.savefig(OUT / "problem_solution_impact.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    hero()
    workflow()
    pipeline()
    print("wrote problem_solution_impact.png, workflow.png, pipeline.png in", OUT)
