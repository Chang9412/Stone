
from dataclasses import dataclass



# ==========================================
# 信号对象
# ==========================================

@dataclass
class StockSignal:
    code: str
    name: str

    # 上个交易日收盘价
    price: float

    # 当前KDJ
    k_value: float
    d_value: float
    j_value: float

    # GoldenCross / DeadCross
    kdj_status: str

    # 最近交叉日期
    last_cross_date: str = ""

    # 距离最近交叉多少天
    days_after_cross: int = 0

    # J连续上涨天数
    j_up_days: int = 0


