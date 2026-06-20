# -*- coding:utf-8 -*-

from datetime import datetime, timedelta
import pandas as pd
import baostock as bs


class StrategyHelper:

    @staticmethod
    def convert_code(code: str) -> str:
        """
        股票代码转换为 baostock 格式
        """
        if code.startswith(("60", "68")):
            return "sh." + code
        return "sz." + code

    @staticmethod
    def get_daily_data(code: str, days: int = 180) -> pd.DataFrame:
        """
        获取日线数据（含成交量、换手率、涨跌幅等增强字段）
        向后兼容：原有 open/high/low/close 字段保持不变，
        新增 preclose/volume/amount/turn/pctChg/isST 供高级策略使用。
        """

        bs_code = StrategyHelper.convert_code(code)

        start_date = (
                datetime.now() - timedelta(days=days)
        ).strftime("%Y-%m-%d")

        rs = bs.query_history_k_data_plus(
            bs_code,
            "date,open,high,low,close,preclose,volume,amount,turn,pctChg,isST",
            start_date=start_date,
            frequency="d",
            adjustflag="2"
        )

        rows = []

        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())

        if len(rows) == 0:
            raise Exception(f"{code} 无数据")

        df = pd.DataFrame(rows, columns=rs.fields)

        # 类型转换
        for col in ["open", "high", "low", "close", "preclose",
                     "volume", "amount", "turn", "pctChg"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df["isST"] = pd.to_numeric(df["isST"], errors="coerce").fillna(0).astype(int)

        return df

    @staticmethod
    def get_index_data(index_code: str = "sh.000001",
                       days: int = 5) -> pd.DataFrame:
        """
        获取指数日线数据（用于大盘环境判断）
        默认获取上证指数近 5 个交易日
        """
        start_date = (
                datetime.now() - timedelta(days=days)
        ).strftime("%Y-%m-%d")

        rs = bs.query_history_k_data_plus(
            index_code,
            "date,open,high,low,close,pctChg",
            start_date=start_date,
            frequency="d",
            adjustflag="3"
        )

        rows = []
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())

        if len(rows) == 0:
            return pd.DataFrame()

        df = pd.DataFrame(rows, columns=rs.fields)
        for col in ["open", "high", "low", "close", "pctChg"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        return df

    @staticmethod
    def get_index_return(index_code: str = "sh.000001") -> float:
        """
        获取指数当日涨跌幅（%），失败返回 0.0
        """
        try:
            df = StrategyHelper.get_index_data(index_code, days=5)
            if len(df) == 0:
                return 0.0
            return float(df.iloc[-1]["pctChg"])
        except Exception:
            return 0.0
