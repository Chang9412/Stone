from dataclasses import dataclass


@dataclass
class StrategyResult:
    golden_cross_list: list

    dead_cross_list: list

    watch_list: list

    focus_watch_list: list
