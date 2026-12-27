"""實驗的共同設定。"""
from amm import Pool

TVL = 1_000_000      # 池的總價值 (USDT)
P0 = 1.0             # 初始參考價格 (USDT / USDC)
FEE = 0.003          # 主實驗三池統一手續費
A = 100              # Curve 放大係數 (白皮書定義，合約參數為 200)
W = 0.8              # Balancer 的 USDC 權重

SMALL, LARGE = 1_000, 50_000
SIZES = [1_000, 10_000, 50_000, 100_000, 300_000]
DEPEG = 0.87         # 主情境：參考 2023/3/11 USDC 低點 0.8726
DEPEGS = [0.95, 0.87, 0.50]


def uniswap(fee=FEE):
    return Pool("uniswap", TVL / 2 / P0, TVL / 2, fee)


def curve(fee=FEE, a=A):
    return Pool("curve", TVL / 2 / P0, TVL / 2, fee, A=a)


def balancer(fee=FEE, w=W):
    return Pool("balancer", w * TVL / P0, (1 - w) * TVL, fee, w=w)


def pools(fee=FEE):
    return {"Uniswap v2 (50/50)": uniswap(fee),
            "Curve (A=100)": curve(fee),
            "Balancer (80/20)": balancer(fee)}


COLORS = {"Uniswap v2 (50/50)": "palevioletred",
          "Curve (A=100)": "seagreen",
          "Balancer (80/20)": "royalblue"}
