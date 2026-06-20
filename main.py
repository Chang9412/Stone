# -*- coding:utf-8 -*-

import json
from notifier.dingtalk_notifier import DingTalkNotifier
from notifier.excel_exporter import export_to_excel
import baostock as bs
from strategy.kdj_strategy import KDJStrategy
from ths_importer import THSImporter

# ==========================================
# 股票池
# ==========================================
def load_stock_pool():
    with open("stocks.json", "r", encoding="utf-8") as f:
        return json.load(f)


# ==========================================
# 输出
# ==========================================
def print_group(title, stocks):
    print()
    print("=" * 180)
    print(title)
    print("=" * 180)

    if not stocks:
        print("无")
        return

    for s in stocks:
        print(
            f"{s.name:<10}"
            f"{s.code:<10}"
            f"收盘价:{s.price:<8.2f}"
            # f"K:{s.k_value:<7.2f}"
            # f"D:{s.d_value:<7.2f}"
            f"J:{s.j_value:<7.2f}"
            # f"{s.kdj_status:<15}"
            f"最近交叉:{s.last_cross_date:<12}"
            f"距今:{s.days_after_cross:<3}天  "
            f"J连涨:{s.j_up_days}天"
        )


def build_markdown(
        golden_cross_list,
        dead_cross_list,
        watch_list,
        focus_watch_list
):
    lines = ["## 每日选股"]

    addNotifierText(lines, "🔥昨日金叉", golden_cross_list)

    addNotifierText(lines, "🔥昨日死叉", dead_cross_list)

    addNotifierText(lines, "⭐持续观察", watch_list)

    addNotifierText(lines, "⭐重点观察", focus_watch_list)

    return "\n".join(lines)


def addNotifierText(lines, gtitle, group):
    lines.append("")
    lines.append("### %s" % gtitle)

    for s in group:
        lines.append(
            f"- {s.name}({s.code}) "
            f"昨收:{s.price:<.2f}"
            f" J:{s.j_value:<.2f}"
            # f"最近交叉:{s.last_cross_date:<12}"
            # f"距今:{s.days_after_cross:<3}天  "
            # f"J连涨:{s.j_up_days}天"
        )


def onGotReslut(result):
    print_group(
        "昨日金叉",
        result.golden_cross_list
    )

    print_group(
        "昨日死叉",
        result.dead_cross_list
    )

    print_group(
        "观察池",
        result.watch_list
    )

    print_group(
        "重点观察池",
        result.focus_watch_list
    )

    export_to_excel(
        result.golden_cross_list,
        result.dead_cross_list,
        result.watch_list,
        result.focus_watch_list
    )

    markdown = build_markdown(
        result.golden_cross_list,
        result.dead_cross_list,
        result.watch_list,
        result.focus_watch_list
    )

    ths = THSImporter()
    ths.import_target_stocks(result.watch_list)

    notifier = DingTalkNotifier(
        # webhook= os.getenv("DINGTALK_WEBHOOK"),
        # secret=os.getenv("DINGTALK_SECRET")
        webhook="https://oapi.dingtalk.com/robot/send?access_token=ba1c85d37a13f13deb9e2651f423a68c4b28423dac41e9bc7a1e6648e2b47727",
        secret="SEC913d695b9d41ce8cb41ebbd0803f45097d1534a0d3ae22559b74e3b49c8bc4fb"
    )
    notifier.send_markdown(
        "每日选股",
        markdown
    )


# ==========================================
# 主函数
# ==========================================
def main():
    lg = bs.login()

    if lg.error_code != "0":
        return

    stock_pool = load_stock_pool()

    strategy = KDJStrategy()

    result = strategy.select(
        stock_pool
    )

    bs.logout()

    onGotReslut(result)


if __name__ == "__main__":
    main()
