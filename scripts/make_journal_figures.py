"""Regenerate every paper figure from results/results.json in one journal style.

Springer artwork rules applied here:
  * figures drawn at final print width (84 mm single column, 174 mm full width),
    so lettering is true size: Arial, 8 pt text, 7 pt ticks;
  * line widths >= 0.5 pt; legends placed outside the plotting area;
  * no in-figure titles (the caption carries the title); multi-panel figures
    are lettered (a), (b), (c);
  * each protocol keeps the same colour, marker and line style in every figure,
    and series stay distinguishable in greyscale through marker/line style;
  * FigN.eps (vector) for separate upload and FigN.png at 600 dpi for embedding.

Usage:  python scripts/make_journal_figures.py [out_dir]
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results", "results.json")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "paper", "submission_figures")

MM = 1 / 25.4
SINGLE = 84 * MM
DOUBLE = 174 * MM

PROTOCOLS = ["uniform", "fixed_gwg", "fixed_confined", "adaptive_gwg"]
LABEL = {
    "uniform": "Uniform Random Gossip",
    "fixed_gwg": "Fixed GWG",
    "fixed_confined": "Fixed GWG (region-confined)",
    "adaptive_gwg": "Adaptive-GWG",
}
# Colour-blind-safe, and each colour has a clearly different greyscale lightness
# (approx. L* 85 / 70 / 52 / 24) so bars stay distinguishable in black-and-white print.
COLOR = {
    "uniform": "#D4D4D4",
    "fixed_gwg": "#7FB3E0",
    "fixed_confined": "#C65F1D",
    "adaptive_gwg": "#1F3864",
}
LINE = {"uniform": ":", "fixed_gwg": "--", "fixed_confined": "-.", "adaptive_gwg": "-"}
MARKER = {"uniform": "o", "fixed_gwg": "s", "fixed_confined": "^", "adaptive_gwg": "D"}
EDGE = "#333333"

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#E3E3E3",
    "grid.linewidth": 0.5,
    "axes.axisbelow": True,
    "lines.linewidth": 1.1,
    "lines.markersize": 4,
    "errorbar.capsize": 2,
    "legend.frameon": False,
    "legend.handlelength": 2.6,
    "legend.columnspacing": 1.2,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})


def load():
    with open(RESULTS, encoding="utf8") as f:
        return json.load(f)


def save(fig, name):
    """Write FigN.eps (vector, fonts embedded; Springer's preferred format) and
    FigN.png (600 dpi, RGB) for embedding in the Word manuscript."""
    os.makedirs(OUT, exist_ok=True)
    num = int(name[3:5])
    fig.savefig(os.path.join(OUT, f"Fig{num}.png"), dpi=600, bbox_inches="tight", pad_inches=0.02)
    fig.savefig(os.path.join(OUT, f"Fig{num}.eps"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def legend_above(fig_or_ax, handles=None, labels=None, ncol=2, y=1.0):
    """Legend in its own band above the axes, never over the data."""
    kw = dict(loc="lower center", ncol=ncol, bbox_to_anchor=(0.5, y), borderaxespad=0.2)
    if handles is not None:
        return fig_or_ax.legend(handles, labels, **kw)
    return fig_or_ax.legend(**kw)


def proto_bars(ax, groups, values, errs=None, width=0.2):
    x = np.arange(len(groups))
    for k, p in enumerate(PROTOCOLS):
        ax.bar(x + (k - 1.5) * width, values[p], width,
               yerr=None if errs is None else errs[p],
               color=COLOR[p], edgecolor=EDGE, linewidth=0.5, label=LABEL[p],
               error_kw=dict(elinewidth=0.6, ecolor="black", capthick=0.6))
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    ax.tick_params(axis="x", length=0)
    return x


def proto_line(ax, x, y, p, err=None, markevery=None, **kw):
    style = dict(color=COLOR[p] if p != "uniform" else "#7A7A7A",
                 linestyle=LINE[p], marker=MARKER[p], label=LABEL[p],
                 markeredgecolor="white" if p == "adaptive_gwg" else None,
                 markeredgewidth=0.4, markevery=markevery)
    style.update(kw)
    if err is not None:
        ax.errorbar(x, y, yerr=err, elinewidth=0.6, capthick=0.6, **style)
    else:
        ax.plot(x, y, **style)


def line_color(p):
    return COLOR[p] if p != "uniform" else "#7A7A7A"


# ---------------------------------------------------------------- figures
def fig1_convergence(r):
    ns = ["100", "500", "1000"]
    fig, axes = plt.subplots(1, 3, figsize=(DOUBLE, 2.25), sharey=True)
    for i, (ax, n) in enumerate(zip(axes, ns)):
        for p in PROTOCOLS:
            c = r["main"][n][p]["macro_curve"]
            ax.plot(np.arange(1, len(c) + 1), c, color=line_color(p), linestyle=LINE[p],
                    linewidth=1.4 if p == "adaptive_gwg" else 1.0,
                    label=LABEL[p], zorder={"adaptive_gwg": 3, "fixed_confined": 4}.get(p, 2))
        ax.axhline(5, color="black", linestyle=(0, (1, 2)), linewidth=0.6, zorder=1)
        ax.set_yscale("log")
        ax.set_xlim(0, 150)
        ax.set_xticks([0, 25, 50, 75, 100, 125, 150])
        ax.set_xlabel("Gossip round")
        ax.set_title(f"({'abc'[i]}) N = {n}", loc="left")
        ax.grid(True, axis="both", which="major")
    axes[0].set_ylabel("Per-region macro MAPE (%)")
    axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    axes[0].yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    axes[0].set_yticks([2, 5, 10, 20, 40])
    h, l = axes[0].get_legend_handles_labels()
    h.append(matplotlib.lines.Line2D([], [], color="black", linestyle=(0, (1, 2)), linewidth=0.6))
    l.append("5% convergence threshold")
    fig.tight_layout(w_pad=1.0)
    fig.legend(h, l, loc="lower center", ncol=5, bbox_to_anchor=(0.5, 1.0), handlelength=2.4)
    save(fig, "fig01_convergence")


def fig2_final_mape(r):
    ns = ["100", "500", "1000"]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    vals = {p: [r["main"][n][p]["macro_mape"] for n in ns] for p in PROTOCOLS}
    errs = {p: [r["main"][n][p]["macro_mape_ci95"] for n in ns] for p in PROTOCOLS}
    proto_bars(ax, ns, vals, errs)
    ax.set_xlabel("Fleet size N")
    ax.set_ylabel("Final per-region macro MAPE (%)")
    ax.set_ylim(0, 35)
    legend_above(ax, ncol=2)
    save(fig, "fig02_final_mape")


def fig3_attribution(r):
    ns = ["100", "500", "1000"]
    conf, adapt = [], []
    for n in ns:
        m = r["main"][n]
        f, c, a = (m[k]["macro_mape"] for k in ("fixed_gwg", "fixed_confined", "adaptive_gwg"))
        conf.append(100 * (f - c) / f)
        adapt.append(100 * (c - a) / c)
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    x = np.arange(len(ns))
    w = 0.34
    b1 = ax.bar(x - w / 2, conf, w, color=COLOR["fixed_confined"], edgecolor=EDGE, linewidth=0.5,
                label="Region-confined peer selection")
    b2 = ax.bar(x + w / 2, adapt, w, color=COLOR["adaptive_gwg"], edgecolor=EDGE, linewidth=0.5,
                label="Adaptive region management")
    for bars in (b1, b2):
        for b in bars:
            v = b.get_height()
            ax.annotate(f"{v:+.1f}".replace("-", "−"), (b.get_x() + b.get_width() / 2, v),
                        xytext=(0, 2 if v >= 0 else -2), textcoords="offset points",
                        ha="center", va="bottom" if v >= 0 else "top", fontsize=7)
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(ns)
    ax.tick_params(axis="x", length=0)
    ax.set_xlabel("Fleet size N")
    ax.set_ylabel("Macro MAPE reduction (%)")
    ax.set_ylim(-10, 68)
    legend_above(ax, ncol=2)
    save(fig, "fig03_attribution")


def fig4_forest(r):
    rows = []
    for n in ("100", "500", "1000"):
        s = r["ablation_significance"][n]["adaptation"]
        rows.append((f"N = {n}\n(random walk)", -s["mean_diff"], s["ci95"]))
    s = r["road_ablation_significance"]["1000"]["adaptation"]
    rows.append(("N = 1000\n(road-constrained)", -s["mean_diff"], s["ci95"]))
    fig, ax = plt.subplots(figsize=(SINGLE, 2.3))
    y = np.arange(len(rows))[::-1]
    for yi, (_, m, ci) in zip(y, rows):
        sig = abs(m) > ci
        ax.errorbar(m, yi, xerr=ci, fmt="o", color="black", elinewidth=0.8, capthick=0.8, capsize=3,
                    markersize=5, markerfacecolor=COLOR["fixed_confined"] if sig else "white",
                    markeredgecolor="black", markeredgewidth=0.8)
    ax.axvline(0, color="black", linewidth=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels([lab for lab, _, _ in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Paired difference, Adaptive-GWG − fixed-confined\n"
                  "(macro MAPE points; positive = adaptation worse)")
    ax.grid(True, axis="x")
    ax.grid(False, axis="y")
    ax.set_ylim(-0.6, len(rows) - 0.4)
    h = [matplotlib.lines.Line2D([], [], marker="o", linestyle="", markerfacecolor="white",
                                 markeredgecolor="black", markersize=5),
         matplotlib.lines.Line2D([], [], marker="o", linestyle="", markerfacecolor=COLOR["fixed_confined"],
                                 markeredgecolor="black", markersize=5)]
    legend_above(ax, h, ["95% CI includes zero", "95% CI excludes zero"], ncol=2)
    save(fig, "fig04_paired_significance")


def fig5_hop(r):
    ns = ["100", "500", "1000"]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    vals = {p: [r["main"][n][p]["avg_hop_m"] for n in ns] for p in PROTOCOLS}
    errs = {p: [r["main"][n][p]["avg_hop_m_ci95"] for n in ns] for p in PROTOCOLS}
    proto_bars(ax, ns, vals, errs)
    ax.set_xlabel("Fleet size N")
    ax.set_ylabel("Mean hop distance (m)")
    ax.set_ylim(0, 600)
    legend_above(ax, ncol=2)
    save(fig, "fig05_hop_distance")


def fig6_bytes(r):
    ns = ["100", "500", "1000"]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
    vals = {p: [r["main"][n][p]["bytes_per_node"] / 1000 for n in ns] for p in PROTOCOLS}
    x = proto_bars(ax, ns, vals)
    for k, p in enumerate(PROTOCOLS):
        for xi, v in zip(x, vals[p]):
            ax.text(xi + (k - 1.5) * 0.2, v + 0.12, f"{v:.3f}", rotation=90,
                    ha="center", va="bottom", fontsize=6)
    ax.set_xlabel("Fleet size N")
    ax.set_ylabel("Bytes per vehicle (kB)")
    ax.set_ylim(0, 8.2)
    legend_above(ax, ncol=2)
    save(fig, "fig06_bytes_per_vehicle")


def fig7_restart(r):
    keys = ["5", "10", "20", "50", "0"]
    labels = ["5", "10", "20", "50", "never"]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    x = np.arange(len(keys))
    for p in PROTOCOLS:
        proto_line(ax, x, [r["restart_sweep"][k][p]["macro_mape"] for k in keys], p)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlabel("Push-sum restart interval (rounds)")
    ax.set_ylabel("Steady-state macro MAPE (%)")
    ax.set_ylim(0, 35)
    legend_above(ax, ncol=2)
    save(fig, "fig07_restart_interval")


def fig8_mobility(r):
    groups = ["Static network", "Mobile vehicles"]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    vals = {p: [r["mobility"][g][p]["macro_mape"] for g in ("static", "mobile")] for p in PROTOCOLS}
    errs = {p: [r["mobility"][g][p]["macro_mape_ci95"] for g in ("static", "mobile")] for p in PROTOCOLS}
    proto_bars(ax, groups, vals, errs)
    ax.set_ylabel("Final per-region macro MAPE (%)")
    ax.set_ylim(0, 30)
    legend_above(ax, ncol=2)
    save(fig, "fig08_mobility")


def fig9_churn(r):
    rates = sorted(r["churn"], key=float)
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    x = [100 * float(k) for k in rates]
    for p in PROTOCOLS:
        proto_line(ax, x, [r["churn"][k][p]["macro_mape"] for k in rates], p)
    ax.set_xlabel("Per-round churn rate (% of fleet)")
    ax.set_ylabel("Final per-region macro MAPE (%)")
    ax.set_xticks([0, 1, 2, 5, 10])
    ax.set_ylim(0, 30)
    legend_above(ax, ncol=2)
    save(fig, "fig09_churn")


def fig10_thresholds(r):
    ts = r["threshold_sensitivity"]
    mins = sorted({v["min"] for v in ts.values()})
    maxs = sorted({v["max"] for v in ts.values()})
    shades = {12: "#9DB4D6", 20: "#5876A8", 30: "#1F3864"}
    marks = {12: "o", 20: "s", 30: "D"}
    styles = {12: ":", 20: "--", 30: "-"}
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    for j, mx in enumerate(maxs):
        rows = [ts[f"{mn}_{mx}"] for mn in mins]
        ax.errorbar(np.array(mins) + (j - 1) * 0.12, [v["macro_mape"] for v in rows],
                    yerr=[v["macro_mape_ci95"] for v in rows], color=shades[mx], linestyle=styles[mx],
                    marker=marks[mx], markersize=3.5, elinewidth=0.6, capthick=0.6, label=f"$n_{{max}}$ = {mx}")
    ax.set_xticks(mins)
    ax.set_xlabel("Merge threshold $n_{min}$ (vehicles per region)")
    ax.set_ylabel("Final per-region macro MAPE (%)")
    ax.set_ylim(0, 25)
    legend_above(ax, ncol=3)
    save(fig, "fig10_threshold_sensitivity")


def fig11_deadline(r):
    ns = ["100", "500", "1000"]
    ms = ["500", "1000", "2000", "5000"]
    x = [int(m) / 1000 for m in ms]
    fig, axes = plt.subplots(1, 3, figsize=(DOUBLE, 2.25), sharey=True)
    for i, (ax, n) in enumerate(zip(axes, ns)):
        for p in PROTOCOLS:
            proto_line(ax, x, [r["av_readiness"][n][p][m]["macro_mape"] for m in ms], p)
        ax.axhline(10, color="black", linestyle=(0, (1, 2)), linewidth=0.6)
        ax.set_xticks([0.5, 1, 2, 5])
        ax.set_xticklabels(["0.5", "1", "2", "5"])
        ax.set_xlabel("Decision deadline (s)")
        ax.set_title(f"({'abc'[i]}) N = {n}", loc="left")
    axes[0].set_ylabel("Per-region macro MAPE (%)")
    axes[0].set_ylim(0, 32)
    h, l = axes[0].get_legend_handles_labels()
    h.append(matplotlib.lines.Line2D([], [], color="black", linestyle=(0, (1, 2)), linewidth=0.6))
    l.append("10% usable-error threshold")
    fig.tight_layout(w_pad=1.0)
    fig.legend(h, l, loc="lower center", ncol=5, bbox_to_anchor=(0.5, 1.0), handlelength=2.4)
    save(fig, "fig11_decision_deadline")


def fig12_road(r):
    groups = ["Random walk", "Road-constrained"]
    src = [r["main"]["1000"], r["road_mobility"]["1000"]]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.4))
    vals = {p: [s[p]["macro_mape"] for s in src] for p in PROTOCOLS}
    errs = {p: [s[p]["macro_mape_ci95"] for s in src] for p in PROTOCOLS}
    proto_bars(ax, groups, vals, errs)
    ax.set_xlabel("Mobility model (N = 1000)")
    ax.set_ylabel("Final per-region macro MAPE (%)")
    ax.set_ylim(0, 25)
    legend_above(ax, ncol=2)
    save(fig, "fig12_road_mobility")


ALL = [fig1_convergence, fig2_final_mape, fig3_attribution, fig4_forest, fig5_hop, fig6_bytes,
       fig7_restart, fig8_mobility, fig9_churn, fig10_thresholds, fig11_deadline, fig12_road]

if __name__ == "__main__":
    data = load()
    for f in ALL:
        f(data)
    print("wrote", len(ALL), "figures to", OUT)
