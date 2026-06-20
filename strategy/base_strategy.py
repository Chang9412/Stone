from abc import ABC, abstractmethod
import pandas as pd


class BaseStrategy(ABC):

    @abstractmethod
    def select(self, stock_pool):
        pass

    @abstractmethod
    def is_buy_point(self, df: pd.DataFrame, date: str) -> bool:
        pass

    @abstractmethod
    def is_sell_point(self, df: pd.DataFrame, date: str) -> bool:
        pass
