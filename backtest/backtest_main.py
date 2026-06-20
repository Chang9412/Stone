import json
import baostock as bs
from strategy.strategy_helper import StrategyHelper
from strategy.kdj_strategy import KDJStrategy
from backtest.backtest_engine import BacktestEngine


def load_stock_pool():
    with open("../stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)


def run_backtest_for_stock(code, name, strategy, engine):
    try:
        df = StrategyHelper.get_daily_data(code, days=1200)
        if len(df) < 30:
            return None, None, f"{name}({code}) 数据不足(天数={len(df)})"
        result, trades, _ = engine.run(df)
        return result, trades, None
    except Exception as e:
        return None, None, f"{name}({code}) {str(e)[:50]}"


def print_trade_details(code, name, trades):
    print(f"\n{'─' * 90}")
    print(f"  [{code}] {name}")
    print(f"{'─' * 90}")
    print(f"  {'序号':<4} {'买入日期':<12} {'买入价':>8} {'卖出日期':<12} {'卖出价':>8} {'股数':>5} {'投入':>8} {'盈亏':>10} {'收益率':>8}")
    print(f"  {'─' * 86}")

    for i, t in enumerate(trades, 1):
        cost = t.shares * t.buy_price
        profit_str = f"+{t.profit:,.0f}" if t.profit >= 0 else f"{t.profit:,.0f}"
        print(
            f"  {i:<4} {t.buy_date:<12} {t.buy_price:>8.2f} "
            f"{t.sell_date:<12} {t.sell_price:>8.2f} "
            f"{t.shares:>5} {t.amount:>8,.0f} {profit_str:>10} {t.profit_pct:>+7.2f}%"
        )

    wins = [t for t in trades if t.profit > 0]
    losses = [t for t in trades if t.profit <= 0]
    total_profit = sum(t.profit for t in trades)
    total_cost = sum(t.shares * t.buy_price for t in trades)
    print(f"  {'─' * 86}")
    print(
        f"  合计: {len(trades)}笔 (赢{len(wins)}/亏{len(losses)})  "
        f"交易总额{total_cost:,.0f}  总盈亏{total_profit:+,.0f}  "
        f"均笔{total_profit/len(trades):+,.0f}"
    )


def main():
    bs.login()

    stock_pool = load_stock_pool()
    strategy = KDJStrategy()
    engine = BacktestEngine(strategy, initial_cash=100000, buy_amount=10000)

    print("\n" + "=" * 110)
    print("                              批量回测报告")
    print("=" * 110)
    print(f"  股票池: {len(stock_pool)} 只  |  单笔买入: 10,000 元  |  初始资金: 100,000 元")
    print(f"  {'─' * 106}")
    print(f"  {'代码':<10} {'名称':<10} {'笔数':>4} {'赢':>3} {'亏':>3} {'胜率':>6} {'收益':>8} {'总盈亏':>10}")
    print(f"  {'─' * 106}")

    results = []
    total_trades = 0
    total_wins = 0
    total_losses = 0
    total_profit_all = 0.0

    for stock in stock_pool:
        code = stock["code"]
        name = stock["name"]
        result, trades, error = run_backtest_for_stock(code, name, strategy, engine)

        if error:
            print(f"  {code:<10} {name:<10} {'─':>4} {'─':>3} {'─':>3} {'─':>6} {'─':>8}  {error}")
            continue

        wins = [t for t in trades if t.profit > 0]
        losses = [t for t in trades if t.profit <= 0]
        wr = len(wins) / len(trades) * 100 if trades else 0

        total_trades += result.total_trade_count
        total_wins += result.win_count
        total_losses += result.lose_count
        total_profit_all += result.total_profit

        print(
            f"  {code:<10} {name:<10} {result.total_trade_count:>4} {result.win_count:>3} {result.lose_count:>3} "
            f"{wr:>5.0f}% {result.total_profit_pct:>+7.2f}% {result.total_profit:>+10,.0f}"
        )

        if trades:
            results.append((code, name, trades))

    # 汇总
    print(f"  {'─' * 106}")
    wr_total = total_wins / total_trades * 100 if total_trades else 0
    print(
        f"  {'合计':<10} {'':<10} {total_trades:>4} {total_wins:>3} {total_losses:>3} "
        f"{wr_total:>5.0f}% {'':>8} {total_profit_all:>+10,.0f}"
    )
    print(f"  ({len(results)} 只股票产生交易)")

    # 交易明细
    print("\n" + "=" * 110)
    print("                              交易明细")
    print("=" * 110)

    for code, name, trades in results:
        print_trade_details(code, name, trades)

    print(f"\n{'=' * 110}")
    print(f"  回测完成: {len(stock_pool)} 只标的  {total_trades} 笔交易  {wr_total:.0f}% 胜率  总盈亏 {total_profit_all:+,.0f} 元")
    print(f"{'=' * 110}\n")

    bs.logout()


if __name__ == "__main__":
    main()
