"""三種 AMM 的定價、交易與套利模型。

池內第 0 項資產為 USDC (x，會脫鉤)，第 1 項為 USDT (y，計價單位)。
價格一律表示為「1 USDC 可換多少 USDT」。
手續費依各協議實際的收法：Uniswap、Balancer 由輸入扣除，Curve 由輸出扣除，
全部留在池內歸 LP。Curve 的 A 採白皮書定義 (Ann = A * n^n)。
"""


# ---------- 1. Constant Product AMM (Uniswap V2) ----------
def uniswap_v2_out(a_in, b_in, b_out, fee=0.003):
    a_in_effective = a_in * (1 - fee)
    return b_out * a_in_effective / (b_in + a_in_effective)


# ---------- 2. Weighted Pool AMM (Balancer) ----------
def balancer_out(a_in, b_in, b_out, w_in, w_out, fee=0.003):
    a_in_effective = a_in * (1 - fee)
    return b_out * (1 - (b_in / (b_in + a_in_effective)) ** (w_in / w_out))


# ---------- 3. StableSwap AMM (Curve) ----------
def get_D(xp, A):
    n, S = len(xp), sum(xp)
    Ann, D = A * n**n, S
    for _ in range(255):
        D_P = D
        for x in xp:
            D_P = D_P * D / (x * n)
        D_prev = D
        D = (Ann * S + D_P * n) * D / ((Ann - 1) * D + (n + 1) * D_P)
        if abs(D - D_prev) <= 1e-12 * D:
            break
    return D


def curve_y(x_new, D, A):
    """n = 2：已知其中一項餘額 x_new 與 D，以牛頓法解另一項餘額。"""
    Ann = A * 4
    c = D * D / (x_new * 2) * D / (Ann * 2)
    b = x_new + D / Ann
    y = D
    for _ in range(255):
        y_prev = y
        y = (y * y + c) / (2 * y + b - D)
        if abs(y - y_prev) <= 1e-13 * D:
            break
    return y


def curve_out(dx, b_in, b_out, A, fee=0.003):
    D = get_D([b_in, b_out], A)
    return (b_out - curve_y(b_in + dx, D, A)) * (1 - fee)


# ---------- 統一介面 ----------
class Pool:
    def __init__(self, kind, x, y, fee, w=0.5, A=None):
        self.kind, self.x, self.y, self.fee = kind, x, y, fee
        self.w, self.A = w, A              # w：USDC 權重 (Uniswap 等同 0.5)

    def copy(self):
        return Pool(self.kind, self.x, self.y, self.fee, self.w, self.A)

    def spot(self, x=None, y=None):
        """不含手續費的即時價格 -dy/dx。"""
        x = self.x if x is None else x
        y = self.y if y is None else y
        if self.kind != "curve":
            return (y / (1 - self.w)) / (x / self.w)
        D, Ann = get_D([x, y], self.A), 4 * self.A
        g = D**3 / (4 * x * y)
        return (Ann + g / x) / (Ann + g / y)

    def quote(self, amt, sell_x=True, fee=None):
        """投入 amt，回傳可換得的另一項資產數量 (不改變池)。"""
        fee = self.fee if fee is None else fee
        b_in, b_out = (self.x, self.y) if sell_x else (self.y, self.x)
        if self.kind == "uniswap":
            return uniswap_v2_out(amt, b_in, b_out, fee)
        if self.kind == "balancer":
            w_in = self.w if sell_x else 1 - self.w
            return balancer_out(amt, b_in, b_out, w_in, 1 - w_in, fee)
        return curve_out(amt, b_in, b_out, self.A, fee)

    def swap(self, amt, sell_x=True):
        """執行交易；回傳 (換得數量, 手續費數量)。手續費留在池內。"""
        out = self.quote(amt, sell_x)
        if self.kind == "curve":           # 以輸出資產計
            fee_amt = out / (1 - self.fee) * self.fee
        else:                              # 以輸入資產計
            fee_amt = amt * self.fee
        if sell_x:
            self.x, self.y = self.x + amt, self.y - out
        else:
            self.x, self.y = self.x - out, self.y + amt
        return out, fee_amt

    def value(self, p):
        return p * self.x + self.y

    def marginal(self, amt, sell_x=True):
        """投入 amt 後，再多投入一單位可得的輸出 (含手續費)。"""
        f = self.fee
        b_in, b_out = (self.x, self.y) if sell_x else (self.y, self.x)
        if self.kind == "curve":
            i, o = b_in + amt, b_out - self.quote(amt, sell_x, fee=0)
        else:                              # 手續費不參與曲線定價
            i, o = b_in + amt * (1 - f), b_out - self.quote(amt, sell_x)
        s = self.spot(i, o) if sell_x else 1 / self.spot(o, i)
        return s * (1 - f)


def arbitrage(pool, p):
    """市場價為 p 時，執行利潤最大化的套利交易 (外部市場深度無限、無 gas)。

    條件：邊際輸出 = 外部市場成本。若 p 落在手續費造成的無套利區間則不交易。
    """
    sell_x = pool.marginal(0, True) > p
    target = p if sell_x else 1 / p        # 每單位輸入在外部市場的成本
    info = dict(sell_x=sell_x, amt=0.0, out=0.0, fee=0.0, profit=0.0)
    if pool.marginal(0, sell_x) <= target:
        return info
    lo, hi = 0.0, pool.x + pool.y
    while pool.marginal(hi, sell_x) > target:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        if pool.marginal(mid, sell_x) > target:
            lo = mid
        else:
            hi = mid
    amt = (lo + hi) / 2
    out, fee_amt = pool.swap(amt, sell_x)
    fee_is_x = sell_x != (pool.kind == "curve")
    info.update(
        amt=amt, out=out,
        fee=fee_amt * (p if fee_is_x else 1),                 # 換算為 USDT
        profit=(out - p * amt) if sell_x else (p * out - amt))
    return info
