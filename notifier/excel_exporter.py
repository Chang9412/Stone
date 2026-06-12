# -*- coding:utf-8 -*-

import os
from datetime import datetime

import pandas as pd


def export_to_excel(
        golden_cross_list,
        dead_cross_list,
        watch_list,
        focus_watch_list
):

    rows = []

    groups = [
        ("昨日金叉", golden_cross_list),
        ("昨日死叉", dead_cross_list),
        ("观察池（最近一次死叉 + J<5）", watch_list),
        ("重点观察池（J<0 且 J连续上涨）", focus_watch_list)
    ]

    for group_name, stocks in groups:

        rows.append(
            {
                "分组": "",
                "名称": "",
                "代码": "",

                "收盘价": "",

                "K": "",
                "D": "",
                "J": "",

                "KDJ状态": "",

                "最近交叉日期": "",
                "距离交叉天数": "",

                "J连续上涨天数": ""
            }
        )

        for s in stocks:

            rows.append(
                {
                    "分组": group_name,
                    "名称": s.name,
                    "代码": s.code,

                    "收盘价": round(s.price, 2),

                    "K": round(s.k_value, 2),
                    "D": round(s.d_value, 2),
                    "J": round(s.j_value, 2),

                    "KDJ状态": s.kdj_status,

                    "最近交叉日期": s.last_cross_date,
                    "距离交叉天数": s.days_after_cross,

                    "J连续上涨天数": s.j_up_days
                }
            )

    df = pd.DataFrame(rows)

    # 创建 output 目录
    os.makedirs("output", exist_ok=True)

    file_name = (
        datetime.now().strftime("%Y-%m-%d")
        + ".xlsx"
    )

    file_path = os.path.join(
        "output",
        file_name
    )

    df.to_excel(
        file_path,
        index=False
    )

    return file_path
