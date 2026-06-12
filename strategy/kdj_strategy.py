from enum import Enum
import pandas as pd
import baostock as bs
from datetime import datetime, timedelta
from model.stock_signal import StockSignal
from model.strategy_result import StrategyResult
from strategy.base_strategy import BaseStrategy


# ==========================================
# KDJ状态
# ==========================================
class KDJStatus(Enum):
    UNKNOWN = "unknown"
    GOLDEN_CROSS = "GoldenCross"
    DEAD_CROSS = "DeadCross"


# ==========================================
# 转换股票代码
# ==========================================
def convert_code(code):
    if code.startswith(("60", "68")):
        return "sh." + code

    return "sz." + code


# ==========================================
# KDJ
# ==========================================
def calc_kdj(df, n=9):
    low_n = df["low"].rolling(n).min()
    high_n = df["high"].rolling(n).max()

    rsv = (
            (df["close"] - low_n)
            /
            (high_n - low_n)
            * 100
    )

    rsv = rsv.fillna(0)

    k_list = []
    d_list = []

    k_prev = 50
    d_prev = 50

    for r in rsv:
        k = (2 * k_prev + r) / 3
        d = (2 * d_prev + k) / 3

        k_list.append(k)
        d_list.append(d)

        k_prev = k
        d_prev = d

    df["K"] = k_list
    df["D"] = d_list
    df["J"] = 3 * df["K"] - 2 * df["D"]

    return df


# ==========================================
# 金叉
# ==========================================
def is_golden_cross(df, idx):
    if idx <= 0:
        return False

    return (
            df.iloc[idx - 1]["K"] <= df.iloc[idx - 1]["D"]
            and
            df.iloc[idx]["K"] > df.iloc[idx]["D"]
    )


# ==========================================
# 死叉
# ==========================================
def is_dead_cross(df, idx):
    if idx <= 0:
        return False

    return (
            df.iloc[idx - 1]["K"] >= df.iloc[idx - 1]["D"]
            and
            df.iloc[idx]["K"] < df.iloc[idx]["D"]
    )


# ==========================================
# 查找最近一次交叉
# ==========================================
def find_last_cross(df):
    latest = len(df) - 1

    for idx in range(latest, 0, -1):

        if is_dead_cross(df, idx):
            return (
                KDJStatus.DEAD_CROSS,
                df.iloc[idx]["date"],
                latest - idx
            )

        if is_golden_cross(df, idx):
            return (
                KDJStatus.GOLDEN_CROSS,
                df.iloc[idx]["date"],
                latest - idx
            )

    return (
        KDJStatus.UNKNOWN,
        "",
        0
    )


# ==========================================
# J连续上涨天数
# ==========================================
def calc_j_up_days(df):
    count = 0

    for idx in range(len(df) - 1, 0, -1):

        if df.iloc[idx]["J"] > df.iloc[idx - 1]["J"]:
            count += 1
        else:
            break

    return count


# ==========================================
# 最近一个已完成交易日
# ==========================================
def get_latest_trade_index(df):
    latest = len(df) - 1

    if latest <= 0:
        raise Exception("数据不足")

    prev = latest - 1

    return latest, prev


# ==========================================
# 获取日线
# ==========================================
def get_daily_data(code):
    bs_code = convert_code(code)

    start_date = (
            datetime.now() - timedelta(days=180)
    ).strftime("%Y-%m-%d")

    rs = bs.query_history_k_data_plus(
        bs_code,
        "date,open,high,low,close",
        start_date=start_date,
        frequency="d",
        adjustflag="2"
    )

    rows = []

    while rs.error_code == "0" and rs.next():
        rows.append(rs.get_row_data())

    if len(rows) == 0:
        raise Exception("无数据")

    df = pd.DataFrame(
        rows,
        columns=rs.fields
    )

    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)

    return df


class KDJStrategy(BaseStrategy):

    def select(self, stock_pool):

        golden_cross_list = []
        dead_cross_list = []

        watch_list = []
        focus_watch_list = []

        for stock in stock_pool:

            code = stock["code"]
            name = stock["name"]

            print(f"请求 {name} 数据")

            try:

                df = get_daily_data(code)

                if len(df) < 30:
                    continue

                print(f"成功获取 {name} 数据")

                df = calc_kdj(df)

                latest, yesterday = get_latest_trade_index(df)

                current_k = float(df.iloc[latest]["K"])
                current_d = float(df.iloc[latest]["D"])
                current_j = float(df.iloc[latest]["J"])

                close_price = float(df.iloc[latest]["close"])

                j_up_days = calc_j_up_days(df)

                # A数组：昨日金叉
                if is_golden_cross(df, latest):
                    golden_cross_list.append(
                        StockSignal(
                            code=code,
                            name=name,
                            price=close_price,

                            k_value=current_k,
                            d_value=current_d,
                            j_value=current_j,

                            kdj_status=KDJStatus.GOLDEN_CROSS.value,

                            last_cross_date=df.iloc[latest]["date"],
                            days_after_cross=0,
                            j_up_days=j_up_days
                        )
                    )

                    continue

                # B数组：昨日死叉
                if is_dead_cross(df, latest):
                    dead_cross_list.append(
                        StockSignal(
                            code=code,
                            name=name,
                            price=close_price,

                            k_value=current_k,
                            d_value=current_d,
                            j_value=current_j,

                            kdj_status=KDJStatus.DEAD_CROSS.value,

                            last_cross_date=df.iloc[latest]["date"],
                            days_after_cross=0,
                            j_up_days=j_up_days
                        )
                    )

                    continue

                # 最近一次交叉
                last_status, last_date, days_after_cross = find_last_cross(df)

                # C数组
                if last_status == KDJStatus.DEAD_CROSS and current_j < 5:

                    signal = StockSignal(
                        code=code,
                        name=name,
                        price=close_price,
                        k_value=current_k,
                        d_value=current_d,
                        j_value=current_j,
                        kdj_status=KDJStatus.DEAD_CROSS.value,
                        last_cross_date=last_date,
                        days_after_cross=days_after_cross,
                        j_up_days=j_up_days
                    )

                    watch_list.append(signal)

                    # D数组
                    if current_j < 0 and j_up_days >= 2:
                        focus_watch_list.append(signal)

            except Exception as e:

                print(
                    f"{code} {name} 处理失败: {e}"
                )

            # 根据J值排序
        watch_list.sort(
            key=lambda x: x.j_value
        )

        focus_watch_list.sort(
            key=lambda x: x.j_value
        )

        return StrategyResult(
            golden_cross_list,
            dead_cross_list,
            watch_list,
            focus_watch_list
        )
