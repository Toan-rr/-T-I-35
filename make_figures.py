"""Ve bieu do cho bao cao tu bench/results/*.json -> docs/figures/*.pdf"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench" / "results"
FIG = ROOT / "docs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
BLUE, ORANGE, GREY = "#1d6fa5", "#e8730c", "#8a99ad"


def load(name):
    p = RES / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def fig_scaling():
    d = load("e3_scaling")
    if not d:
        return
    rows = d["rows"]
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    n = [r["n"] for r in rows]
    med = [r["fast_median"] for r in rows]
    lo = [r["fast_median"] - r["fast_q1"] for r in rows]
    hi = [r["fast_q3"] - r["fast_median"] for r in rows]
    ax[0].errorbar(n, med, yerr=[lo, hi], color=BLUE, marker="o", ms=3, capsize=2, label="bảng băm (sau tối ưu)")
    nn = [r["n"] for r in rows if "naive_median" in r]
    nm = [r["naive_median"] for r in rows if "naive_median" in r]
    ax[0].plot(nn, nm, color=ORANGE, marker="s", ms=3, label="so từng cặp (giáo trình)")
    ax[0].set_yscale("log")
    ax[0].set_xlabel("số biến n")
    ax[0].set_ylabel("thời gian giai đoạn gộp (s)")
    ax[0].legend(frameon=False)
    ax[1].plot(n, [r["primes"] for r in rows], color=BLUE, marker="o", ms=3, label="implicant nguyên tố")
    ax[1].plot(n, [r["minterms"] for r in rows], color=GREY, marker=".", label="minterm")
    ax[1].set_yscale("log")
    ax[1].set_xlabel("số biến n")
    ax[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "scaling.pdf")


def fig_mcnc():
    d = load("e2_mcnc")
    if not d:
        return
    rows = [r for r in d["rows"]]
    rows.sort(key=lambda r: r["es_literals"])
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    x = range(len(rows))
    w = 0.4
    ax.bar([i - w / 2 for i in x], [r["ls_literals"] for r in rows], w, color=BLUE, label="LogicSynth (từng đầu ra)")
    ax.bar([i + w / 2 for i in x], [r["es_literals"] for r in rows], w, color=ORANGE, label="Espresso (từng đầu ra)")
    ax.set_xticks(list(x))
    ax.set_xticklabels([r["name"] for r in rows], rotation=60, ha="right", fontsize=7)
    ax.set_yscale("log")
    ax.set_ylabel("tổng số từ tố")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "mcnc.pdf")


def fig_cover():
    d = load("e5_cover")
    if not d:
        return
    rows = d["rows"]
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    ratios = [r["greedy_lit"] / r["exact_lit"] for r in rows if r["certified"] and r["exact_lit"]]
    ax.hist(ratios, bins=20, color=BLUE)
    ax.set_xlabel("số từ tố tham lam / tối ưu")
    ax.set_ylabel("số hàm")
    fig.tight_layout()
    fig.savefig(FIG / "greedy_ratio.pdf")


def fig_lit_hist():
    d = load("e1_all4")
    if not d:
        return
    h = {int(k): v for k, v in d["histogram"].items()}
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    ks = sorted(h)
    ax.bar(ks, [h[k] for k in ks], color=BLUE)
    ax.set_xlabel("số từ tố của dạng tối thiểu")
    ax.set_ylabel("số hàm 4 biến")
    fig.tight_layout()
    fig.savefig(FIG / "all4_hist.pdf")


if __name__ == "__main__":
    for f in (fig_scaling, fig_mcnc, fig_cover, fig_lit_hist):
        f()
    print("xong:", sorted(p.name for p in FIG.glob("*.pdf")))
