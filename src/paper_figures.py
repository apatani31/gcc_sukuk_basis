"""Figures for the MGMT 4090 final paper (paper/main.tex).

Every figure is drawn from CSV outputs that the analysis stages already write under
data/USD/analysis/ (plus the hand-compiled data/market/sovereign_ratings history via
mechanism_rating_status_monthly.csv), so the numbers in the figures are the numbers in
the stage reports. No LSEG calls. Figure B1 is an illustrative schematic with made-up values.

Output: data/USD/analysis/paper_figures/<name>.pdf, which paper/main.tex includes directly.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

import matplotlib

log = logging.getLogger(__name__)


def _latex_available() -> bool:
    """True when pdflatex and the paper's text font (TeX Gyre Pagella) are installed."""
    if not shutil.which("pdflatex") or not shutil.which("kpsewhich"):
        return False
    try:
        out = subprocess.run(["kpsewhich", "tgpagella.sty"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(out.stdout.strip())


USE_LATEX = _latex_available()
if USE_LATEX:
    # Typeset all text with LaTeX in the paper's fonts (Pagella text, Euler maths).
    matplotlib.use("pgf")
    matplotlib.rcParams.update({
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": False,
        "pgf.preamble": r"\usepackage[T1]{fontenc}\usepackage{tgpagella}\usepackage{euler}",
        "font.family": "serif",
    })
else:
    matplotlib.use("Agg")
    matplotlib.rcParams.update({"font.family": "serif", "mathtext.fontset": "stix"})

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

matplotlib.rcParams.update({
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "legend.fontsize": 7,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.6,
    "lines.linewidth": 1.2,
    "legend.frameon": False,
    "pdf.fonttype": 42,
})

DARK = "#1f1f1f"
LIGHT = "#bdbdbd"
MID = "#8c8c8c"
MINUS = "−" if not USE_LATEX else "-"


def _num(x: float, fmt: str = "{:.0f}") -> str:
    s = fmt.format(x)
    if USE_LATEX:
        return s.replace("-", "$-$")
    return s.replace("-", MINUS)


def _save(fig, out: Path, name: str) -> Path:
    path = out / f"{name}.pdf"
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    log.info("wrote %s", path)
    return path


# ---------------------------------------------------------------- Figure 1
# Obligors shown in the paper, with their display labels. Issuers in twin_issuer_stats.csv that
# are not listed here (five smaller obligors) still count towards the all-obligor mean line.
FIG1_LABELS = {
    "BAPCO Energies BSCC Closed": "BAPCO Energies",
    "Bahrain, Kingdom of (Government)": "Bahrain (government)",
    "Oman, Sultanate of (Government)": "Oman (government)",
    "Sharjah, Emirate Of": "Sharjah (government)",
    "DP World Ltd": "DP World",
    "Investment Corporation Of Dubai": "Investment Corporation of Dubai",
    "Mamoura Diversified Global Holding PJSC": "Mamoura Diversified (MDGH)",
    "Qatar, State of (Government)": "Qatar (government)",
    "Public Investment Fund": "Public Investment Fund",
    "First Abu Dhabi Bank PJSC": "First Abu Dhabi Bank",
    "Saudi Arabian Oil Co": "Saudi Aramco",
    "Saudi Arabia, Kingdom of (Government)": "Saudi Arabia (government)",
    "Dubai, Emirate of": "Dubai (government)*",
}
UNRELIABLE = {"Dubai, Emirate of"}  # 20-year interpolation gaps; hatched in the figure


def fig1_basis_by_obligor(A: Path, out: Path) -> Path:
    s = pd.read_csv(A / "twin_issuer_stats.csv")
    status = pd.read_csv(A / "mechanism" / "mechanism_rating_status_monthly.csv")
    sub_ig_govs = set(status.loc[status["sub_ig"] == 1, "government"])
    overall = s["mean_basis_bp"].mean()

    d = s[s["issuer"].isin(FIG1_LABELS)].copy()
    missing = set(FIG1_LABELS) - set(d["issuer"])
    if missing:
        raise KeyError(f"issuers missing from twin_issuer_stats.csv: {sorted(missing)}")
    d["label"] = d["issuer"].map(FIG1_LABELS)
    # a government that was ever sub-investment-grade, and its state companies
    d["weak"] = d["country"].isin(sub_ig_govs)
    d = d.sort_values("mean_basis_bp", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(6.6, 3.7))
    y = np.arange(len(d))[::-1]
    for yi, r in zip(y, d.itertuples()):
        if r.issuer in UNRELIABLE:
            ax.barh(yi, r.mean_basis_bp, color="white", edgecolor=DARK, hatch="////", linewidth=0.6, height=0.7)
        else:
            ax.barh(yi, r.mean_basis_bp, color=DARK if r.weak else LIGHT, height=0.7)
        ha, dx = ("right", -1.5) if r.mean_basis_bp < 0 else ("left", 1.5)
        ax.text(r.mean_basis_bp + dx, yi, _num(r.mean_basis_bp), va="center", ha=ha, fontsize=7)
    ax.axvline(0, color=DARK, linewidth=0.6)
    ax.axvline(overall, color=MID, linestyle=":", linewidth=1)
    ax.text(overall, y.max() + 0.75, f"{len(s)}-obligor mean ({_num(overall, '{:.1f}')}bp)",
            ha="center", va="bottom", fontsize=7, color="#555555")
    ax.set_yticks(y)
    ax.set_yticklabels(d["label"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    lo = np.floor(min(d["mean_basis_bp"].min(), overall) / 20) * 20 - 10
    hi = np.ceil(d["mean_basis_bp"].max() / 20) * 20 + 10
    ax.set_xlim(lo, hi)
    ax.set_ylim(-0.6, y.max() + 1.2)
    ax.set_xlabel("Average basis (bp): sukuk yield minus matched conventional yield")
    handles = [plt.Rectangle((0, 0), 1, 1, color=DARK), plt.Rectangle((0, 0), 1, 1, color=LIGHT)]
    ax.legend(handles, ["Sub-investment-grade government or its state company", "Investment grade"],
              loc="upper center", bbox_to_anchor=(0.45, -0.14), ncol=2)
    return _save(fig, out, "fig1_basis_by_obligor")


# ---------------------------------------------------------------- Figure 2
FIG2_GOVS = [
    ("Bahrain, Kingdom of (Government)", "Bahrain", dict(marker="^", facecolors="none", edgecolors=MID), dict(color=MID, linestyle="--")),
    ("Oman, Sultanate of (Government)", "Oman", dict(marker="o", color=DARK), dict(color=DARK, linestyle="-")),
]


def fig2_basis_vs_cds(A: Path, out: Path) -> Path:
    p = pd.read_csv(A / "credit" / "credit_panel_issuer_month.csv")
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    xmax = 0.0
    for name, short, mk, ln in FIG2_GOVS:
        d = p[p["parent_name"] == name].dropna(subset=["basis", "cds"])
        if d.empty:
            raise KeyError(f"{name} not in credit_panel_issuer_month.csv")
        slope, icpt = np.polyfit(d["cds"], d["basis"], 1)
        ax.scatter(d["cds"], d["basis"], s=9, linewidths=0.6, zorder=2, **mk)
        xs = np.linspace(d["cds"].min(), d["cds"].max(), 50)
        ax.plot(xs, icpt + slope * xs, zorder=3,
                label=f"{short}: {_num(slope * 100, '{:.1f}')}bp per 100bp of CDS ({len(d)} months)", **ln)
        xmax = max(xmax, d["cds"].max())
    ax.axhline(0, color=DARK, linewidth=0.6)
    ax.set_xlim(0, np.ceil(xmax / 100) * 100 + 20)
    ax.set_xlabel("Sovereign 5-year CDS spread (bp)")
    ax.set_ylabel("Monthly average basis (bp)")
    ax.legend(loc="lower left")
    return _save(fig, out, "fig2_basis_vs_cds")


# ---------------------------------------------------------------- Figure 3
def fig3_new_issue_premium(A: Path, out: Path) -> Path:
    g = pd.read_csv(A / "data_quality" / "dq_new_issue_premium_groups.csv")
    g = g[(g["rule"] == "MAIN") & (g["sample"] == "All issuers")]

    def pick(credit, bond):
        r = g[(g["credit"] == credit) & (g["bond"] == bond)]
        if len(r) != 1:
            raise KeyError(f"no unique MAIN row for {credit}/{bond}")
        return r.iloc[0]

    bars = [
        (pick("Weak credit", "Conventional"), "Weak-credit\nconventional bonds", LIGHT, True),
        (pick("Weak credit", "Sukuk"), "Weak-credit\nsukuk", DARK, True),
        (pick("Other", "Sukuk"), "Investment-grade\nissuers' sukuk", LIGHT, False),
    ]
    fig, ax = plt.subplots(figsize=(4.35, 3.0))
    for i, (r, label, color, show_n) in enumerate(bars):
        v = r["median_bp"]
        ax.bar(i, v, color=color, width=0.6)
        sign = "+" if v > 0 else ""
        ax.text(i, v + (2 if v > 0 else -2), sign + _num(v, "{:.1f}"), ha="center",
                va="bottom" if v > 0 else "top", fontsize=7)
        bars[i] = (r, label + (f"\n({int(r['bonds'])} deals)" if show_n else ""), color, show_n)
    ax.axhline(0, color=DARK, linewidth=0.6)
    ax.set_xticks(range(len(bars)))
    ax.set_xticklabels([b[1] for b in bars])
    ax.tick_params(axis="x", length=0)
    ax.spines["bottom"].set_visible(False)
    ax.set_ylabel("Median new-issue premium (bp)")
    lo = min(b[0]["median_bp"] for b in bars)
    hi = max(b[0]["median_bp"] for b in bars)
    ax.set_ylim(np.floor(lo / 10) * 10 - 10, np.ceil(hi / 10) * 10 + 5)
    return _save(fig, out, "fig3_new_issue_premium")


# ---------------------------------------------------------------- Figure B1 (schematic)
def figB1_twin_curve_schematic(out: Path) -> Path:
    conv_t = np.array([2.0, 4.5, 7.0, 10.0])
    conv_y = np.array([5.00, 5.55, 5.95, 6.25])  # illustrative values only
    suk_t, suk_y = 5.8, 5.40
    interp_y = float(np.interp(suk_t, conv_t, conv_y))

    fig, ax = plt.subplots(figsize=(4.4, 2.95))
    ax.plot(conv_t, conv_y, color=MID, marker="o", markersize=4, label="Issuer's conventional bonds")
    ax.scatter([suk_t], [suk_y], marker="D", s=28, color=DARK, zorder=4, label="Sukuk")
    ax.scatter([suk_t], [interp_y], marker="o", s=24, facecolors="white", edgecolors=DARK, zorder=4,
               label="Interpolated conventional yield")
    ax.annotate("", xy=(suk_t, suk_y + 0.03), xytext=(suk_t, interp_y - 0.03),
                arrowprops=dict(arrowstyle="->", color=DARK, linewidth=0.8))
    ax.text(suk_t + 0.25, (suk_y + interp_y) / 2, "basis < 0\n(sukuk trades rich)" if not USE_LATEX
            else "basis $<$ 0\n(sukuk trades rich)", va="center", fontsize=7)
    ax.set_xlim(1, 11)
    ax.set_ylim(4.9, 6.5)
    ax.set_xlabel("Remaining maturity (years)")
    ax.set_ylabel("Yield to maturity (\\%)" if USE_LATEX else "Yield to maturity (%)")
    ax.legend(loc="upper left")
    return _save(fig, out, "figB1_twin_curve_schematic")


# ---------------------------------------------------------------- Figure C1
FIGC1_GOVS = [
    ("Bahrain", "Bahrain"),
    ("Oman", "Oman"),
    ("KSA", "Saudi Arabia"),
    ("Qatar", "Qatar"),
    ("Abu Dhabi", "Abu Dhabi"),
    ("Dubai", "Dubai (DEWA proxy)"),
    ("Sharjah", "Sharjah"),
]


def figC1_rating_status(A: Path, out: Path, start: str = "2016-01") -> Path:
    r = pd.read_csv(A / "mechanism" / "mechanism_rating_status_monthly.csv")
    r = r[r["month"] >= start].copy()
    r["t"] = pd.PeriodIndex(r["month"], freq="M").to_timestamp()
    r["x"] = r["t"].dt.year + (r["t"].dt.month - 1) / 12
    end = r["x"].max() + 1 / 12

    fig, ax = plt.subplots(figsize=(6.6, 2.45))
    for i, (key, label) in enumerate(FIGC1_GOVS):
        d = r[r["government"] == key].sort_values("x")
        if d.empty:
            raise KeyError(f"{key} not in mechanism_rating_status_monthly.csv")
        yi = len(FIGC1_GOVS) - 1 - i
        weak = (d["sub_ig"] == 1).to_numpy()
        xs = d["x"].to_numpy()
        # draw runs of equal status as single bars
        start_i = 0
        for j in range(1, len(xs) + 1):
            if j == len(xs) or weak[j] != weak[start_i]:
                x1 = xs[j] if j < len(xs) else end
                ax.barh(yi, x1 - xs[start_i], left=xs[start_i], height=0.6,
                        color=DARK if weak[start_i] else LIGHT, linewidth=0)
                start_i = j
    ax.set_yticks(range(len(FIGC1_GOVS)))
    ax.set_yticklabels([lbl for _, lbl in FIGC1_GOVS][::-1])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(int(start[:4]), end)
    ax.set_xticks(range(int(start[:4]), int(np.ceil(end)) + 1, 2))
    label = ("Sub-investment-grade (2 of 3 agencies below BBB$-$/Baa3)" if USE_LATEX
             else f"Sub-investment-grade (2 of 3 agencies below BBB{MINUS}/Baa3)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=DARK), plt.Rectangle((0, 0), 1, 1, color=LIGHT)]
    ax.legend(handles, [label, "Investment grade"], loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    return _save(fig, out, "figC1_rating_status")


# ---------------------------------------------------------------- Figure F1
def figF1_oil_event_study(A: Path, out: Path) -> Path:
    E = A / "event_study"
    panels = [("up", "Oil price rises"), ("down", "Oil price falls")]
    fig, axes = plt.subplots(1, 2, figsize=(5.5, 2.75), sharey=True)
    for ax, (key, title) in zip(axes, panels):
        d = pd.read_csv(E / f"event_paths_{key}.csv").sort_values("tau")
        m, se = d["d_basis_mean"], d["d_basis_se"]
        ax.fill_between(d["tau"], m - 1.96 * se, m + 1.96 * se, color="#e0e0e0", linewidth=0)
        ax.plot(d["tau"], m, color=DARK)
        ax.axhline(0, color=MID, linewidth=0.6)
        ax.axvline(0, color=DARK, linewidth=0.6, linestyle="--")
        ax.set_title(f"{title} ({int(d['n_shocks'].iloc[0])} shocks)", loc="left")
        ax.set_xlim(d["tau"].min(), d["tau"].max())
        ax.set_xlabel("Business days relative to shock")
    axes[0].set_ylabel("Change in basis (bp)")
    fig.tight_layout()
    return _save(fig, out, "figF1_oil_event_study")


def make_all(analysis_dir: Path, out_dir: Path | None = None) -> list[Path]:
    out = out_dir or analysis_dir / "paper_figures"
    out.mkdir(parents=True, exist_ok=True)
    log.info("drawing paper figures with %s", "LaTeX (pgf)" if USE_LATEX else "matplotlib text (no LaTeX found)")
    return [
        fig1_basis_by_obligor(analysis_dir, out),
        fig2_basis_vs_cds(analysis_dir, out),
        fig3_new_issue_premium(analysis_dir, out),
        figB1_twin_curve_schematic(out),
        figC1_rating_status(analysis_dir, out),
        figF1_oil_event_study(analysis_dir, out),
    ]
