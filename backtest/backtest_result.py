from dataclasses import dataclass


@dataclass
class BacktestResult:

    total_trade_count: int

    win_count: int

    lose_count: int

    win_rate: float

    total_profit: float

    total_profit_pct: float

    final_assets: float