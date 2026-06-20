

from strategy.base_strategy import BaseStrategy
from strategy.kdj_strategy import KDJStrategy
from strategy.momentum_relay_strategy import MomentumRelayStrategy
from notifier.dingtalk_notifier import DingTalkNotifier

class NotifierHelper:
    pass

    def notifiersOfStrategy(strategy: BaseStrategy):
        if isinstance(strategy, KDJStrategy):
            notifier = DingTalkNotifier(        
            webhook="https://oapi.dingtalk.com/robot/send?access_token=ba1c85d37a13f13deb9e2651f423a68c4b28423dac41e9bc7a1e6648e2b47727",
            secret="SEC913d695b9d41ce8cb41ebbd0803f45097d1534a0d3ae22559b74e3b49c8bc4fb"
        )
            notifier.send_markdown
            return
            
        if isinstance(strategy, KDJStrategy):
            notifier = DingTalkNotifier(        
            webhook="https://oapi.dingtalk.com/robot/send?access_token=ba1c85d37a13f13deb9e2651f423a68c4b28423dac41e9bc7a1e6648e2b47727",
            secret="SEC913d695b9d41ce8cb41ebbd0803f45097d1534a0d3ae22559b74e3b49c8bc4fb"
        )
            notifier.send_markdown
            return
    