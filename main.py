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
    

def momentum_relay_strategy(pool):
    strategy = MomentumRelayStrategy()
    result = strategy.select(
        pool
    )
    strategy.onGotReslut(result)
    

def kdj_strategy(pool):
    strategy = KDJStrategy()
    result = strategy.select(
        pool
    )
    strategy.onGotReslut(result)

# ==========================================
# 主函数
# ==========================================
def main():
    lg = bs.login()

    if lg.error_code != "0":
        return

    stock_pool = load_stock_pool()

    kdj_strategy(stock_pool)
    
    # momentum_relay_strategy(stock_pool)
    
    
    bs.logout()



if __name__ == "__main__":
    main()
