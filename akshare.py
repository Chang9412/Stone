import json
from enum import Enum
from dataclasses import dataclass
import requests

import pandas as pd
import akshare as ak

import os

for key in [
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
]:
    os.environ.pop(key, None)
os.environ["HTTP_PROXY"] = ""
os.environ["HTTPS_PROXY"] = ""
os.environ["NO_PROXY"] = "*"



class KDJStatus(Enum):
    UNKNOWN = "unknown"
    GOLDEN_CROSS = "GoldenCross"
    DEAD_CROSS = "DeadCross"


@dataclass
class StockSignal:
    code: str
    name: str
    kdj_status: str
    j_value: float
    last_cross_date: str = ""


def load_stock_pool():
    with open("stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)


def get_daily_data(code):

    df = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        adjust="qfq"
    )

    df.rename(columns={
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low"
    }, inplace=True)

    return df


def calc_kdj(df, n=9):

    low_n = df["low"].rolling(n).min()
    high_n = df["high"].rolling(n).max()

    rsv = (df["close"] - low_n) / (high_n - low_n) * 100

    k = rsv.ewm(com=2).mean()
    d = k.ewm(com=2).mean()
    j = 3 * k - 2 * d

    df["K"] = k
    df["D"] = d
    df["J"] = j

    return df


def is_golden_cross(df, idx):

    if idx <= 0:
        return False

    return (
        df.iloc[idx - 1]["K"] <= df.iloc[idx - 1]["D"]
        and
        df.iloc[idx]["K"] > df.iloc[idx]["D"]
    )


def is_dead_cross(df, idx):

    if idx <= 0:
        return False

    return (
        df.iloc[idx - 1]["K"] >= df.iloc[idx - 1]["D"]
        and
        df.iloc[idx]["K"] < df.iloc[idx]["D"]
    )


def find_last_cross(df):

    for idx in range(len(df) - 2, 1, -1):

        if is_dead_cross(df, idx):
            return (
                KDJStatus.DEAD_CROSS,
                df.iloc[idx]["date"]
            )

        if is_golden_cross(df, idx):
            return (
                KDJStatus.GOLDEN_CROSS,
                df.iloc[idx]["date"]
            )

    return (
        KDJStatus.UNKNOWN,
        ""
    )


def print_group(title, stocks):

    print()
    print("=" * 80)
    print(title)
    print("=" * 80)

    if not stocks:
        print("无")
        return

    for s in stocks:

        print(
            f"{s.name:<12}"
            f"{s.code:<10}"
            f"{s.kdj_status:<15}"
            f"J={s.j_value:.2f}"
        )


def main():

    stock_pool = load_stock_pool()

    golden_cross_list = []
    dead_cross_list = []

    watch_list = []
    focus_watch_list = []

    for stock in stock_pool:

        code = stock["code"]
        name = stock["name"]

        try:

            df = get_daily_data(code)

            if len(df) < 30:
                continue

            df = calc_kdj(df)

            latest = len(df) - 1
            yesterday = len(df) - 2

            current_j = float(df.iloc[latest]["J"])

            # ====================
            # 昨日金叉
            # ====================
            if is_golden_cross(df, yesterday):

                golden_cross_list.append(
                    StockSignal(
                        code,
                        name,
                        KDJStatus.GOLDEN_CROSS.value,
                        current_j
                    )
                )
                continue

            # ====================
            # 昨日死叉
            # ====================
            if is_dead_cross(df, yesterday):

                dead_cross_list.append(
                    StockSignal(
                        code,
                        name,
                        KDJStatus.DEAD_CROSS.value,
                        current_j
                    )
                )
                continue

            # ====================
            # 查找最近一次交叉
            # ====================

            last_status, last_date = find_last_cross(df)

            # 最近一次是死叉
            if (
                last_status == KDJStatus.DEAD_CROSS
                and current_j < 10
            ):

                signal = StockSignal(
                    code,
                    name,
                    KDJStatus.DEAD_CROSS.value,
                    current_j,
                    str(last_date)
                )

                watch_list.append(signal)

                # ====================
                # J连续两天上升
                # ====================

                j0 = df.iloc[latest]["J"]
                j1 = df.iloc[latest - 1]["J"]
                j2 = df.iloc[latest - 2]["J"]

                if j0 > j1 > j2:

                    focus_watch_list.append(signal)

        except Exception as e:

            print(f"{code} {name} 处理失败: {e}")

    print_group(
        "昨日金叉",
        golden_cross_list
    )

    print_group(
        "昨日死叉",
        dead_cross_list
    )

    print_group(
        "观察池（最近一次死叉且J<10）",
        watch_list
    )

    print_group(
        "重点观察池（J连续2天上升）",
        focus_watch_list
    )