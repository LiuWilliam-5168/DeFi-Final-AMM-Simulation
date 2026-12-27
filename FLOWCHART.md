# 專案流程圖

題目 A：三種 AMM 的滑點與 LP 損益。重現方式（需要 numpy、matplotlib 與 XeLaTeX）：

```bash
cd amm-simulation && /usr/bin/python3 validate.py && /usr/bin/python3 simulate.py
```

模擬會輸出圖表到 `report/`。報告的 LaTeX 原始檔未放在 GitHub，以下指令只適用於本機：

```bash
cd report && latexmk -xelatex b14901041_report.tex && cp b14901041_report.pdf ..
```

```mermaid
flowchart TD
    CFG["config.py<br/>TVL 1,000,000、P0 = 1、f = 0.30%<br/>A = 100、USDC 權重 80%"] --> POOLS

    subgraph AMM["amm.py：模型"]
        POOLS["建立三池 Pool(x = USDC, y = USDT)"]
        POOLS --> U["Uniswap v2 500k/500k<br/>x·y = k，手續費由輸入扣除"]
        POOLS --> C["Curve 500k/500k<br/>get_D 解 D，curve_y 以牛頓法解 y<br/>手續費由輸出扣除"]
        POOLS --> B["Balancer 800k/200k<br/>ΠB^W = V，手續費由輸入扣除"]
        U & C & B --> Q["quote()：換得數量，不改變池"]
        U & C & B --> SP["spot()：不含手續費的即時價格"]
        Q & SP --> M["marginal()：含手續費的邊際價格"]
        Q --> SW["swap()：更新儲備，手續費留在池內"]
        M --> DIR{"賣 USDC 的邊際價格 > 市場價 p？"}
        DIR -- "是" --> SELLX["在外部買 USDC，賣進池中"]
        DIR -- "否" --> SELLY{"反向套利有利可圖？"}
        SELLY -- "是" --> BUYX["用 USDT 從池中買 USDC"]
        SELLY -- "否：無套利區間" --> NONE["不交易"]
        SELLX & BUYX --> BIS["二分搜尋交易量<br/>直到邊際輸出 = 外部成本"]
        BIS --> SW
        SW --> ARB["arbitrage() 回傳交易量、手續費、利潤"]
    end

    subgraph VAL["validate.py：驗證，不符即中止"]
        V1["初始價格與總價值"]
        V2["Curve 對照合約整數運算<br/>Uniswap 對照 getAmountOut"]
        V3["零手續費 IL 對照閉式解與包絡線"]
        V4["LP 相對損失 = 套利者利潤"]
        V5["套利拆成 20 筆的影響 < TVL 的 0.1%"]
    end
    Q --> V1 & V2
    ARB --> V3 & V4 & V5

    subgraph SIM["simulate.py：實驗"]
        E1["實驗一：賣出 1k 至 300k USDC<br/>平均成交價、滑點、價格衝擊"]
        E2["實驗二：USDC 跌至 0.95 / 0.87 / 0.50<br/>資產比例、LP 對 HODL"]
        X1["延伸一：A = 1 至 1000"]
        X2["延伸二：權重 20/80、50/50、80/20"]
        X3["延伸三：兩平交易量、價格回到 1"]
        X4["延伸四：3pool 實際 A 與手續費"]
    end
    Q --> E1 & X1 & X2 & X4
    ARB --> E2 & X1 & X2 & X3 & X4

    SIM --> F["report/figures/*.pdf"]
    SIM --> T["report/tables.tex"]
    F & T --> TEX["report/b14901041_report.tex<br/>理論、實驗、延伸討論與結論"]
    AMM & VAL & SIM -. "報告附上連結" .-> GH["GitHub repo<br/>DeFi-Final-AMM-Simulation"]
    GH -.-> TEX
    TEX -- "XeLaTeX" --> PDF["b14901041_report.pdf"]
```
