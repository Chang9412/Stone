# KDJSelector 项目长期记忆

## 项目定位
A股 KDJ 指标选股 + 回测系统。每日运行，自动筛选信号，推送钉钉并同步同花顺自选股。

## 技术栈
- Python 3 + baostock（行情数据源，180天日线）
- pandas / numpy 计算 KDJ、RSI、MA
- openpyxl / xlsxwriter（Excel 导出）
- requests（钉钉 webhook、同花顺 API）
- mplfinance + matplotlib（回测图表，Agg 后端，中文字体 STHeiti Medium）

## 项目结构
```
main.py              主入口
stocks.json          股票池（~170支，科技/有色/新能源为主）
run.sh               定时运行脚本
akshare.py           早期版本，akshare 数据源，已废弃
strategy/
  base_strategy.py   抽象基类（select / is_buy_point / is_sell_point）
  kdj_strategy.py    KDJStrategy 实现（3买点 + 5卖点，含 RSI/MA 过滤）
  strategy_helper.py baostock 数据获取 + 代码格式转换
model/
  stock_signal.py    StockSignal dataclass（K/D/J/交叉信息）
  strategy_result.py StrategyResult dataclass（四类列表）
notifier/
  dingtalk_notifier.py HMAC-SHA256 签名推送 Markdown
  excel_exporter.py  导出到 output/YYYY-MM-DD.xlsx
ths_importer.py      同花顺自选股 API 同步（Cookie 鉴权，需定期更新）
backtest/
  backtest_engine.py 逐日模拟买卖（单仓位，10000元/笔）
  backtest_main.py   批量回测 + 控制台报告
  plot_backtest.py   K线+KDJ+资金曲线图（mplfinance）
  backtest_result.py BacktestResult dataclass
  trade.py           Trade dataclass
output/              每日选股 Excel 结果
```

## KDJ 策略核心逻辑
**买点（3个信号，满足其一）：**
1. 中期趋势向上（close>MA20, MA10>MA20） + RSI<25 反弹 + J<12 反弹
2. 均线多头（MA5>MA10>MA20） + KDJ金叉 + RSI>40 + J上升
3. RSI<20 极度超卖 + J<3 极低反转 + close>MA5

**卖点（5个信号，满足其一）：**
1. RSI>72 回落 + J>50 回落
2. KDJ死叉 + RSI<50 + J下降
3. 跌破MA20 + J下降
4. RSI>78 极端超买 + J下降（止盈）
5. J<-5 继续下行（止损）

**选股分类：**
- golden_cross_list：触发买点信号
- dead_cross_list：触发卖点信号
- watch_list：最近一次死叉 + 当前J<10
- focus_watch_list：watch_list 中 J连涨≥1天 且 |K-D|<8

## 注意事项
- 同花顺 Cookie 有时效（约1个月），过期需抓包更新 ths_importer.py
- 钉钉 Webhook/Secret 明文写在 main.py（需保密）
- akshare.py 是早期探索文件，已不在主流程中使用
- 回测使用 1200 天数据，选股只用 180 天
- KDJ 计算方式：递推法（k_prev=d_prev=50 初始），非 ewm，与通达信一致
