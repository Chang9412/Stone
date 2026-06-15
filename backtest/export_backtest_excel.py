# -*- coding:utf-8 -*-

import pandas as pd
from datetime import datetime


def export_backtest_excel(
        code: str,
        trades,
        equity_curve: list,
        initial_cash: float
):
    """
    trades: List[Trade]
    equity_curve: [(date, asset)]
    """

    date_str = datetime.now().strftime("%Y-%m-%d")

    file_name = f"{code}_backtest_{date_str}.xlsx"

    # =========================
    # Sheet1: 交易记录
    # =========================
    trade_rows = []

    for t in trades:
        trade_rows.append({
            "买入日期": t.buy_date,
            "买入价格": t.buy_price,
            "卖出日期": t.sell_date,
            "卖出价格": t.sell_price,
            "持仓数量": t.shares,
            "收益金额": t.profit,
            "收益率(%)": t.profit_pct
        })

    df_trades = pd.DataFrame(trade_rows)

    # =========================
    # Sheet2: 资金曲线
    # =========================
    df_equity = pd.DataFrame(
        equity_curve,
        columns=["日期", "资产"]
    )

    df_equity["收益率(%)"] = (
        (df_equity["资产"] / initial_cash - 1) * 100
    )

    # =========================
    # Sheet3: 年度收益
    # =========================
    df_equity["日期"] = pd.to_datetime(df_equity["日期"])
    df_equity["year"] = df_equity["日期"].dt.year

    yearly = df_equity.groupby("year")["资产"].last()

    yearly_return = []

    prev = initial_cash

    for year, value in yearly.items():
        ret = (value - prev) / prev * 100

        yearly_return.append({
            "年份": year,
            "年末资产": value,
            "年度收益率(%)": ret
        })

        prev = value

    df_yearly = pd.DataFrame(yearly_return)

    # =========================
    # 写入Excel
    # =========================
    with pd.ExcelWriter(file_name, engine="openpyxl") as writer:

        df_trades.to_excel(writer, sheet_name="交易记录", index=False)
        df_equity.to_excel(writer, sheet_name="资金曲线", index=False)
        df_yearly.to_excel(writer, sheet_name="年度收益", index=False)

    return file_name