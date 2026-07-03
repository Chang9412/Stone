# -*- coding:utf-8 -*-

"""
动量策略 14:30 尾盘价格回测
============================
使用 MomentumRelayStrategy 策略，
买卖执行价采用 5 分钟线提取的 14:30 尾盘价格（回退收盘价）。

用法:
    cd backtest
    source ../venv/bin/activate
    PYTHONPATH=/Users/zhengqiangzhang/Documents/ZZQ/Python/KDJSelector \
    PYTHONUNBUFFERED=1 python -u backtest_momentum_1430.py
"""

import json
import sys
from datetime import datetime

import baostock as bs

from strategy.momentum_relay_strategy import MomentumRelayStrategy
from strategy.strategy_helper import StrategyHelper
from backtest.backtest_engine import BacktestEngine


# 回测参数
BACKTEST_DAYS = 500      # 日线 + 5m 分钟线天数（约 1.5 年）
INITIAL_CASH = 100000
BUY_AMOUNT = 10000


def load_stock_pool():
    with open("../stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)


def run_backtest_for_stock(code, name, strategy, engine):
    """
    对单只股票回测：
      1. 拉日线数据
      2. 拉 5m 分钟线 → 提取 14:30 价格
      3. 引擎用 14:30 价格执行买卖
    """
    try:
        df = StrategyHelper.get_daily_data(code, days=BACKTEST_DAYS)
        if len(df) < 60:
            return None, None, f"{name}({code}) 数据不足(天数={len(df)})"

        # 拉 5m 分钟线获取 14:30 价格
        intraday_prices = StrategyHelper.get_afternoon_prices(code, days=BACKTEST_DAYS)

        # 策略状态重置（动量策略有持仓跟踪状态）
        strategy.reset()

        result, trades, _ = engine.run(df, intraday_prices=intraday_prices)
        return result, trades, None

    except Exception as e:
        return None, None, f"{name}({code}) {str(e)[:60]}"


def print_trade_details(code, name, trades):
    print(f"\n{'-' * 100}")
    print(f"  [{code}] {name}")
    print(f"{'-' * 100}")
    print(f"  {'No':<4} {'BuyDate':<12} {'BuyPrice':>9} {'BuyType':<7} {'SellDate':<12} {'SellPrice':>9} {'SellType':<7} {'Shares':>6} {'PnL':>10} {'Ret':>7}")
    print(f"  {'-' * 96}")

    for i, t in enumerate(trades, 1):
        profit_str = f"+{t.profit:,.0f}" if t.profit >= 0 else f"{t.profit:,.0f}"
        print(
            f"  {i:<4} {t.buy_date:<12} {t.buy_price:>9.2f} {t.buy_price_type:<7} "
            f"{t.sell_date:<12} {t.sell_price:>9.2f} {t.sell_price_type:<7} "
            f"{t.shares:>6} {profit_str:>10} {t.profit_pct:>+6.2f}%"
        )

    wins = [t for t in trades if t.profit > 0]
    losses = [t for t in trades if t.profit <= 0]
    total_profit = sum(t.profit for t in trades)
    print(f"  {'-' * 96}")
    print(
        f"  Total: {len(trades)} trades (W{len(wins)}/L{len(losses)})  "
        f"PnL {total_profit:+,.0f}  "
        f"Avg {total_profit/len(trades):+,.0f}" if trades else
        f"  Total: 0 trades"
    )


def main():
    bs.login()

    stock_pool = load_stock_pool()
    strategy = MomentumRelayStrategy()
    engine = BacktestEngine(strategy, initial_cash=INITIAL_CASH, buy_amount=BUY_AMOUNT)

    report_lines = []
    report_lines.append("=" * 115)
    report_lines.append(f"  MomentumRelayStrategy 14:30 回测报告  ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    report_lines.append("=" * 115)
    report_lines.append(f"  股票池: {len(stock_pool)} 只  |  回测天数: {BACKTEST_DAYS}  |  单笔: {BUY_AMOUNT:,}  |  初始资金: {INITIAL_CASH:,}")
    report_lines.append(f"  {'-' * 111}")
    report_lines.append(f"  {'Code':<8} {'Name':<10} {'Trd':>4} {'Win':>3} {'Los':>3} {'WinR':>5} {'Ret%':>8} {'PnL':>10} {'14:30':>6}")
    report_lines.append(f"  {'-' * 111}")

    print("\n".join(report_lines))

    results = []
    total_trades = 0
    total_wins = 0
    total_losses = 0
    total_profit_all = 0.0
    total_1430_trades = 0  # 使用 14:30 价格的交易笔数

    for stock in stock_pool:
        code = stock["code"]
        name = stock["name"]
        result, trades, error = run_backtest_for_stock(code, name, strategy, engine)

        if error:
            line = f"  {code:<8} {name:<10} {'--':>4} {'--':>3} {'--':>3} {'--':>5} {'--':>8} {'--':>10}  {error}"
            print(line)
            report_lines.append(line)
            continue

        wins = [t for t in trades if t.profit > 0]
        losses = [t for t in trades if t.profit <= 0]
        wr = len(wins) / len(trades) * 100 if trades else 0

        # 统计 14:30 价格使用率
        t1430_count = sum(1 for t in trades if t.buy_price_type == "14:30")

        total_trades += result.total_trade_count
        total_wins += result.win_count
        total_losses += result.lose_count
        total_profit_all += result.total_profit
        total_1430_trades += t1430_count

        t1430_pct = f"{t1430_count}/{len(trades)}" if trades else "0/0"

        line = (
            f"  {code:<8} {name:<10} {result.total_trade_count:>4} {result.win_count:>3} {result.lose_count:>3} "
            f"{wr:>4.0f}% {result.total_profit_pct:>+7.2f}% {result.total_profit:>+10,.0f} {t1430_pct:>6}"
        )
        print(line)
        report_lines.append(line)

        if trades:
            results.append((code, name, trades))

    # 汇总
    report_lines.append(f"  {'-' * 111}")
    wr_total = total_wins / total_trades * 100 if total_trades else 0
    t1430_rate = total_1430_trades / total_trades * 100 if total_trades else 0
    summary_line = (
        f"  {'TOTAL':<8} {'':<10} {total_trades:>4} {total_wins:>3} {total_losses:>3} "
        f"{wr_total:>4.0f}% {'':>8} {total_profit_all:>+10,.0f} {total_1430_trades:>6}"
    )
    print(summary_line)
    report_lines.append(summary_line)
    report_lines.append(f"  ({len(results)} stocks with trades, 14:30 price used in {t1430_rate:.0f}% of trades)")

    # 交易明细
    report_lines.append("\n" + "=" * 115)
    report_lines.append("  Trade Details")
    report_lines.append("=" * 115)

    for code, name, trades in results:
        lines = []
        lines.append(f"\n{'-' * 100}")
        lines.append(f"  [{code}] {name}")
        lines.append(f"{'-' * 100}")
        lines.append(f"  {'No':<4} {'BuyDate':<12} {'BuyPrice':>9} {'Type':<7} {'SellDate':<12} {'SellPrice':>9} {'Type':<7} {'Shares':>6} {'PnL':>10} {'Ret':>7}")
        lines.append(f"  {'-' * 96}")

        for i, t in enumerate(trades, 1):
            profit_str = f"+{t.profit:,.0f}" if t.profit >= 0 else f"{t.profit:,.0f}"
            lines.append(
                f"  {i:<4} {t.buy_date:<12} {t.buy_price:>9.2f} {t.buy_price_type:<7} "
                f"{t.sell_date:<12} {t.sell_price:>9.2f} {t.sell_price_type:<7} "
                f"{t.shares:>6} {profit_str:>10} {t.profit_pct:>+6.2f}%"
            )

        wins = [t for t in trades if t.profit > 0]
        losses = [t for t in trades if t.profit <= 0]
        total_profit = sum(t.profit for t in trades)
        lines.append(f"  {'-' * 96}")
        if trades:
            lines.append(
                f"  Total: {len(trades)} trades (W{len(wins)}/L{len(losses)})  "
                f"PnL {total_profit:+,.0f}  Avg {total_profit/len(trades):+,.0f}"
            )

        for l in lines:
            print(l)
        report_lines.extend(lines)

    # TOP5 盈利 & 高胜率
    if results:
        report_lines.append("\n" + "=" * 115)
        report_lines.append("  TOP 5 Profit")
        report_lines.append("=" * 115)

        profit_ranked = sorted(results, key=lambda x: sum(t.profit for t in x[2]), reverse=True)
        for code, name, trades in profit_ranked[:5]:
            total_p = sum(t.profit for t in trades)
            report_lines.append(f"  {name:<10} ({code})  PnL: {total_p:+,.0f}  Trades: {len(trades)}")

        report_lines.append("\n" + "=" * 115)
        report_lines.append("  TOP 5 Win Rate (>= 3 trades)")
        report_lines.append("=" * 115)

        win_ranked = sorted(
            [r for r in results if len(r[2]) >= 3],
            key=lambda x: len([t for t in x[2] if t.profit > 0]) / len(x[2]),
            reverse=True
        )
        for code, name, trades in win_ranked[:5]:
            wr = len([t for t in trades if t.profit > 0]) / len(trades) * 100
            total_p = sum(t.profit for t in trades)
            report_lines.append(f"  {name:<10} ({code})  WinRate: {wr:.0f}%  PnL: {total_p:+,.0f}  Trades: {len(trades)}")

    # 最终汇总
    report_lines.append(f"\n{'=' * 115}")
    report_lines.append(
        f"  Done: {len(stock_pool)} stocks  {total_trades} trades  "
        f"{wr_total:.0f}% win rate  PnL {total_profit_all:+,.0f}  "
        f"14:30 price: {t1430_rate:.0f}% of trades"
    )
    report_lines.append(f"{'=' * 115}\n")

    print("\n".join(report_lines[-3:]))

    # 保存报告
    report_path = f"backtest_momentum_1430_{datetime.now().strftime('%Y-%m-%d')}.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    print(f"Report saved to: {report_path}")

    bs.logout()


if __name__ == "__main__":
    main()
