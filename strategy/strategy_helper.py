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
        获取日线数据
        """

        bs_code = StrategyHelper.convert_code(code)

        start_date = (
                datetime.now() - timedelta(days=days)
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
            raise Exception(f"{code} 无数据")

        df = pd.DataFrame(rows, columns=rs.fields)

        # 类型转换
        for col in ["open", "high", "low", "close"]:
            df[col] = df[col].astype(float)

        return df
