from backtest.trade import Trade
from backtest.backtest_result import BacktestResult
from strategy.base_strategy import BaseStrategy


class BacktestEngine:

    def __init__(self, strategy: BaseStrategy, initial_cash=100000, buy_amount=10000):
        self.strategy = strategy
        self.initial_cash = initial_cash
        self.buy_amount = buy_amount
        self.equity_curve = []

    def run(self, df, intraday_prices: dict = None):
        """
        运行回测。

        参数:
            df: 日线 DataFrame（含 date, open, high, low, close 等列）
            intraday_prices: 可选，{date_str: price} 字典。
                当传入时，买卖执行价优先使用该字典中的价格（如14:30尾盘价），
                找不到对应日期则回退到日线收盘价。
                策略信号判断仍使用日线数据，不受影响。
        """
        cash = self.initial_cash
        current_trade = None
        trades = []

        for idx in range(30, len(df)):
            date = df.iloc[idx]["date"]
            close_price = float(df.iloc[idx]["close"])

            # 确定执行价格：优先 14:30 尾盘价，回退收盘价
            exec_price = close_price
            exec_price_type = "close"
            if intraday_prices and date in intraday_prices:
                exec_price = float(intraday_prices[date])
                exec_price_type = "14:30"

            if current_trade is None:
                if self.strategy.is_buy_point(df, date):
                    shares = int(self.buy_amount / exec_price)
                    if shares <= 0:
                        continue
                    current_trade = Trade(
                        buy_date=date, buy_price=exec_price,
                        amount=self.buy_amount, shares=shares,
                        buy_price_type=exec_price_type
                    )
                    cash -= shares * exec_price
                    self.equity_curve.append((date, cash))
            else:
                if self.strategy.is_sell_point(df, date):
                    current_trade.sell_date = date
                    current_trade.sell_price = exec_price
                    current_trade.sell_price_type = exec_price_type
                    value = current_trade.shares * exec_price
                    cost = current_trade.shares * current_trade.buy_price
                    profit = value - cost
                    current_trade.profit = profit
                    current_trade.profit_pct = profit / cost * 100
                    cash += value
                    trades.append(current_trade)
                    current_trade = None
                    self.equity_curve.append((date, cash))

        if current_trade:
            last_date = df.iloc[-1]["date"]
            last_price = float(df.iloc[-1]["close"])
            # 未平仓也优先用14:30价
            if intraday_prices and last_date in intraday_prices:
                last_price = float(intraday_prices[last_date])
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
