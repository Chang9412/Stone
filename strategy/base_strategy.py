from abc import ABC, abstractmethod


class BaseStrategy(ABC):

    @abstractmethod
    def select(self, stock_pool):
        pass
