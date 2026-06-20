# -*- coding:utf-8 -*-

"""
动量策略 Excel 导出器
=====================
导出列：评分 / 量比 / 换手率 / 涨跌幅 / 振幅 / MA20斜率 / 信号类型
"""

import os
from datetime import datetime

import pandas as pd


def export_momentum_to_excel(
    buy_list,
    sell_list,
    watch_list,
    focus_watch_list,
):
    rows = []

    groups = [
        ("买入候选（评分 >= 60）", buy_list),
        ("卖出信号（趋势走坏）", sell_list),
        ("观察池（评分 40-59）", watch_list),
        ("重点观察（接近买入线）", focus_watch_list),
    ]

    for group_name, stocks in groups:
        rows.append({
            "分组": "",
            "名称": "",
            "代码": "",
            "收盘价": "",
            "综合评分": "",
            "量比": "",
            "换手率(%)": "",
            "涨跌幅(%)": "",
            "振幅(%)": "",
            "MA20斜率(%)": "",
            "信号类型": "",
        })

        for s in stocks:
            rows.append({
                "分组": group_name,
                "名称": s.name,
                "代码": s.code,
                "收盘价": round(s.price, 2),
                "综合评分": s.score,
                "量比": s.volume_ratio,
                "换手率(%)": s.turnover_rate,
                "涨跌幅(%)": s.pct_change,
                "振幅(%)": s.amplitude,
                "MA20斜率(%)": s.ma20_slope,
                "信号类型": s.kdj_status,
            })

    df = pd.DataFrame(rows)

    os.makedirs("output", exist_ok=True)

    file_name = "momentum_" + datetime.now().strftime("%Y-%m-%d") + ".xlsx"
    file_path = os.path.join("output", file_name)

    df.to_excel(file_path, index=False)

    return file_path
