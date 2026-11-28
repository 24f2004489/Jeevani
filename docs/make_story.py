"""Story banner from three AI-generated illustrations (FLUX.1-schnell via Hugging Face).

    python docs/make_story.py  ->  docs/story.png
"""
from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

D = Path(__file__).parent
INK, MUTED = "#1c1917", "#57534e"
PANELS = [
    ("img/before.png", "BEFORE", "#b91c1c",
     "5-7 years of hospital visits.\nA bag of paper reports, and the\nstory retold to every new doctor."),
    ("img/call.png", "EVERY WEEK", "#c2410c",
     "Jeevani calls her in her own language.\nShe just talks. No forms, no app,\nno reading needed."),
    ("img/doctor.png", "AT THE VISIT", "#15803d",
     "The doctor finally sees the whole story\non one page, with the likely rare\ndiseases and the test to confirm."),
]

fig = plt.figure(figsize=(18, 7.6), dpi=160, facecolor="white")
fig.text(0.5, 0.94, "One family's story, with Jeevani", ha="center", fontsize=27, fontweight="bold", color=INK)
fig.text(0.5, 0.885, "From years of searching to a doctor who sees the full picture",
         ha="center", fontsize=14, color=MUTED)
w, gap, left = 0.30, 0.02, 0.03
for i, (img, head, color, cap) in enumerate(PANELS):
    x = left + i * (w + gap)
    ax = fig.add_axes([x, 0.24, w, 0.58])
    ax.imshow(mpimg.imread(D / img))
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor(color); s.set_linewidth(4)
    fig.text(x + 0.012, 0.785, f" {i + 1}  {head} ", fontsize=14, fontweight="bold", color="white",
             va="center", bbox=dict(boxstyle="round,pad=0.35", facecolor=color, edgecolor="none"))
    fig.text(x + w / 2, 0.205, cap, ha="center", va="top", fontsize=13, color=INK, linespacing=1.45)
    if i < 2:
        fig.text(x + w + gap / 2, 0.53, "›", ha="center", va="center", fontsize=46, color=MUTED, fontweight="bold")
fig.text(0.985, 0.04, "Illustrations are AI-generated (FLUX.1). People shown are not real patients.",
         ha="right", fontsize=9, color="#a8a29e", style="italic")
fig.savefig(D / "story.png", facecolor="white", bbox_inches="tight", pad_inches=0.3)
print("wrote", D / "story.png")
