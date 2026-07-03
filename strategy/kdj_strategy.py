from enum import Enum
import json
import os
import pandas as pd
import numpy as np
from datetime import datetime
from model.stock_signal import StockSignal
from model.strategy_result import StrategyResult
from strategy.base_strategy import BaseStrategy
from strategy.strategy_helper import StrategyHelper
from ths_importer import THSImporter
from notifier.dingtalk_notifier import DingTalkNotifier
from notifier.excel_exporter import export_to_excel

class KDJStatus(Enum):
    UNKNOWN = "unknown"
    GOLDEN_CROSS = "GoldenCross"
    DEAD_CROSS = "DeadCross"


def calc_kdj(df, n=9):
    low_n = df["low"].rolling(n).min()
    high_n = df["high"].rolling(n).max()
    rsv = ((df["close"] - low_n) / (high_n - low_n) * 100).fillna(0)
    k_list, d_list = [], []
    k_prev = d_prev = 50
    for r in rsv:
        k = (2 * k_prev + r) / 3
        d = (2 * d_prev + k) / 3
        k_list.append(k)
        d_list.append(d)
        k_prev, d_prev = k, d
    df["K"] = k_list
    df["D"] = d_list
    df["J"] = 3 * df["K"] - 2 * df["D"]
    return df


def calc_rsi(df, n=14):
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)
    avg_gain = gain.rolling(n, min_periods=1).mean()
    avg_loss = loss.rolling(n, min_periods=1).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))
    return df


def _ensure_indicators(df):
    if "K" not in df.columns:
        calc_kdj(df)
    if "RSI" not in df.columns:
        calc_rsi(df)
    if "MA5" not in df.columns:
        df["MA5"] = df["close"].rolling(5).mean()
        df["MA10"] = df["close"].rolling(10).mean()
        df["MA20"] = df["close"].rolling(20).mean()
    return df


def is_golden_cross(df, idx):
    if idx <= 0:
        return False
    return df.iloc[idx - 1]["K"] <= df.iloc[idx - 1]["D"] and df.iloc[idx]["K"] > df.iloc[idx]["D"]


def is_dead_cross(df, idx):
    if idx <= 0:
        return False
    return df.iloc[idx - 1]["K"] >= df.iloc[idx - 1]["D"] and df.iloc[idx]["K"] < df.iloc[idx]["D"]


def find_last_cross(df, start_index=None, start_date=None):
    if start_index is None:
        if start_date is not None:
            matched = df.index[df["date"] == start_date]
            if len(matched) == 0:
                raise Exception(f"日期 {start_date} 不存在")
            start_index = matched[0]
        else:
            start_index = len(df) - 1
    for idx in range(start_index, 0, -1):
        if is_dead_cross(df, idx):
            return KDJStatus.DEAD_CROSS, df.iloc[idx]["date"], start_index - idx
        if is_golden_cross(df, idx):
            return KDJStatus.GOLDEN_CROSS, df.iloc[idx]["date"], start_index - idx
    return KDJStatus.UNKNOWN, "", 0


def calc_j_up_days(df):
    count = 0
    for idx in range(len(df) - 1, 0, -1):
        if df.iloc[idx]["J"] > df.iloc[idx - 1]["J"]:
            count += 1
        else:
            break
    return count


def get_latest_trade_index(df):
    latest = len(df) - 1
    if latest <= 0:
        raise Exception("数据不足")
    return latest, latest - 1


class KDJStrategy(BaseStrategy):

    def is_buy_point(self, df: pd.DataFrame, date: str) -> bool:
        df = _ensure_indicators(df)
        matched = df.index[df["date"] == date]
        if len(matched) == 0:
            return False
        idx = matched[0]
        if idx < 20:
            return False

        row = df.iloc[idx]
        prev = df.iloc[idx - 1]

        rsi = float(row["RSI"])
        prev_rsi = float(prev["RSI"])
        j = float(row["J"])
        prev_j = float(prev["J"])
        k = float(row["K"])
        d = float(row["D"])
        close = float(row["close"])
        prev_close = float(prev["close"])
        ma5 = float(row["MA5"])
        ma10 = float(row["MA10"])
        ma20 = float(row["MA20"])

        # 信号1: 中期趋势向上 + RSI/KDJ 双超卖反弹
        trend_up = close > ma20 and ma10 > ma20
        if trend_up and rsi < 25 and rsi > prev_rsi and j < 12 and j > prev_j:
            return True

        # 信号2: 均线完美多头 + 金叉 + RSI 强势
        aligned = ma5 > ma10 and ma10 > ma20
        if aligned and is_golden_cross(df, idx) and rsi > 40 and j > prev_j:
            return True

        # 信号3: RSI 深度超卖 + J 极低反转 + 短趋势确认
        if rsi < 20 and rsi > prev_rsi and j < 3 and j > prev_j and k < d and close > ma5:
            return True

        return False

    def is_sell_point(self, df: pd.DataFrame, date: str) -> bool:
        df = _ensure_indicators(df)
        matched = df.index[df["date"] == date]
        if len(matched) == 0:
            return False
        idx = matched[0]
        if idx < 20:
            return False

        row = df.iloc[idx]
        prev = df.iloc[idx - 1]

        rsi = float(row["RSI"])
        prev_rsi = float(prev["RSI"])
        j = float(row["J"])
        prev_j = float(prev["J"])
        close = float(row["close"])
        ma20 = float(row["MA20"])
        prev_close = float(prev["close"])

        # 信号1: RSI/KDJ 双超买回落
        if rsi > 72 and rsi < prev_rsi and j > 50 and j < prev_j:
            return True

        # 信号2: KDJ 死叉 + RSI 走弱
        if is_dead_cross(df, idx) and rsi < 50 and j < prev_j:
            return True

        # 信号3: 跌破 MA20 趋势破位
        if close < ma20 and prev_close >= ma20 and j < prev_j:
            return True

        # 信号4: RSI 极端超买 快速止盈
        if rsi > 78 and j < prev_j:
            return True

        # 信号5: J值深度超卖 紧急止损
        if j < -5 and j < prev_j:
            return True

        return False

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
                df = StrategyHelper.get_daily_data(code)
                if len(df) < 30:
                    continue
                print(f"成功获取 {name} 数据")
                df = calc_kdj(df)
                calc_rsi(df)
                latest, yesterday = get_latest_trade_index(df)
                latest_date = df.iloc[latest]["date"]
                current_k = float(df.iloc[latest]["K"])
                current_d = float(df.iloc[latest]["D"])
                current_j = float(df.iloc[latest]["J"])
                close_price = float(df.iloc[latest]["close"])
                j_up_days = calc_j_up_days(df)

                if self.is_buy_point(df, latest_date):
                    golden_cross_list.append(StockSignal(
                        code=code, name=name, price=close_price,
                        k_value=current_k, d_value=current_d, j_value=current_j,
                        kdj_status=KDJStatus.GOLDEN_CROSS.value,
                        last_cross_date=latest_date, days_after_cross=0,
                        j_up_days=j_up_days
                    ))
                    continue

                if self.is_sell_point(df, latest_date):
                    dead_cross_list.append(StockSignal(
                        code=code, name=name, price=close_price,
                        k_value=current_k, d_value=current_d, j_value=current_j,
                        kdj_status=KDJStatus.DEAD_CROSS.value,
                        last_cross_date=latest_date, days_after_cross=0,
                        j_up_days=j_up_days
                    ))
                    continue

                last_status, last_date, days_after_cross = find_last_cross(df)
                if last_status == KDJStatus.DEAD_CROSS and current_j < 10:
                    signal = StockSignal(
                        code=code, name=name, price=close_price,
                        k_value=current_k, d_value=current_d, j_value=current_j,
                        kdj_status=KDJStatus.DEAD_CROSS.value,
                        last_cross_date=last_date, days_after_cross=days_after_cross,
                        j_up_days=j_up_days
                    )
                    # if j_up_days >= 1 and abs(current_k - current_d) < 8.0:
                    if current_j < -5:
                        focus_watch_list.append(signal)
                    elif j_up_days >= 1 and abs(current_k - current_d) < 5.0:
                        focus_watch_list.append(signal)

            except Exception as e:
                print(f"{code} {name} 处理失败: {e}")

        golden_cross_list.sort(key=lambda x: x.j_value)
        dead_cross_list.sort(key=lambda x: x.j_value)
        watch_list.sort(key=lambda x: x.j_value)
        focus_watch_list.sort(key=lambda x: x.j_value)

        return StrategyResult(golden_cross_list, dead_cross_list, watch_list, focus_watch_list)



    # ==========================================
    # 昨日重点观察 — 保存 / 加载 / 获取今日涨幅
    # ==========================================

    _FOCUS_WATCH_FILE = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "output", "focus_watch_prev.json"
    )

    def _save_focus_watch(self, focus_watch_list):
        """保存今日重点观察列表到 JSON 文件，供下次运行时回溯"""
        data = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "stocks": [
                {
                    "code": s.code,
                    "name": s.name,
                    "price": s.price,
                    "j_value": s.j_value,
                    "last_cross_date": s.last_cross_date,
                }
                for s in focus_watch_list
            ]
        }
        os.makedirs(os.path.dirname(self._FOCUS_WATCH_FILE), exist_ok=True)
        with open(self._FOCUS_WATCH_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"已保存今日重点观察 ({len(focus_watch_list)} 只) 到 {self._FOCUS_WATCH_FILE}")

    def _load_prev_focus_watch(self):
        """加载上次运行保存的重点观察列表，无文件返回 None"""
        if not os.path.exists(self._FOCUS_WATCH_FILE):
            return None
        try:
            with open(self._FOCUS_WATCH_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"读取历史重点观察文件失败: {e}")
            return None

    def _get_today_pct_change(self, code: str) -> float:
        """获取某只股票最新交易日的涨跌幅（%），失败返回 None"""
        try:
            df = StrategyHelper.get_daily_data(code, days=5)
            if len(df) == 0:
                return None
            pct = float(df.iloc[-1]["pctChg"])
            return pct
        except Exception:
            return None

    def _build_prev_focus_section(self, prev_data):
        """
        根据上次保存的重点观察列表，获取今日涨幅，构建 Markdown 段落
        返回 (markdown_lines, has_data)
        """
        lines = []
        if not prev_data or not prev_data.get("stocks"):
            return lines, False

        prev_date = prev_data.get("date", "未知日期")
        stocks = prev_data["stocks"]
        lines.append("")
        lines.append(f"### 📊 昨日重点观察今日表现（{prev_date}）")
        lines.append("")

        up_count = 0
        down_count = 0
        total_pct = 0.0
        valid_count = 0

        for s in stocks:
            code = s["code"]
            name = s["name"]
            prev_price = s.get("price", 0)
            pct = self._get_today_pct_change(code)

            if pct is None:
                lines.append(f"- {name}({code}) 昨收:{prev_price:.2f} 今日涨幅: 获取失败")
                continue

            valid_count += 1
            total_pct += pct
            if pct >= 0:
                up_count += 1
                arrow = "🔴"  # A股红色=涨
            else:
                down_count += 1
                arrow = "🟢"  # A股绿色=跌

            lines.append(
                f"- {arrow} {name}({code}) "
                f"昨收:{prev_price:.2f} "
                f"今日:{pct:+.2f}%"
            )

        if valid_count > 0:
            avg_pct = total_pct / valid_count
            lines.append("")
            lines.append(
                f"> 共 {valid_count} 只  "
                f"涨:{up_count} 跌:{down_count}  "
                f"平均涨幅:{avg_pct:+.2f}%"
            )

        return lines, True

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
                f"收盘价:{s.price:<8.2f}"
                # f"K:{s.k_value:<7.2f}"
                # f"D:{s.d_value:<7.2f}"
                f"J:{s.j_value:<7.2f}"
                # f"{s.kdj_status:<15}"
                f"最近交叉:{s.last_cross_date:<12}"
                f"距今:{s.days_after_cross:<3}天  "
                f"J连涨:{s.j_up_days}天"
            )


    def build_markdown(
            self,
            golden_cross_list,
            dead_cross_list,
            watch_list,
            focus_watch_list,
            prev_focus_section=None
    ):
        lines = ["## 每日观察"]

        # 昨日重点观察今日表现（放在最前面，优先关注）
        if prev_focus_section:
            lines.extend(prev_focus_section)

        # self.addNotifierText(lines, "🔥昨日金叉", golden_cross_list)

        # self.addNotifierText(lines, "🔥昨日死叉", dead_cross_list)

        self.addNotifierText(lines, "⭐持续观察", watch_list)

        self.addNotifierText(lines, "⭐重点观察", focus_watch_list)

        return "\n".join(lines)


    def addNotifierText(self, lines, gtitle, group):
        lines.append("")
        lines.append("### %s" % gtitle)

        for s in group:
            lines.append(
                f"- {s.name}({s.code}) "
                f"昨收:{s.price:<.2f}"
                f" J:{s.j_value:<.2f}"
                # f"最近交叉:{s.last_cross_date:<12}"
                # f"距今:{s.days_after_cross:<3}天  "
                # f"J连涨:{s.j_up_days}天"
            )


    def onGotReslut(self, result):
        self.print_group(
        "昨日金叉",
        result.golden_cross_list
        )

        self.print_group(
            "昨日死叉",
            result.dead_cross_list
        )

        self.print_group(
            "观察池",
            result.watch_list
        )

        self.print_group(
            "重点观察池",
            result.focus_watch_list
        )

        export_to_excel(
            result.golden_cross_list,
            result.dead_cross_list,
            result.watch_list,
            result.focus_watch_list
        )

        # 加载上次保存的重点观察列表，获取今日涨幅
        prev_data = self._load_prev_focus_watch()
        prev_focus_section = None
        if prev_data:
            print(f"发现上次重点观察记录（{prev_data.get('date', '?')}），正在获取今日涨幅...")
            prev_focus_section, has_data = self._build_prev_focus_section(prev_data)
            if has_data:
                print("昨日重点观察今日表现已生成")
        else:
            print("无历史重点观察记录，跳过回溯")

        markdown = self.build_markdown(
            result.golden_cross_list,
            result.dead_cross_list,
            result.watch_list,
            result.focus_watch_list,
            prev_focus_section=prev_focus_section
        )

        ths = THSImporter()
        ths.import_target_stocks(result.focus_watch_list)

        notifier = DingTalkNotifier(
            # webhook= os.getenv("DINGTALK_WEBHOOK"),
            # secret=os.getenv("DINGTALK_SECRET")
            webhook="https://oapi.dingtalk.com/robot/send?access_token=ba1c85d37a13f13deb9e2651f423a68c4b28423dac41e9bc7a1e6648e2b47727",
            secret="SEC913d695b9d41ce8cb41ebbd0803f45097d1534a0d3ae22559b74e3b49c8bc4fb"
        )
        notifier.send_markdown(
            "每日观察",
            markdown
        )

        # 保存今日重点观察列表，供下次运行回溯
        self._save_focus_watch(result.focus_watch_list)

    
   

