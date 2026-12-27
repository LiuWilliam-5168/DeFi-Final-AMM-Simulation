"""執行全部實驗，輸出 report/figures/*.pdf 與 report/tables.tex。"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from amm import arbitrage, curve_y, get_D
from config import *

REPORT = Path(__file__).resolve().parent.parent / "report"
FIG = REPORT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman"],
                     "font.size": 13, "axes.titlesize": 15, "legend.fontsize": 11.5,
                     "mathtext.fontset": "stix", "pdf.fonttype": 42})
STYLE = {"Uniswap v2 (50/50)": "-", "Curve (A=100)": "-", "Balancer (80/20)": "-"}
tables = {}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)


def n0(v):
    return f"{v:,.0f}".replace("-", "$-$")


def pc(v, d=2):
    return f"{v:.{d}f}\\%".replace("-", "$-$")


def table(name, spec, head, rows):
    body = "\n".join(r if r == r"\midrule" else r + r" \\" for r in rows)
    tables[name] = (f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{head} \\\\\n\\midrule\n"
                    f"{body}\n\\bottomrule\n\\end{{tabular}}")


def il(q, p):
    """於市場價 p 套利；回傳 (HODL, LP, 套利資訊, 套利後的池)。"""
    q = q.copy()
    hodl = q.value(p)
    info = arbitrage(q, p)
    return hodl, q.value(p), info, q


SHORT = {"Uniswap v2 (50/50)": "Uniswap v2", "Curve (A=100)": "Curve",
         "Balancer (80/20)": "Balancer 80/20"}

# ---------- 圖 1：定價曲線 ----------
fig, ax = plt.subplots(figsize=(10, 5.2))
xs = np.linspace(5e4, 1.5e6, 1500)
D = get_D([5e5, 5e5], A)
ax.plot(xs / 1e3, 2.5e11 / xs / 1e3, color=COLORS["Uniswap v2 (50/50)"], lw=2.5, label="Uniswap v2 (50/50)")
ax.plot(xs / 1e3, [curve_y(x, D, A) / 1e3 for x in xs], color=COLORS["Curve (A=100)"], lw=2.5, label="Curve (A=100)")
ax.plot(xs / 1e3, 2e5 * (8e5 / xs) ** 4 / 1e3, color=COLORS["Balancer (80/20)"], lw=2.5, label="Balancer (80/20)")
ax.plot([0, 1000], [1000, 0], color="gray", ls=":", lw=1.8, label="Constant sum (x + y = 1,000)")
ax.plot([500, 800], [500, 200], "ko", ms=7)
ax.annotate("Uniswap / Curve start", xy=(505, 508), xytext=(620, 720), arrowprops=dict(facecolor="black", shrink=0.05, width=1, headwidth=7))
ax.annotate("Balancer start", xy=(806, 206), xytext=(920, 380), arrowprops=dict(facecolor="black", shrink=0.05, width=1, headwidth=7))
ax.set(xlim=(0, 1500), ylim=(0, 1100), title="Invariant Curves (TVL = 1M USD)",
       xlabel="USDC in Pool (thousand)", ylabel="USDT in Pool (thousand)")
ax.legend(); ax.grid(True, ls="--", alpha=0.5)
save(fig, "invariant")

# ---------- 實驗一：滑點 ----------
sizes = np.linspace(100, 300_000, 1500)
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2))
for n, q in pools().items():
    avg = np.array([q.quote(s) / s for s in sizes])
    axs[0].plot(sizes / 1e3, avg, color=COLORS[n], lw=2.5, label=n)
    axs[1].plot(sizes / 1e3, 100 * (1 - avg / P0), color=COLORS[n], lw=2.5, label=n)
    for s in (SMALL, LARGE):
        a = q.quote(s) / s
        axs[0].plot(s / 1e3, a, "o", color=COLORS[n], ms=7)
        axs[1].plot(s / 1e3, 100 * (1 - a), "o", color=COLORS[n], ms=7)
for ax in axs:
    ax.axvline(LARGE / 1e3, color="black", ls=":", alpha=0.5)
    ax.set_xlabel("Trade Size (thousand USDC sold)"); ax.grid(True, ls="--", alpha=0.6)
axs[0].set(title="Average Execution Price", ylabel="USDT per USDC", ylim=(0.4, 1.03))
axs[1].set(title="Slippage (fee included)", ylabel="Slippage (%)")
axs[0].legend(loc="lower left"); axs[1].legend(loc="upper left")
save(fig, "slippage")

rows = []
for s in SIZES:
    cells = [f"{s:,}"]
    for n, q in pools().items():
        out = q.quote(s)
        mark = "*" if n.startswith("Bal") and (out > .3 * q.y or s > .3 * q.x) else ""
        cells += [f"{out / s:.4f}{mark}", pc(100 * (1 - out / s))]
    if s in (SMALL, LARGE):
        cells = [f"\\textbf{{{c}}}" for c in cells]
    rows.append(" & ".join(cells))
table("Slippage", "r rr rr rr",
      r"& \multicolumn{2}{c}{Uniswap v2} & \multicolumn{2}{c}{Curve (A=100)} & \multicolumn{2}{c}{Balancer 80/20} \\"
      "\n" r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}" "\n"
      r"賣出 USDC & 均價 & 滑點 & 均價 & 滑點 & 均價 & 滑點", rows)

rows = []
for s in (SMALL, LARGE):
    for n, q in pools().items():
        tot, imp = 1 - q.quote(s) / s, 1 - q.quote(s, fee=0) / s
        rows.append(f"{s:,} & {SHORT[n]} & {n0(q.quote(s)) if s > 5000 else f'{q.quote(s):,.2f}'} & "
                    f"{pc(100 * tot, 3)} & {pc(100 * imp, 3)} & {pc(100 * (tot - imp), 3)}")
    if s == SMALL:
        rows.append(r"\midrule")
table("Impact", "rl rrrr", "賣出 USDC & 池 & 換得 USDT & 總滑點 & 價格衝擊 & 手續費部分", rows)

# ---------- 實驗二：脫鉤 ----------
rows, rows2 = [], []
for p in DEPEGS:
    for n, q0 in pools().items():
        hodl, lp, info, q = il(q0, p)
        lead = f"{p:.2f}" if n.startswith("Uni") else ""
        rows.append(f"{lead} & {SHORT[n]} & {n0(info['amt'])} & {n0(q.x)} & {n0(q.y)} & "
                    f"{pc(100 * q.x / (q.x + q.y), 1)} & {pc(100 * p * q.x / lp, 1)} & {q.spot():.4f}")
        rows2.append(f"{lead} & {SHORT[n]} & {n0(hodl)} & {n0(lp)} & {n0(lp - hodl)} & "
                     f"{pc(100 * (lp / hodl - 1))} & {n0(lp - hodl - info['fee'])} & {n0(info['fee'])} & "
                     f"{pc(100 * (lp / TVL - 1))}")
    if p != DEPEGS[-1]:
        rows.append(r"\midrule"); rows2.append(r"\midrule")
table("Reserves", "cl rrrrrr",
      r"$p$ & 池 & 套利賣入 USDC & USDC 儲備 & USDT 儲備 & \makecell{USDC\\數量占比} & \makecell{USDC\\價值占比} & 池內價格", rows)
table("LP", "cl rrrrrrr",
      r"$p$ & 池 & HODL & LP & LP$-$HODL & 相對 HODL & \makecell{其中：\\套利損失} & \makecell{其中：\\手續費} & \makecell{相對期初\\100 萬}", rows2)

fig, axs = plt.subplots(1, 3, figsize=(13, 4.6), sharey=True)
states = [("Initial", None)] + [(f"p = {p:.2f}", p) for p in DEPEGS]
for ax, (n, q0) in zip(axs, pools().items()):
    for i, (lab, p) in enumerate(states):
        q, pp = (q0, 1.0) if p is None else (il(q0, p)[3], p)
        s = 100 * pp * q.x / q.value(pp)
        ax.bar(i, s, color=COLORS[n], width=0.65, label="USDC" if i == 0 else None)
        ax.bar(i, 100 - s, bottom=s, color="lightgray", width=0.65, label="USDT" if i == 0 else None)
        ax.text(i, s / 2, f"{s:.1f}%", ha="center", va="center", color="white", fontweight="bold")
    ax.set_xticks(range(4), [l for l, _ in states]); ax.set_title(n); ax.set_ylim(0, 100)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False)
axs[0].set_ylabel("Share of Pool Value (%)")
save(fig, "composition")

ps = np.linspace(0.5, 1.0, 201)
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2))
for n, q0 in pools().items():
    r = [il(q0, p) for p in ps]
    axs[0].plot(ps, [100 * (l / h - 1) for h, l, *_ in r], color=COLORS[n], lw=2.5, label=n)
    axs[1].plot(ps, [l / 1e3 for _, l, *_ in r], color=COLORS[n], lw=2.5, label=n + " LP")
    axs[1].plot(ps, [h / 1e3 for h, *_ in r], color=COLORS[n], lw=1.6, ls="--",
                label="50/50 HODL" if n.startswith("Uni") else "80/20 HODL" if n.startswith("Bal") else None,
                alpha=0 if n.startswith("Cur") else 1)
for ax in axs:
    ax.axvline(DEPEG, color="black", ls=":", alpha=0.6); ax.invert_xaxis()
    ax.set_xlabel("Market Price of USDC (USDT)"); ax.grid(True, ls="--", alpha=0.5); ax.legend(loc="lower left")
axs[0].set(title="LP vs. HODL", ylabel="LP / HODL - 1 (%)")
axs[1].set(title="Position Value", ylabel="Value (thousand USDT)")
save(fig, "lp_loss")

# ---------- 驗證表：零手續費對照閉式解 ----------
rows = []
for n, q0 in pools(0).items():
    h, l, _, q = il(q0, DEPEG)
    if q.kind == "curve":
        g = np.linspace(8e5, 1.1e6, 30_001)
        d = get_D([5e5, 5e5], A)
        th = min(DEPEG * x + curve_y(x, d, A) for x in g) / h - 1
    else:
        th = DEPEG**q.w / (q.w * DEPEG + 1 - q.w) - 1
    rows.append(f"{SHORT[n]} & {pc(100 * (l / h - 1), 4)} & {pc(100 * th, 4)}")
table("Check", "lrr", "池 & 模擬 & 獨立計算", rows)

# ---------- 延伸一：A 的取捨 ----------
As = np.logspace(0, 3, 61)
fig, axs = plt.subplots(1, 2, figsize=(13, 5))
for s, ls in ((LARGE, "-"), (300_000, "--")):
    axs[0].plot(As, [100 * (1 - curve(a=a).quote(s) / s) for a in As], color="seagreen", ls=ls, lw=2.5, label=f"Sell {s:,} USDC")
for p, ls in ((0.95, "--"), (DEPEG, "-")):
    axs[1].plot(As, [100 * (l / h - 1) for h, l, *_ in (il(curve(a=a), p) for a in As)], color="seagreen", ls=ls, lw=2.5, label=f"Curve, p = {p}")
    h, l, *_ = il(uniswap(), p)
    axs[1].axhline(100 * (l / h - 1), color="palevioletred", ls=ls, lw=1.8, label=f"Uniswap v2, p = {p}")
for ax in axs:
    ax.set_xscale("log"); ax.axvline(A, color="black", ls=":", alpha=0.6)
    ax.set_xlabel("Amplification Coefficient A (whitepaper)"); ax.grid(True, ls="--", alpha=0.5); ax.legend()
axs[0].set(title="Trader: Slippage", ylabel="Slippage (%)")
axs[1].set(title="LP: Loss vs. HODL", ylabel="LP / HODL - 1 (%)")
save(fig, "amplification")

rows = []
for a in (10, 100, 1000):
    h, l, _, q = il(curve(a=a), DEPEG)
    rows.append(f"{a} & {2 * a} & {pc(100 * (1 - curve(a=a).quote(LARGE) / LARGE))} & "
                f"{pc(100 * (1 - curve(a=a).quote(300_000) / 300_000))} & {pc(100 * q.x / (q.x + q.y), 1)} & {pc(100 * (l / h - 1))}")
table("Amp", "rr rr rr", r"\makecell{$A$\\（白皮書）} & \makecell{$A$\\（合約）} & \makecell{滑點\\50,000} & \makecell{滑點\\300,000} & \makecell{USDC 數量占比\\$p=0.87$} & \makecell{LP 相對 HODL\\$p=0.87$}", rows)

# ---------- 延伸二：Balancer 權重方向 ----------
rows = []
for w in (0.2, 0.5, 0.8):
    q0 = balancer(w=w)
    h, l, *_ = il(q0, DEPEG)
    rows.append(f"{100 * w:.0f}/{100 - 100 * w:.0f} & {pc(100 * (1 - q0.quote(LARGE) / LARGE))} & {n0(h)} & {n0(l)} & "
                f"{pc(100 * (l / h - 1))} & {pc(100 * (l / TVL - 1))}")
table("Weight", "c rrrrr", r"USDC/USDT 權重 & 滑點（50,000） & HODL & LP & 相對 HODL & 相對期初", rows)

# ---------- 延伸三：回穩與損益兩平交易量 ----------
rows = []
for n, q0 in pools().items():
    h, l, _, q = il(q0, DEPEG)
    vol = (h - l) / FEE
    arbitrage(q, 1.0)
    rows.append(f"{SHORT[n]} & {n0(l - h)} & {n0(vol)} & {vol / TVL:.2f} & "
                f"{n0(q.x)} & {n0(q.y)} & {q.spot():.4f} & +{n0(q.value(1) - TVL)}")
table("Repeg", "l rrr rrrr",
      r"& \multicolumn{3}{c}{停留在 $p=0.87$} & \multicolumn{4}{c}{回到 $p=1$ 並再次套利後} \\"
      "\n" r"\cmidrule(lr){2-4}\cmidrule(lr){5-8}" "\n"
      r"池 & LP$-$HODL & 兩平交易量 & $\div$TVL & USDC & USDT & 池內價格 & LP$-$HODL", rows)

# ---------- 延伸四：3pool 的實際參數 ----------
rows = []
for lab, q0 in (("主實驗：$A=100$，$f=0.30\\%$", curve()),
                ("只改手續費：$A=100$，$f=0.015\\%$", curve(0.00015)),
                ("3pool 參數：$A=444$，$f=0.015\\%$", curve(0.00015, 4000 / 9))):
    h, l, info, _ = il(q0, DEPEG)
    rows.append(f"{lab} & {pc(100 * (1 - q0.quote(SMALL) / SMALL), 3)} & {pc(100 * (1 - q0.quote(LARGE) / LARGE), 3)} & "
                f"{n0(info['fee'])} & {pc(100 * (l / h - 1))}")
table("Real", "l rrrr", r"Curve 設定 & 滑點（1,000） & 滑點（50,000） & \makecell{套利手續費\\$p=0.87$} & \makecell{LP 相對 HODL\\$p=0.87$}", rows)

with open(REPORT / "tables.tex", "w") as f:
    f.write("% 由 amm-simulation/simulate.py 自動產生，請勿手動修改\n")
    for k, v in tables.items():
        f.write(f"\\newcommand{{\\Tab{k}}}{{%\n{v}}}\n\n")
        print(f"--- {k}\n{v}")
