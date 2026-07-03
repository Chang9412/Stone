# -*- coding:utf-8 -*-

"""
尾盘趋势接力量化策略
====================
策略名称：中小盘硬科技·尾盘动量接力

核心逻辑：
  捕捉中小盘硬科技题材股在均线由空转多拐点的温和放量上涨机会。
  持仓周期 2-5 天，靠高胜率 + 盈亏比 > 1.5 累积收益。

适配说明（baostock 日线限制）：
  - VWAP 用 amount/volume 近似（无分钟线）
  - 流通市值不可用 → 用换手率近似市值弹性
  - 概念归属不可用 → 股票池已预筛硬科技，用名称关键词近似
  - 板块涨幅排名、机构持仓不可用 → 对应分值降级处理
  - 上市天数用数据行数近似（250 交易日 ≈ 1 年）

继承 BaseStrategy，兼容 BacktestEngine 回测。
"""

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd

from model.stock_signal import StockSignal
from model.strategy_result import StrategyResult
from strategy.base_strategy import BaseStrategy
from strategy.strategy_helper import StrategyHelper
from notifier.dingtalk_notifier import DingTalkNotifier

# baostock 非线程安全（全局单连接），所有 baostock API 调用需加锁
_bs_lock = threading.Lock()


# ============================================================
# 策略参数
# ============================================================
CONFIG = {
    "hard_filters": {
        "price_min": 8.0,
        "price_max": 80.0,
        "days_listed_min": 60,          # 上市天数（用数据行数近似）
        "exclude_st": True,
        "volume_ratio_min": 1.2,         # 量比
        "turnover_rate_min": 5.0,        # 换手率（%）
        "amplitude_min": 6.0,            # 振幅（%）
        "return_min": 1.5,              # 涨幅下限（%）
        "return_max": 5.0,             # 涨幅上限（%）
        "close_above_ma5": True,
        "close_above_ma60": True,
        "ma5_gt_ma10": True,
        "ma10_gt_ma20": True,
        "ma20_slope_days": 5,           # MA20 对比 N 天前
        "ma20_slope_positive": True,
    },
    "scoring": {
        "buy_score_threshold": 60,      # >= 60 → 买入候选
        "watch_score_threshold": 40,    # >= 40 → 观察池
        "focus_gap": 10,               # 距买入线 10 分以内 → 重点观察
    },
    "stop_loss": {
        "max_hold_days": 5,            # 最长持仓 5 个交易日
    },
    "max_positions": 5,
}

# 硬科技概念关键词（名称匹配 → 题材评分近似）
CONCEPT_KEYWORDS = {
    "半导体":   ["芯", "半导体", "集成", "晶", "硅"],
    "新能源":   ["能源", "电池", "锂", "光伏", "风电", "储能"],
    "AI算力":   ["智能", "算力", "数据", "云", "万维", "科技"],
    "新材料":   ["材料", "新材", "化工", "碳", "膜", "玻璃", "陶瓷", "硅"],
    "机器人":   ["机器", "自动化", "液压", "精密", "智控"],
}


# ============================================================
# 指标计算
# ============================================================
def _ensure_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """确保 df 中包含策略所需全部指标列（幂等）"""
    for n in (5, 10, 20, 60):
        col = f"MA{n}"
        if col not in df.columns:
            df[col] = df["close"].rolling(n).mean()

    if "volume" in df.columns and "volume_ratio" not in df.columns:
        vol_ma5 = df["volume"].rolling(5).mean()
        df["volume_ratio"] = (df["volume"] / vol_ma5.replace(0, np.nan)).fillna(1.0)

    if "amount" in df.columns and "volume" in df.columns and "vwap" not in df.columns:
        df["vwap"] = (df["amount"] / df["volume"].replace(0, np.nan)).fillna(df["close"])

    if "preclose" in df.columns and "amplitude" not in df.columns:
        df["amplitude"] = (
            (df["high"] - df["low"]) / df["preclose"].replace(0, np.nan) * 100
        ).fillna(0.0)

    return df


# ============================================================
# 策略主体
# ============================================================
class MomentumRelayStrategy(BaseStrategy):
    """尾盘趋势接力量化策略"""

    def __init__(self, config: dict = None):
        self.config = config or CONFIG
        # ---- 回测状态跟踪（仅 is_buy_point / is_sell_point 使用）----
        self._entry_date: str | None = None
        self._entry_low: float | None = None
        self._hold_days: int = 0

    def reset(self):
        """重置回测持仓状态"""
        self._entry_date = None
        self._entry_low = None
        self._hold_days = 0

    # ----------------------------------------------------------
    # 硬性筛选
    # ----------------------------------------------------------
    def _passes_hard_filter(self, df: pd.DataFrame, idx: int) -> bool:
        cfg = self.config["hard_filters"]

        if idx < 60:
            return False

        row = df.iloc[idx]

        # 上市天数（用数据行数近似）
        if len(df) < cfg["days_listed_min"]:
            return False

        # ST 排除
        if cfg["exclude_st"] and "isST" in df.columns:
            if int(row["isST"]) == 1:
                return False

        # 股价范围
        close = float(row["close"])
        if not (cfg["price_min"] <= close <= cfg["price_max"]):
            return False

        # 均线趋势
        ma5 = float(row["MA5"])
        ma10 = float(row["MA10"])
        ma20 = float(row["MA20"])
        ma60 = float(row["MA60"])

        if cfg["ma5_gt_ma10"] and not (ma5 > ma10):
            return False
        if cfg["ma10_gt_ma20"] and not (ma10 > ma20):
            return False
        if cfg["close_above_ma5"] and close <= ma5:
            return False
        if cfg["close_above_ma60"] and close <= ma60:
            return False

        # MA20 拐头向上
        if cfg["ma20_slope_positive"]:
            n = cfg["ma20_slope_days"]
            if idx < n:
                return False
            ma20_prev = float(df.iloc[idx - n]["MA20"])
            if ma20 <= ma20_prev:
                return False

        # 当日量价
        if "turn" in df.columns:
            if float(row["turn"]) < cfg["turnover_rate_min"]:
                return False

        if "volume_ratio" in df.columns:
            if float(row["volume_ratio"]) < cfg["volume_ratio_min"]:
                return False

        if "amplitude" in df.columns:
            if float(row["amplitude"]) < cfg["amplitude_min"]:
                return False

        if "pctChg" in df.columns:
            pct = float(row["pctChg"])
            if not (cfg["return_min"] <= pct <= cfg["return_max"]):
                return False

        # 收阳线
        if float(row["close"]) <= float(row["open"]):
            return False

        return True

    # ----------------------------------------------------------
    # 综合评分（满分 100）
    # ----------------------------------------------------------
    def _calc_score(self, df: pd.DataFrame, idx: int,
                    name: str = "", market_return: float = 0.0) -> float:
        row = df.iloc[idx]
        close = float(row["close"])
        ma5 = float(row["MA5"])
        ma20 = float(row["MA20"])

        # ---- A. 均线趋势强度（25 分）----
        a = 10.0  # 基础多头排列（已通过硬筛）

        # 乖离率 (close - MA5) / MA5
        dev = (close - ma5) / ma5 if ma5 else 0.0
        a += 5.0 if dev <= 0.02 else (3.0 if dev <= 0.04 else 1.0)

        # MA20 五日斜率
        n = self.config["hard_filters"]["ma20_slope_days"]
        ma20_prev = float(df.iloc[idx - n]["MA20"])
        slope = (ma20 - ma20_prev) / ma20_prev if ma20_prev else 0.0
        a += 5.0 if slope > 0.005 else (3.0 if slope > 0.002 else 1.0)

        # 均线发散度 (MA5 - MA20) / MA20
        spread = (ma5 - ma20) / ma20 if ma20 else 0.0
        a += 5.0 if spread > 0.05 else (3.0 if spread > 0.03 else 1.0)

        score_a = min(a, 25.0)

        # ---- B. 当日量价行为（30 分）----
        b = 0.0

        if "pctChg" in df.columns:
            ret = float(row["pctChg"])
            if 1.5 <= ret <= 5.0:
                b += 10.0
            elif 5.0 < ret <= 8.0:
                b += 8.0

        if "volume_ratio" in df.columns:
            vr = float(row["volume_ratio"])
            if vr > 2.0:
                b += 10.0
            elif vr > 1.5:
                b += 7.0
            elif vr > 1.2:
                b += 4.0

        if "turn" in df.columns:
            turn = float(row["turn"])
            if turn >= 10.0:
                b += 5.0
            elif turn >= 8.0:
                b += 4.0
            elif turn >= 5.0:
                b += 2.0

        if "vwap" in df.columns:
            if close >= float(row["vwap"]):
                b += 5.0

        score_b = min(b, 30.0)

        # ---- C. 题材热度（20 分，降级至 15 分）----
        matched = 0
        for _concept, keywords in CONCEPT_KEYWORDS.items():
            if any(kw in name for kw in keywords):
                matched += 1
        score_c = min(matched * 5.0, 15.0)
        # 板块涨幅排名不可用，5 分缺失

        # ---- D. 风险控制（15 分，降级至 10 分）----
        d = 0.0
        if "turn" in df.columns:
            turn = float(row["turn"])
            if 8.0 <= turn <= 15.0:
                d += 5.0
            elif 15.0 < turn <= 25.0:
                d += 3.0
            elif 5.0 <= turn < 8.0:
                d += 2.0

        if "pctChg" in df.columns and idx >= 5:
            recent = df.iloc[idx - 4: idx + 1]["pctChg"].astype(float)
            if (recent >= 9.8).any():
                d += 5.0
        # 机构持仓不可用，5 分缺失
        score_d = min(d, 10.0)

        # ---- E. 大盘环境（10 分）----
        if market_return > 0.5:
            e = 10.0
        elif market_return > 0:
            e = 7.0
        elif market_return > -0.5:
            e = 4.0
        elif market_return > -1.0:
            e = 2.0
        else:
            e = 0.0

        return round(score_a + score_b + score_c + score_d + e, 1)

    # ----------------------------------------------------------
    # 趋势走坏检查（用于 select() 的卖出信号，不依赖持仓状态）
    # ----------------------------------------------------------
    @staticmethod
    def _check_trend_breakdown(df: pd.DataFrame, idx: int) -> bool:
        if idx < 20:
            return False
        row = df.iloc[idx]
        prev = df.iloc[idx - 1]

        close = float(row["close"])
        ma5 = float(row["MA5"])
        ma10 = float(row["MA10"])
        ma20 = float(row["MA20"])
        prev_ma5 = float(prev["MA5"])
        prev_ma10 = float(prev["MA10"])

        # 均线多头转空头（MA5 跌破 MA10）
        if prev_ma5 >= prev_ma10 and ma5 < ma10:
            return True

        # 收盘跌破 MA5
        if close < ma5:
            return True

        # 收盘跌破 MA20
        if close < ma20:
            return True

        return False

    # ----------------------------------------------------------
    # BaseStrategy 抽象方法实现
    # ----------------------------------------------------------
    def is_buy_point(self, df: pd.DataFrame, date: str) -> bool:
        df = _ensure_indicators(df)
        matched = df.index[df["date"] == date]
        if len(matched) == 0:
            return False
        idx = matched[0]

        if not self._passes_hard_filter(df, idx):
            return False

        # 记录入场信息（供回测 is_sell_point 使用）
        self._entry_date = date
        self._entry_low = float(df.iloc[idx]["low"])
        self._hold_days = 0

        return True

    def is_sell_point(self, df: pd.DataFrame, date: str) -> bool:
        df = _ensure_indicators(df)
        matched = df.index[df["date"] == date]
        if len(matched) == 0:
            return False
        idx = matched[0]

        self._hold_days += 1
        row = df.iloc[idx]
        close = float(row["close"])
        ma5 = float(row["MA5"])
        ma10 = float(row["MA10"])

        # 止损 1：收盘跌破 5 日均线
        if close < ma5:
            self.reset()
            return True

        # 止损 2：收盘跌破买入当日最低价
        if self._entry_low is not None and close < self._entry_low:
            self.reset()
            return True

        # 止损 3：趋势破位（MA5 < MA10）
        if ma5 < ma10:
            self.reset()
            return True

        # 止损 4：持仓超 5 日强制平仓
        if self._hold_days >= self.config["stop_loss"]["max_hold_days"]:
            self.reset()
            return True

        return False

    # ----------------------------------------------------------
    # 每日选股主流程（多线程并发）
    # ----------------------------------------------------------
    def select(self, stock_pool: list = None, max_workers: int = 5) -> StrategyResult:
        buy_candidates = []
        sell_signals = []
        watch_list = []
        focus_watch_list = []

        # 大盘环境（baostock 调用，在主线程完成）
        market_return = StrategyHelper.get_index_return()
        print(f"上证指数当日涨跌幅: {market_return:.2f}%")

        if market_return < -1.0:
            print("大盘跌幅超过 1%，暂停买入。")
            return StrategyResult([], [], [], [])

        # 拉取全市场标的，忽略传入的 stock_pool
        with _bs_lock:
            stock_pool = StrategyHelper.get_all_stocks()
        print(f"全市场在市 A 股: {len(stock_pool)} 只")

        buy_th = self.config["scoring"]["buy_score_threshold"]
        watch_th = self.config["scoring"]["watch_score_threshold"]
        focus_gap = self.config["scoring"]["focus_gap"]

        total = len(stock_pool)
        done_count = 0
        done_lock = threading.Lock()

        def _process_stock(stock):
            """单只股票处理：拉数据 → 硬筛 → 评分（线程安全）"""
            nonlocal done_count
            code = stock["code"]
            name = stock["name"]

            try:
                # baostock 非线程安全，加锁保护数据获取
                with _bs_lock:
                    df = StrategyHelper.get_daily_data(code, days=180)

                if len(df) < 60:
                    return None

                # 以下均为纯 pandas 计算，无需加锁
                df = _ensure_indicators(df)
                latest = len(df) - 1
                latest_date = str(df.iloc[latest]["date"])
                close_price = float(df.iloc[latest]["close"])
                close_price = float(df.iloc[latest]["close"])
                row = df.iloc[latest]

                # 卖出信号检查（趋势走坏）
                if self._check_trend_breakdown(df, latest):
                    return {
                        "type": "sell",
                        "signal": StockSignal(
                            code=code, name=name, price=close_price,
                            k_value=0, d_value=0, j_value=0,
                            kdj_status="Sell",
                            last_cross_date=latest_date,
                        ),
                    }

                # 硬性筛选
                if not self._passes_hard_filter(df, latest):
                    return None

                # 综合评分
                score = self._calc_score(df, latest, name, market_return)

                vol_ratio = float(row.get("volume_ratio", 0))
                turn = float(row.get("turn", 0))
                amp = float(row.get("amplitude", 0))
                pct = float(row.get("pctChg", 0))
                ma20_now = float(row["MA20"])
                ma20_prev = float(df.iloc[latest - 5]["MA20"])
                slope = (ma20_now - ma20_prev) / ma20_prev * 100 if ma20_prev else 0.0

                signal = StockSignal(
                    code=code, name=name, price=close_price,
                    k_value=round(vol_ratio, 2),
                    d_value=round(turn, 2),
                    j_value=round(pct, 2),
                    kdj_status="Buy" if score >= buy_th else "Watch",
                    last_cross_date=latest_date,
                    days_after_cross=int(score),
                    score=score,
                    volume_ratio=round(vol_ratio, 2),
                    turnover_rate=round(turn, 2),
                    amplitude=round(amp, 2),
                    pct_change=round(pct, 2),
                    ma20_slope=round(slope, 2),
                )

                if score >= buy_th:
                    return {"type": "buy", "signal": signal}
                elif score >= watch_th:
                    return {
                        "type": "watch",
                        "signal": signal,
                        "focus": score >= buy_th - focus_gap,
                    }
                return None

            except Exception as e:
                print(f"  {code} {name} 处理失败: {e}")
                return None

        # 多线程并发处理
        print(f"开始并发选股（{max_workers} 线程，共 {total} 只）")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(_process_stock, stock) for stock in stock_pool]
            for future in as_completed(futures):
                result = future.result()
                with done_lock:
                    done_count += 1
                    if done_count % 10 == 0 or done_count == total:
                        print(f"  进度: {done_count}/{total}")

                if result is None:
                    continue

                rtype = result["type"]
                if rtype == "sell":
                    sell_signals.append(result["signal"])
                elif rtype == "buy":
                    buy_candidates.append(result["signal"])
                elif rtype == "watch":
                    watch_list.append(result["signal"])
                    if result.get("focus"):
                        focus_watch_list.append(result["signal"])

        # 按评分降序
        buy_candidates.sort(key=lambda x: x.score, reverse=True)
        sell_signals.sort(key=lambda x: x.price)
        watch_list.sort(key=lambda x: x.score, reverse=True)
        focus_watch_list.sort(key=lambda x: x.score, reverse=True)

        # 限制买入数量
        buy_candidates = buy_candidates[:self.config["max_positions"]]

        return StrategyResult(
            golden_cross_list=buy_candidates,
            dead_cross_list=sell_signals,
            watch_list=watch_list,
            focus_watch_list=focus_watch_list,
        )


    # ==========================================
    # 输出
    # ==========================================
    def print_group(self, title, stocks):
        print()
        print("=" * 180)
        print(title)
        print("=" * 180)

        if not stocks:
            print("无")
            return

        for s in stocks:
            print(
                f"{s.name:<10}"
                f"{s.code:<10}"
                f"昨收:{s.price:<8.2f}"
                f"评分:{s.score}"
                # f"D:{s.d_value:<7.2f}"
                # f"{s.kdj_status:<15}"
            
            )


    def build_markdown(
            self,
            golden_cross_list,
            dead_cross_list,
            watch_list,
            focus_watch_list
    ):
        lines = ["## 每日观察"]

        # self.addNotifierText(lines, "🔥候选", golden_cross_list)

        # self.addNotifierText(lines, "🔥卖出", dead_cross_list)

        self.addNotifierText(lines, "⭐观察", watch_list)

        self.addNotifierText(lines, "⭐重点观察", focus_watch_list)

        return "\n".join(lines)


    def addNotifierText(self, lines, gtitle, group):
        lines.append("")
        lines.append("### %s" % gtitle)

        for s in group:
            lines.append(
                f"- {s.name}({s.code}) "
                f"昨收:{s.price:<.2f}"
                f"评分:{s.score}"
                # f"最近交叉:{s.last_cross_date:<12}"
                # f"距今:{s.days_after_cross:<3}天  "
                # f"J连涨:{s.j_up_days}天"
            )


    def onGotReslut(self, result):
        # self.print_group(
        # "候选",
        # result.golden_cross_list
        # )

        # self.print_group(
        #     "卖出",
        #     result.dead_cross_list
        # )

        self.print_group(
            "观察池",
            result.watch_list
        )

        self.print_group(
            "重点观察池",
            result.focus_watch_list
        )


        markdown = self.build_markdown(
            result.golden_cross_list,
            result.dead_cross_list,
            result.watch_list,
            result.focus_watch_list
        )

        # ths = THSImporter()
        # ths.import_target_stocks(result.watch_list)

        notifier = DingTalkNotifier(
            # webhook= os.getenv("DINGTALK_WEBHOOK"),
            # secret=os.getenv("DINGTALK_SECRET")
            webhook="https://oapi.dingtalk.com/robot/send?access_token=99fb571b1dd7c86fed91c2dd53a80549a21c3465ff001ac3696ba86d59802998",
            secret="SEC96d9cb03fa7707d9e69e26956c25882174353d739bfb44a753175992f9fa4015"
        )
        notifier.send_markdown(
            "每日观察",
            markdown
        )

    
   

