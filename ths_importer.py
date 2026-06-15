# ths_importer.py
import requests

class THSImporter:
    version: int = 121

    def __init__(self, cookie: str):
        """
        cookie: 同花顺登录抓包获取的完整 Cookie 字符串
        """
        self.cookie = cookie
        self.url = "https://ugc.10jqka.com.cn/optdata/selfgroup/open/api/content/v1/add"

    def add_stocks(self, stocks, group_id="0_39", add_mode="prepend"):
        """
        stocks: list of tuples [(code, market_type), ...]
                market_type: 33 普通A股, 17 创业板/科创板
        group_id: 自选股分组 id，抓包获取
        add_mode: prepend/append
        """
        if not stocks:
            return {"error": "No stocks to add"}

        codes = [s[0] for s in stocks]
        # types = [str(s[1]) for s in stocks]
        types = []
        for cc in codes:
            # 判断市场代码
            if cc.startswith('6') or cc.startswith('688'):
                types.append(17)  # 沪市
            elif cc.startswith('0') or cc.startswith('3'):
                types.append(33)  # 深市
            elif cc.startswith('8') or cc.startswith('4'):
                types.append(15)  # 北交所 (假设接口支持)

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

        headers = {
            "cookie": self.cookie,
            "content-type": "application/x-www-form-urlencoded",
            "user-agent": "%E5%90%8C%E8%8A%B1%E9%A1%BA/12.02.01 CFNetwork/3860.600.12 Darwin/25.5.0",
            "accept": "*/*",
            "accept-encoding": "gzip, deflate, br",
            "accept-language": "zh-CN,zh-Hans;q=0.9",
            "priority": "u=3, i"
        }

        resp = requests.post(self.url, headers=headers, data=data)
        try:
            result = resp.json()
            self.version = result["data"]["version"]
            return result
        except Exception:
            return {"status_code": resp.status_code, "text": resp.text}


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

    # 示例股票列表 (股票代码, 市场类型)

    stocks = [
        "600563", "688800", "002885", "601619"
    ]



    result = ths.add_stocks(stocks)
    print(result)