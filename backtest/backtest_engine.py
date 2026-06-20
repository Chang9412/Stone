from backtest.trade import Trade
from backtest.backtest_result import BacktestResult
from strategy.base_strategy import BaseStrategy


class BacktestEngine:

    def __init__(self, strategy: BaseStrategy, initial_cash=100000, buy_amount=10000):
        self.strategy = strategy
        self.initial_cash = initial_cash
        self.buy_amount = buy_amount
        self.equity_curve = []

    def run(self, df):
        cash = self.initial_cash
        current_trade = None
        trades = []

        for idx in range(30, len(df)):
            date = df.iloc[idx]["date"]
            close_price = float(df.iloc[idx]["close"])

            if current_trade is None:
                if self.strategy.is_buy_point(df, date):
                    shares = int(self.buy_amount / close_price)
                    current_trade = Trade(
                        buy_date=date, buy_price=close_price,
                        amount=self.buy_amount, shares=shares
                    )
                    cash -= shares * close_price
                    self.equity_curve.append((date, cash))
            else:
                if self.strategy.is_sell_point(df, date):
                    current_trade.sell_date = date
                    current_trade.sell_price = close_price
                    value = current_trade.shares * close_price
                    cost = current_trade.shares * current_trade.buy_price
                    profit = value - cost
                    current_trade.profit = profit
                    current_trade.profit_pct = profit / cost * 100
                    cash += value
                    trades.append(current_trade)
                    current_trade = None
                    self.equity_curve.append((date, cash))

        if current_trade:
            last_price = float(df.iloc[-1]["close"])
            cash += current_trade.shares * last_price

        total_profit = cash - self.initial_cash
        total_profit_pct = total_profit / self.initial_cash * 100
        win_count = len([t for t in trades if t.profit > 0])
        lose_count = len(trades) - win_count
        win_rate = (win_count / len(trades) * 100) if trades else 0

        return BacktestResult(
            total_trade_count=len(trades),
            win_count=win_count,
            lose_count=lose_count,
            win_rate=win_rate,
            total_profit=total_profit,
            total_profit_pct=total_profit_pct,
            final_assets=cash
        ), trades, self.equity_curve
