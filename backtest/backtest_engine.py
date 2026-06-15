from trade import Trade
from backtest_result import BacktestResult

from strategy.kdj_strategy import (
    calc_kdj,
    is_golden_cross,
    calc_j_up_days,
    find_last_cross
)

BUY_AMOUNT = 10000


class BacktestEngine:

    def __init__(
            self,
            initial_cash=100000,
            buy_amount=10000
    ):

        self.initial_cash = initial_cash
        self.buy_amount = buy_amount
        self.equity_curve = []

    def run(self, df):

        df = calc_kdj(df)

        cash = self.initial_cash

        current_trade = None

        trades = []

        for idx in range(30, len(df)):

            row = df.iloc[idx]

            date = row["date"]

            close_price = float(row["close"])

            current_j = float(row["J"])

            # =====================
            # 买入
            # =====================

            if current_trade is None:

                j_up_days = calc_j_up_days(
                    df.iloc[: idx + 1]
                )

                j_cross = find_last_cross(df, start_date=date)

                # if current_j < 0 and j_up_days >= 2:
                if current_j < -10:

                    shares = int(
                        self.buy_amount
                        / close_price
                    )

                    current_trade = Trade(
                        buy_date=date,
                        buy_price=close_price,
                        amount=self.buy_amount,
                        shares=shares
                    )

                    cash -= shares * close_price

                    self.equity_curve.append(
                        (date, cash)
                    )

            # =====================
            # 卖出
            # =====================

            else:

                if is_golden_cross(df, idx):

                    current_trade.sell_date = date
                    current_trade.sell_price = close_price

                    value = (
                        current_trade.shares
                        * close_price
                    )

                    cost = (
                        current_trade.shares
                        * current_trade.buy_price
                    )

                    profit = value - cost

                    current_trade.profit = profit

                    current_trade.profit_pct = (
                            profit
                            / cost
                            * 100
                    )

                    cash += value

                    trades.append(
                        current_trade
                    )

                    current_trade = None

                    self.equity_curve.append(
                        (date, cash)
                    )

        # 未卖出持仓按今天收盘价计算

        if current_trade:

            last_price = float(
                df.iloc[-1]["close"]
            )

            value = (
                current_trade.shares
                * last_price
            )

            cash += value

        total_profit = (
                cash
                - self.initial_cash
        )

        total_profit_pct = (
                total_profit
                / self.initial_cash
                * 100
        )

        win_count = len(
            [
                t
                for t in trades
                if t.profit > 0
            ]
        )

        lose_count = len(trades) - win_count

        win_rate = (
                win_count
                / len(trades)
                * 100
        ) if trades else 0

        return BacktestResult(
            total_trade_count=len(trades),
            win_count=win_count,
            lose_count=lose_count,
            win_rate=win_rate,
            total_profit=total_profit,
            total_profit_pct=total_profit_pct,
            final_assets=cash
        ), trades, self.equity_curve