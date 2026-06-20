# ths_importer.py
import requests
import json


class THSImporter:
    version: int = 178

    def __init__(self):
        """
        cookie: 同花顺登录抓包获取的完整 Cookie 字符串
        """
        self.url = "https://ugc.10jqka.com.cn/optdata/selfgroup/open/api/content/v1/add"

    def clear_group(self, group_id = "0_37", market_type: int = 0):

        data = {
            "from": "sjcg_ios",
            "id": group_id,
            "content": "",  # 🔥 清空关键
            "num": "0",
            "version": self.version
        }

        cookies1 = {
            "v": "A6IxHGgLPM_LbSATWHeeGnFV9yIB86YNWPeaMew7zpXAv02d1IP2HSiH6ke_",
            "hxmPid": "hqMarketPkgVersionControl",
            "_clsk": "wdov461bfad5%7C1781670282982%7C1%7C1%7C",
            "_clck": "bwdi9z%7C2%7Cg6z%7C0%7C0",
            "cuc": "2fad7caf6b1f4a89a22ee3f514c804dc",
            "escapename": "mo_553056655",
            "sess_tk": "eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiIsImtpZCI6InNlc3NfdGtfMSIsImJ0eSI6InNlc3NfdGsifQ.eyJqdGkiOiJlYmYwMDAyOTVjYWFlNDFmODMwMzYwNjBhMjA5YWU3ZTEiLCJpYXQiOjE3Nzk2Mzc0MTksImV4cCI6MTc4MjMxNTgxOSwic3ViIjoiNTUzMDU2NjU1IiwiaXNzIjoidXBhc3MuMTBqcWthLmNvbS5jbiIsImF1ZCI6IjIwMjMwODA0OTA3NTEyOTIiLCJhY3QiOiJvZmMiLCJjdWhzIjoiNzZmOTc3NjdiZmZjM2M5OWIzNWM2ZGEyNjZkNGMxZDFiMjgxNjk0ZTg5NDI3OTRlMTYyMGMwZTNjMDE0NjlhYiJ9.RWHYwE0gBHtUfO95J1ID8ggvaRcqIoR1Fsosvtoq9Bx9Vju1fFgDku9Xg9d3cSkt0xETPNoH3nmrHrfkisiHbQ",
            "ticket": "39e0ba026f56304b2eb67d9c4cdbca56",
            "u_name": "mo_553056655",
            "user": "MDptb181NTMwNTY2NTU6Ok5vbmU6NTAwOjU2MzA1NjY1NTo3LDExMTExMTExMTExLDQwOzQ0LDExLDQwOzYsMSw0MDs1LDEsNDA7MSwxMDEsNDA7MiwxLDQwOzMsMSw0MDs1LDEsNDA7OCwwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMSw0MDsxMDIsMSw0MDoxNjo6OjU1MzA1NjY1NToxNzc5NjM3NDE5Ojo6MTYwNTYxMDkyMDoyNjc4NDAwOjA6MTdlYWUwOWEyNjA2MDAzODMxZmU0YWE1YzI5MDBmMGViOjox",
            "user_status": "0",
            "userid": "553056655"
        }

        headers = {
            # "cookie": cookies1,
            "content-type": "application/x-www-form-urlencoded",
            "user-agent": "%E5%90%8C%E8%8A%B1%E9%A1%BA/12.02.01 CFNetwork/3860.600.12 Darwin/25.5.0",
            "accept": "*/*",
            "accept-encoding": "gzip, deflate, br",
            "accept-language": "zh-CN,zh-Hans;q=0.9",
            "priority": "u=3, i"
        }

        response = requests.post(
            "https://ugc.10jqka.com.cn/optdata/selfgroup/open/api/content/v1/modify",
            headers=headers,
            cookies=cookies1,
            data=data,
            timeout=10
        )

        try:
            result = response.json()
            self.version = result["data"]["version"]
            print("自选列表已清空")
            return result
        except:
            return {"status_code": response.status_code, "text": response.text}

    # group_id 自选列表id
    def add_stocks(self, stocks, group_id="0_37", add_mode="prepend"):
        """
        stocks: list of tuples [(code, market_type), ...]
                market_type: 33 普通A股, 17 创业板/科创板
        group_id: 自选股分组 id，抓包获取
        add_mode: prepend/append
        """

        if not stocks:
            return {"error": "No stocks to add"}

        # codes = [s[0] for s in stocks]
        codes = stocks
        # types = [str(s[1]) for s in stocks]
        types = []
        for cc in codes:
            # 判断市场代码
            if cc.startswith('6') or cc.startswith('688'):
                types.append('17')  # 沪市
            elif cc.startswith('0') or cc.startswith('3'):
                types.append("33")  # 深市
            elif cc.startswith('8') or cc.startswith('4'):
                types.append("15")  # 北交所 (假设接口支持)

        content = ",".join([
            "|".join(codes),
            "|".join(types)
        ])

        data = {
            "from": "sjcg_ios",
            "id": group_id,
            "content": content,
            "num": str(len(codes)),
            "add_mode": add_mode,
            "version": self.version
        }

        cookie = (
            "v=BLUHlMVqXmnJarx9fuBXgd0FgQVhAF4A6gC-AMUAaQKhD5YAafy8A8wA8gPi; "
            "hxmPid=sns_image_0.enter; "
            "cuc=2fad7caf6b1f4a89a22ee3f514c804dc; "
            "escapename=mo_553056655; "
            "sess_tk=eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiIsImtpZCI6InNlc3NfdGtfMSIsImJ0eSI6InNlc3NfdGsifQ.eyJqdGkiOiJlYmYwMDAyOTVjYWFlNDFmODMwMzYwNjBhMjA5YWU3ZTEiLCJpYXQiOjE3Nzk2Mzc0MTksImV4cCI6MTc4MjMxNTgxOSwic3ViIjoiNTUzMDU2NjU1IiwiaXNzIjoidXBhc3MuMTBqcWthLmNvbS5jbiIsImF1ZCI6IjIwMjMwODA0OTA3NTEyOTIiLCJhY3QiOiJvZmMiLCJjdWhzIjoiNzZmOTc3NjdiZmZjM2M5OWIzNWM2ZGEyNjZkNGMxZDFiMjgxNjk0ZTg5NDI3OTRlMTYyMGMwZTNjMDE0NjlhYiJ9.RWHYwE0gBHtUfO95J1ID8ggvaRcqIoR1Fsosvtoq9Bx9Vju1fFgDku9Xg9d3cSkt0xETPNoH3nmrHrfkisiHbQ; "
            "ticket=39e0ba026f56304b2eb67d9c4cdbca56; "
            "u_name=mo_553056655; "
            "user=MDptb181NTMwNTY2NTU6Ok5vbmU6NTAwOjU2MzA1NjY1NTo3LDExMTExMTExMTExLDQwOzQ0LDExLDQwOzYsMSw0MDs1LDEsNDA7MSwxMDEsNDA7MiwxLDQwOzMsMSw0MDs1LDEsNDA7OCwwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMSw0MDsxMDIsMSw0MDoxNjo6OjU1MzA1NjY1NToxNzc5NjM3NDE5Ojo6MTYwNTYxMDkyMDoyNjc4NDAwOjA6MTdlYWUwOWEyNjA2MDAzODMxZmU0YWE1YzI5MDBmMGViOjox; "
            "user_status=0; "
            "userid=553056655; "
            "_clck=bwdi9z%7C2%7Cg69%7C0%7C0; "
            "IFUserCookieKey={\"userid\":\"553056655\",\"escapename\":\"mo_553056655\",\"custid\":\"100107573670\"}"
        )
        headers = {
            "cookie": cookie,
            "content-type": "application/x-www-form-urlencoded",
            "user-agent": "%E5%90%8C%E8%8A%B1%E9%A1%BA/12.02.01 CFNetwork/3860.600.12 Darwin/25.5.0",
            "accept": "*/*",
            "accept-encoding": "gzip, deflate, br",
            "accept-language": "zh-CN,zh-Hans;q=0.9",
            "priority": "u=3, i"
        }

        resp = requests.post("https://ugc.10jqka.com.cn/optdata/selfgroup/open/api/content/v1/add", headers=headers, data=data)
        try:
            result = resp.json()
            self.version = result["data"]["version"]
            print("已添加到每日观察")
            return result
        except Exception:
            return {"status_code": resp.status_code, "text": resp.text}

    def import_target_stocks(self, stocks):
        codes = []
        for s in stocks:
            codes.append(s.code)
        try:
            self.clear_group()
        except:
            self.clear_group()

        self.add_stocks(codes)


def customStocks():
    with open("stocks.json", "r", encoding="utf-8") as f:
        stocks = json.load(f)
        codes = []
        for s in stocks:
            code = s["code"]
            if len(code) < 6:
                continue
            codes.append(code)
        return codes




if __name__ == "__main__":
    cookie = (
        "v=BLUHlMVqXmnJarx9fuBXgd0FgQVhAF4A6gC-AMUAaQKhD5YAafy8A8wA8gPi; "
        "hxmPid=sns_image_0.enter; "
        "cuc=2fad7caf6b1f4a89a22ee3f514c804dc; "
        "escapename=mo_553056655; "
        "sess_tk=eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiIsImtpZCI6InNlc3NfdGtfMSIsImJ0eSI6InNlc3NfdGsifQ.eyJqdGkiOiJlYmYwMDAyOTVjYWFlNDFmODMwMzYwNjBhMjA5YWU3ZTEiLCJpYXQiOjE3Nzk2Mzc0MTksImV4cCI6MTc4MjMxNTgxOSwic3ViIjoiNTUzMDU2NjU1IiwiaXNzIjoidXBhc3MuMTBqcWthLmNvbS5jbiIsImF1ZCI6IjIwMjMwODA0OTA3NTEyOTIiLCJhY3QiOiJvZmMiLCJjdWhzIjoiNzZmOTc3NjdiZmZjM2M5OWIzNWM2ZGEyNjZkNGMxZDFiMjgxNjk0ZTg5NDI3OTRlMTYyMGMwZTNjMDE0NjlhYiJ9.RWHYwE0gBHtUfO95J1ID8ggvaRcqIoR1Fsosvtoq9Bx9Vju1fFgDku9Xg9d3cSkt0xETPNoH3nmrHrfkisiHbQ; "
        "ticket=39e0ba026f56304b2eb67d9c4cdbca56; "
        "u_name=mo_553056655; "
        "user=MDptb181NTMwNTY2NTU6Ok5vbmU6NTAwOjU2MzA1NjY1NTo3LDExMTExMTExMTExLDQwOzQ0LDExLDQwOzYsMSw0MDs1LDEsNDA7MSwxMDEsNDA7MiwxLDQwOzMsMSw0MDs1LDEsNDA7OCwwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMSw0MDsxMDIsMSw0MDoxNjo6OjU1MzA1NjY1NToxNzc5NjM3NDE5Ojo6MTYwNTYxMDkyMDoyNjc4NDAwOjA6MTdlYWUwOWEyNjA2MDAzODMxZmU0YWE1YzI5MDBmMGViOjox; "
        "user_status=0; "
        "userid=553056655; "
        "_clck=bwdi9z%7C2%7Cg69%7C0%7C0; "
        "IFUserCookieKey={\"userid\":\"553056655\",\"escapename\":\"mo_553056655\",\"custid\":\"100107573670\"}"
    )
    ths = THSImporter(cookie)
    re = ths.clear_group()
    # 示例股票列表 (股票代码, 市场类型)

    stocks = [
        "600563", "688800", "002885", "601619"
    ]
    # stocks = customStocks()

    result = ths.add_stocks(stocks)
    print(result)
