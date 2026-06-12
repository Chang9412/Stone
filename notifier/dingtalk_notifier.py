# -*- coding:utf-8 -*-

import time
import hmac
import hashlib
import base64
import urllib.parse

import requests


class DingTalkNotifier:

    def __init__(
            self,
            webhook: str,
            secret: str
    ):
        self.webhook = webhook
        self.secret = secret

    def send_markdown(
            self,
            title: str,
            text: str
    ):

        timestamp = str(round(time.time() * 1000))

        string_to_sign = (
            f"{timestamp}\n{self.secret}"
        )

        hmac_code = hmac.new(
            self.secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()

        sign = urllib.parse.quote_plus(
            base64.b64encode(hmac_code)
        )

        url = (
            f"{self.webhook}"
            f"&timestamp={timestamp}"
            f"&sign={sign}"
        )

        body = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": text
            }
        }

        r = requests.post(
            url,
            json=body,
            timeout=10
        )

        r.raise_for_status()

        result = r.json()

        if result["errcode"] != 0:
            raise Exception(result)

        print("钉钉消息发送成功")