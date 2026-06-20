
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

    # ---- 动量策略扩展字段（向后兼容，默认 0）----
    score: float = 0.0             # 综合评分（满分 100）
    volume_ratio: float = 0.0      # 量比
    turnover_rate: float = 0.0     # 换手率（%）
    amplitude: float = 0.0         # 振幅（%）
    pct_change: float = 0.0        # 涨跌幅（%）
    ma20_slope: float = 0.0        # MA20 五日斜率（%）


