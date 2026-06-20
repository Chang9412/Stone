import os
os.environ.setdefault("MPLBACKEND", "Agg")

import pandas as pd
import numpy as np
from matplotlib import font_manager
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mplfinance as mpf
from datetime import datetime
from strategy.kdj_strategy import calc_kdj

# 中文字体配置
font_manager.fontManager.addfont("/System/Library/Fonts/STHeiti Medium.ttc")
plt.rcParams["font.sans-serif"] = ["Heiti TC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def plot_backtest_chart(code, df, trades, equity_curve, initial_cash, save_path=None):
    if "K" not in df.columns:
        df = calc_kdj(df)

    raw = df[["date", "open", "high", "low", "close", "K", "D", "J"]].copy()
    raw.index = pd.to_datetime(raw["date"])
    raw.rename(columns={
        "open": "Open", "high": "High", "low": "Low", "close": "Close",
    }, inplace=True)

    # 前 29 天用于 KDJ 初始化，从第 30 天开始展示
    start = raw.index[29]
    data = raw.loc[start:].copy()

    # ------ 买卖点标记 ------
    buy_mark = pd.Series(np.nan, index=data.index)
    sell_mark = pd.Series(np.nan, index=data.index)

    for t in trades:
        if t.buy_date:
            bd = pd.Timestamp(t.buy_date)
            if bd in buy_mark.index:
                buy_mark.at[bd] = data.loc[bd, "Low"] * 0.97
        if t.sell_date:
            sd = pd.Timestamp(t.sell_date)
            if sd in sell_mark.index:
                sell_mark.at[sd] = data.loc[sd, "High"] * 1.03

    # ------ 资金曲线 ------
    equity = pd.Series(np.nan, index=data.index)
    for date, val in equity_curve:
        ed = pd.Timestamp(date)
        if ed in equity.index:
            equity.at[ed] = val
    equity.ffill(inplace=True)

    # ------ 参考线 ------
    zero = pd.Series(0, index=data.index)
    j100 = pd.Series(100, index=data.index)

    # ------ 样式 ------
    mc = mpf.make_marketcolors(
        up="red", down="green",
        wick={"up": "red", "down": "green"},
        edge={"up": "red", "down": "green"},
    )
    style = mpf.make_mpf_style(
        marketcolors=mc,
        gridstyle="--",
        gridcolor="#e0e0e0",
        y_on_right=False,
        figcolor="white",
    )

    # ------ 附加图 ------
    ap_buy = mpf.make_addplot(
        buy_mark, type="scatter",
        marker="^", color="#00cc00", markersize=180,
    )
    ap_sell = mpf.make_addplot(
        sell_mark, type="scatter",
        marker="v", color="#ff3333", markersize=180,
    )
    ap_k = mpf.make_addplot(
        data["K"], panel=1, color="#1f77b4", width=0.8, ylabel="KDJ",
    )
    ap_d = mpf.make_addplot(
        data["D"], panel=1, color="#ff7f0e", width=0.8,
    )
    ap_j = mpf.make_addplot(
        data["J"], panel=1, color="#9467bd", width=0.8,
    )
    ap_equity = mpf.make_addplot(
        equity, panel=2, color="#2ca02c", width=1.0, ylabel="资产(元)",
    )
    ap_zero = mpf.make_addplot(
        zero, panel=1, color="gray", width=0.5, alpha=0.4,
    )
    ap_j100 = mpf.make_addplot(
        j100, panel=1, color="gray", width=0.5, alpha=0.4,
    )

    title = f"{code}  回测周期: {start.strftime('%Y-%m-%d')} ~ {data.index[-1].strftime('%Y-%m-%d')}"

    fig, axes = mpf.plot(
        data,
        type="candle",
        addplot=[ap_buy, ap_sell, ap_k, ap_d, ap_j, ap_equity, ap_zero, ap_j100],
        style=style,
        figsize=(18, 11),
        returnfig=True,
        panel_ratios=(4, 2, 2),
        tight_layout=True,
        xrotation=30,
    )

    axes[0].set_title(title, fontsize=13, fontweight="bold")

    if save_path is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
        save_path = f"{code}_backtest_{date_str}.png"

    fig.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return save_path
