from dataclasses import dataclass


@dataclass
class Trade:

    buy_date: str
    buy_price: float

    sell_date: str = ""
    sell_price: float = 0

    amount: float = 10000

    shares: int = 0

    profit: float = 0
    profit_pct: float = 0