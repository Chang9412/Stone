# -*- coding:utf-8 -*-

import json
from notifier.dingtalk_notifier import DingTalkNotifier
from notifier.excel_exporter import export_to_excel
import baostock as bs
from strategy.kdj_strategy import KDJStrategy
from strategy.momentum_relay_strategy import MomentumRelayStrategy

# ==========================================
# 股票池
# ==========================================
def load_stock_pool():
    with open("stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)

# ==========================================
# 主函数
# ==========================================
def main():
    lg = bs.login()

    if lg.error_code != "0":
        return

    stock_pool = load_stock_pool()

    # strategy = KDJStrategy()
    strategy = MomentumRelayStrategy()

    result = strategy.select(
        stock_pool
    )
    strategy.onGotReslut(result)
    bs.logout()



if __name__ == "__main__":
    main()
