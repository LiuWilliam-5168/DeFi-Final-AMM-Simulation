"""以獨立方法驗證模型；任何一項不符即中止。"""
import numpy as np
from amm import Pool, arbitrage, get_D, curve_y
from config import *


def close(name, a, b, tol):
    err = abs(a - b)
    assert err <= tol, f"{name}: {a} vs {b}"
    print(f"  OK {name:<52s} err={err:.1e}")


def vyper_dy(dx, x, y, amp, fee_1e10):
    """依 Curve 合約 (Vyper) 的整數運算改寫，n = 2，18 位小數。"""
    N, xp = 2, [x, y]
    S, D, Ann = sum(xp), sum(xp), amp * N
    for _ in range(255):
        D_P = D
        for v in xp:
            D_P = D_P * D // (v * N)
        prev, D = D, (Ann * S + D_P * N) * D // ((Ann - 1) * D + (N + 1) * D_P)
        if abs(D - prev) <= 1:
            break
    xn = x + dx
    c = D * D // (xn * N) * D // (Ann * N)
    b, yy = xn + D // Ann, D
    for _ in range(255):
        prev, yy = yy, (yy * yy + c) // (2 * yy + b - D)
        if abs(yy - prev) <= 1:
            break
    dy = y - yy - 1
    return dy - dy * fee_1e10 // 10**10


print("[1] 三池初始總價值與價格")
for n, q in pools().items():
    close(n + " TVL", q.value(P0), TVL, 1e-6)
    close(n + " spot", q.spot(), P0, 1e-12)

print("[2] Curve 對照合約整數運算 (合約 A = 2 x 白皮書 A)")
for s in SIZES:
    ref = vyper_dy(s * 10**18, 5 * 10**23, 5 * 10**23, 2 * A, 30_000_000) / 1e18
    close(f"dx={s}", curve().quote(s), ref, 1e-6)

print("[3] Uniswap 對照 getAmountOut (997/1000)")
for s in SIZES:
    close(f"dx={s}", uniswap().quote(s), s * 997 * 5e5 / (5e5 * 1000 + s * 997), 1e-6)

print("[4] 50/50 權重池應等同 Uniswap；A 趨近 0 的 Curve 應趨近 Uniswap")
close("weighted 50/50", balancer(w=.5).quote(LARGE), uniswap().quote(LARGE), 1e-6)
close("curve A=1e-6 (fee=0)", curve(0, 1e-6).quote(LARGE), uniswap(0).quote(LARGE), 0.1)

print("[5] 零手續費套利後的無常損失對照閉式解 / 包絡線")
for r in DEPEGS:
    for n, q in pools(0).items():
        x0, y0 = q.x, q.y
        hodl = r * x0 + y0
        D = get_D([x0, y0], A)
        arbitrage(q, r)
        il = q.value(r) / hodl - 1
        if q.kind == "curve":      # LP 價值 = 曲線上 min(p*x + y)
            xs = np.linspace(4e5, 5e6, 400_001)
            ys = np.array([curve_y(v, D, A) for v in xs[::20]])
            ref = (r * xs[::20] + ys).min() / hodl - 1
            close(f"{n} r={r}", il, ref, 1e-6)
        else:
            close(f"{n} r={r}", il, r**q.w / (q.w * r + 1 - q.w) - 1, 1e-10)
        close(f"{n} spot = market r={r}", q.spot(), r, 1e-9)

print("[6] 含手續費套利：利潤最大、LP 相對損失 = 套利者利潤")
for r in DEPEGS:
    for n, q in pools().items():
        q0 = q.copy()
        a = arbitrage(q, r)
        close(f"{n} r={r} zero-sum", q0.value(r) - q.value(r), a["profit"], 1e-5)
        for k in (0.99, 0.999, 1.001, 1.01):
            assert q0.quote(a["amt"] * k) - r * a["amt"] * k < a["profit"]
        num = (q0.quote(a["amt"] + 1) - q0.quote(a["amt"] - 1)) / 2
        close(f"{n} r={r} marginal price", num, r, 1e-6)

print("[7] 反向套利 (0.87 回到 1) 的利潤最大條件")
for n, q in pools().items():
    arbitrage(q, DEPEG)
    q1 = q.copy()
    a = arbitrage(q, 1.0)
    assert not a["sell_x"] and a["amt"] > 0
    for k in (0.99, 1.01):
        assert q1.quote(a["amt"] * k, False) - a["amt"] * k < a["profit"]
    close(n + " zero-sum", q1.value(1) - q.value(1), a["profit"], 1e-5)

print("[8] 將套利拆成 20 筆：LP 價值差距應小於 TVL 的 0.1%")
for n, q in pools().items():
    q0, one = q.copy(), q.copy()
    a = arbitrage(one, 0.5)
    for _ in range(20):
        q0.swap(a["amt"] / 20)
    arbitrage(q0, 0.5)
    close(f"{n} LP value (% of TVL)", 100 * q0.value(.5) / TVL, 100 * one.value(.5) / TVL, 0.1)
print("全部通過")
