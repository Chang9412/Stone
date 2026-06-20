# -*- coding:utf-8 -*-

"""
尾盘趋势接力策略 — 主入口
=========================
用法：
    source venv/bin/activate
    python main_momentum.py
"""

import json

import baostock as bs

from strategy.momentum_relay_strategy import MomentumRelayStrategy
from notifier.momentum_excel_exporter import export_momentum_to_excel
from notifier.dingtalk_notifier import DingTalkNotifier


def load_stock_pool():
    with open("stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)


def print_group(title, stocks):
    print()
    print("=" * 160)
    print(title)
    print("=" * 160)

    if not stocks:
        print("无")
        return

    for s in stocks:
        print(
            f"{s.name:<10}"
            f"{s.code:<10}"
            f"收盘:{s.price:<8.2f}"
            f"评分:{s.score:<6.1f}"
            f"量比:{s.volume_ratio:<5.1f}"
            f"换手:{s.turnover_rate:<5.1f}%"
            f"涨幅:{s.pct_change:<5.1f}%"
            f"振幅:{s.amplitude:<5.1f}%"
            f"MA20斜率:{s.ma20_slope:<5.1f}%"
        )


def build_markdown(buy_list, sell_list, watch_list, focus_list):
    lines = ["## 尾盘趋势接力选股"]

    def add_section(title, group):
        lines.append("")
        lines.append(f"### {title}")
        if not group:
            lines.append("- 无")
            return
        for s in group:
            lines.append(
                f"- {s.name}({s.code}) "
                f"评分:{s.score:.0f} "
                f"收盘:{s.price:.2f} "
                f"量比:{s.volume_ratio:.1f} "
                f"换手:{s.turnover_rate:.1f}% "
                f"涨幅:{s.pct_change:.1f}%"
            )

    add_section("买入候选", buy_list)
    add_section("卖出信号", sell_list)
    add_section("观察池", watch_list)
    add_section("重点观察", focus_list)

    return "\n".join(lines)


def main():
    lg = bs.login()
    if lg.error_code != "0":
        print("baostock 登录失败")
        return

    stock_pool = load_stock_pool()
    strategy = MomentumRelayStrategy()

    result = strategy.select(stock_pool)

    bs.logout()

    # 控制台输出
    print_group("买入候选", result.golden_cross_list)
    print_group("卖出信号", result.dead_cross_list)
    print_group("观察池", result.watch_list)
    print_group("重点观察", result.focus_watch_list)

    # Excel 导出
    file_path = export_momentum_to_excel(
        result.golden_cross_list,
        result.dead_cross_list,
        result.watch_list,
        result.focus_watch_list,
    )
    print(f"\nExcel 已导出: {file_path}")

    # 钉钉推送
    markdown = build_markdown(
        result.golden_cross_list,
        result.dead_cross_list,
        result.watch_list,
        result.focus_watch_list,
    )

    notifier = DingTalkNotifier(
        webhook="https://oapi.dingtalk.com/robot/send?access_token=ba1c85d37a13f13deb9e2651f423a68c4b28423dac41e9bc7a1e6648e2b47727",
        secret="SEC913d695b9d41ce8cb41ebbd0803f45097d1534a0d3ae22559b74e3b49c8bc4fb",
    )
    notifier.send_markdown("尾盘趋势接力选股", markdown)


if __name__ == "__main__":
    main()
