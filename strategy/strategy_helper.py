# -*- coding:utf-8 -*-

from datetime import datetime, timedelta
import os
import pickle
import time
from pathlib import Path
import threading
import pandas as pd
import baostock as bs


class StrategyHelper:

    # 全局锁：保护 baostock API 调用（非线程安全）
    _FETCH_LOCK = threading.Lock()

    # 缓存目录：项目根/cache/daily/
    _CACHE_DIR = Path(__file__).resolve().parent.parent / "cache" / "daily"

    @staticmethod
    def convert_code(code: str) -> str:
        """
        股票代码转换为 baostock 格式
        """
        if code.startswith(("60", "68")):
            return "sh." + code
        return "sz." + code

    @staticmethod
    def get_daily_data(code: str, days: int = 180,
                        start_date: str = None,
                        max_retries: int = 3) -> pd.DataFrame:
        """
        获取日线数据（含成交量、换手率、涨跌幅等增强字段）
        向后兼容：原有 open/high/low/close 字段保持不变，
        新增 preclose/volume/amount/turn/pctChg/isST 供高级策略使用。

        start_date: 可选，指定起始日期（"YYYY-MM-DD"格式），
                    若提供则忽略 days 参数
        max_retries: 失败最大重试次数，默认3次。
                     重试间隔递增（1s、2s、3s...），应对网络波动和服务器限流。
        """

        bs_code = StrategyHelper.convert_code(code)

        if start_date is None:
            start_date = (
                datetime.now() - timedelta(days=days)
            ).strftime("%Y-%m-%d")

        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                with StrategyHelper._FETCH_LOCK:
                    rs = bs.query_history_k_data_plus(
                        bs_code,
                        "date,open,high,low,close,preclose,volume,amount,turn,pctChg,isST",
                        start_date=start_date,
                        frequency="d",
                        adjustflag="2"
                    )

                    # API 层面错误（非 0 表示请求失败）
                    if rs.error_code != "0":
                        raise Exception(
                            f"baostock error: {rs.error_code} {rs.error_msg}"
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

            except Exception as e:
                last_error = e
                if attempt < max_retries:
                    wait = attempt  # 递增等待：1s、2s、3s...
                    print(f"  {code} 第{attempt}/{max_retries}次失败: {e}，{wait}s 后重试")
                    time.sleep(wait)
                    continue

        raise Exception(
            f"{code} 数据获取失败（重试{max_retries}次）: {last_error}"
        )

    # ================================================================
    # 增量缓存
    # ================================================================

    @staticmethod
    def get_daily_data_cached(code: str, cache_days: int = 300) -> pd.DataFrame:
        """
        获取日线数据（增量缓存版）

        缓存位置：cache/daily/{code}.pkl
        每次只拉取增量数据，大幅提升全市场扫描速度。

        逻辑：
        - 无缓存：拉取最近 cache_days 个交易日（≈500 自然日），
          写入 cache/daily/{code}.pkl
        - 有缓存：只拉取缓存最后日期~今日的新数据，
          增量合并后回写缓存
        - 缓存损坏时自动重新拉取全量数据

        cache_days: 首次拉取最近多少个交易日（默认 300）
        """
        # 300 交易日 ≈ 500 自然日（扣除周末和节假日）
        calendar_days = max(cache_days * 7 // 5 + 30, 400)

        # 确保缓存目录存在
        StrategyHelper._CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file = StrategyHelper._CACHE_DIR / f"{code}.pkl"

        # ---------- 有缓存：增量更新 ----------
        if cache_file.exists():
            try:
                with open(cache_file, "rb") as f:
                    df_cache = pickle.load(f)
            except Exception:
                df_cache = None

            if df_cache is not None and len(df_cache) > 0:
                last_date_str = str(df_cache["date"].max())
                last_date = datetime.strptime(last_date_str, "%Y-%m-%d")

                # 缓存最后日期在最近 2 天内，无需拉增量，直接返回
                if (datetime.now() - last_date).days <= 2:
                    return df_cache

                start_date = (last_date + timedelta(days=1)).strftime("%Y-%m-%d")

                try:
                    df_new = StrategyHelper.get_daily_data(code, start_date=start_date)
                except Exception:
                    df_new = pd.DataFrame()

                if len(df_new) > 0:
                    df = pd.concat([df_cache, df_new], ignore_index=True)
                    df = df.drop_duplicates(subset=["date"]).reset_index(drop=True)
                else:
                    df = df_cache

                # 回写缓存（先写临时文件，再原子替换）
                tmp_file = cache_file.with_suffix(".pkl.tmp")
                with open(tmp_file, "wb") as f:
                    pickle.dump(df, f)
                tmp_file.rename(cache_file)

                return df

        # ---------- 无缓存或缓存损坏：全量拉取 ----------
        df = StrategyHelper.get_daily_data(code, days=calendar_days)
        with open(cache_file, "wb") as f:
            pickle.dump(df, f)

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

    # ================================================================
    # 全市场股票列表
    # ================================================================

    @staticmethod
    def get_all_stocks() -> list:
        """
        获取全市场所有在市 A 股列表，返回 [{"code": "600000", "name": "浦发银行"}, ...]
        筛选条件：
          - type='1'（股票，排除指数/ETF/债券）
          - status='1'（在市，排除退市）
          - 排除 B 股（代码以 200/900 开头）
          - 排除北交所（代码以 8/4 开头）
        """
        with StrategyHelper._FETCH_LOCK:
            rs = bs.query_stock_basic()

            rows = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())

        if not rows:
            return []

        df = pd.DataFrame(rows, columns=rs.fields)

        # 筛选：股票类型 + 在市
        df = df[(df["type"] == "1") & (df["status"] == "1")]

        # 去掉 sh./sz. 前缀，得到纯数字代码
        df["pure_code"] = df["code"].str[3:]

        # 排除 B 股（200/900 开头）和北交所（8/4 开头，6 位代码）
        df = df[~df["pure_code"].str.startswith(("200", "900", "8", "4"))]

        result = []
        for _, row in df.iterrows():
            result.append({
                "code": row["pure_code"],
                "name": row["code_name"],
            })

        return result

    # ================================================================
    # 5 分钟分钟线
    # ================================================================

    @staticmethod
    def get_5min_data(code: str, days: int = 250) -> pd.DataFrame:
        """
        获取 5 分钟 K 线数据
        baostock frequency="5" 返回字段: date, time, open, high, low, close, volume, amount
        time 格式: YYYYMMDDHHMMSSmmm (如 20220610142500000)
        """
        bs_code = StrategyHelper.convert_code(code)
        start_date = (
            datetime.now() - timedelta(days=days)
        ).strftime("%Y-%m-%d")

        with StrategyHelper._FETCH_LOCK:
            rs = bs.query_history_k_data_plus(
                bs_code,
                "date,time,open,high,low,close,volume,amount",
                start_date=start_date,
                frequency="5",
                adjustflag="2"
            )

            rows = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())

        if len(rows) == 0:
            return pd.DataFrame()

        df = pd.DataFrame(rows, columns=rs.fields)
        for col in ["open", "high", "low", "close", "volume", "amount"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        return df

    @staticmethod
    def get_afternoon_prices(code: str, days: int = 250) -> dict:
        """
        获取每日 14:30 近似价格，返回 {date_str: price} 字典。
        5 分钟 K 线中 14:25 开始的 K 线收盘价 ≈ 14:30 价格。
        若 14:25 缺失，退而取 14:20 或 14:30 的 K 线收盘价。
        """
        df = StrategyHelper.get_5min_data(code, days)
        if df.empty:
            return {}

        # time 格式 YYYYMMDDHHMMSSmmm，取 HHMM 部分 (index 8:12)
        df["hhmm"] = df["time"].str[8:12]

        # 优先取 14:25 的 K 线（覆盖 14:25~14:30，close ≈ 14:30 价）
        target = df[df["hhmm"] == "1425"]

        if target.empty:
            # 退而求其次：取 14:20 或 14:30
            target = df[df["hhmm"].isin(["1420", "1430"])]
            if target.empty:
                return {}

        # 每个日期取时间最晚的一根
        target = target.sort_values("time").groupby("date").last().reset_index()

        return dict(zip(target["date"], target["close"]))
