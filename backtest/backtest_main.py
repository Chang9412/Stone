import baostock as bs

from strategy.strategy_helper import StrategyHelper
from backtest.backtest_engine import BacktestEngine
from export_backtest_excel import export_backtest_excel

def main():
    bs.login()

    code = "300418"

    df = StrategyHelper.get_daily_data(
        code,
        days=600,
    )

    engine = BacktestEngine(
        initial_cash=100000,
        buy_amount=10000
    )

    result, trades, equity_curve = engine.run(df)

    print("\n========== 回测结果 ==========")

    print("交易次数:", result.total_trade_count)
    print("盈利次数:", result.win_count)
    print("亏损次数:", result.lose_count)
    print("胜率: %.2f%%" % result.win_rate)
    print("收益率: %.2f%%" % result.total_profit_pct)
    print("最终资产:", result.final_assets)

    # =========================
    # 导出 Excel
    # =========================
    file_path = export_backtest_excel(
        code=code,
        trades=trades,
        equity_curve=equity_curve,
        initial_cash=100000
    )

    print("\nExcel已生成：", file_path)

    bs.logout()


if __name__ == "__main__":
    main()
