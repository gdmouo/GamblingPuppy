from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import base64
import requests
from uuid import uuid4
from urllib.parse import urlparse, urlencode
from decimal import Decimal, ROUND_UP
import datetime as dt
from statistics import mean

DEMO_URL = 'https://external-api.demo.kalshi.co/trade-api/v2'
PRODUCTION_URL = 'https://external-api.kalshi.com/trade-api/v2'

class KalshiAPI:
    def __init__(self, key_id, private_key_path, environment):
        if not key_id or not private_key_path:
            raise ValueError('Enter your Kalshi API Key ID and PEM path.')
        self.key_id = key_id
        with open(private_key_path, 'rb') as file:
            self.private_key = serialization.load_pem_private_key(file.read(), password=None)
        self.base_url = DEMO_URL if environment == 'Demo' else PRODUCTION_URL
        self.session = requests.Session()

    def create_signature(self, timestamp, method, path):
        message = f"{timestamp}{method}{path.split('?')[0]}".encode()
        if isinstance(self.private_key, Ed25519PrivateKey):
            signature = self.private_key.sign(message)
        else:
            signature = self.private_key.sign(message, padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH), hashes.SHA256())
        return base64.b64encode(signature).decode()

    def get(self, path):
        return self.request("GET", path)

    def request(self, method, path, data=None):
        timestamp = str(int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000))
        sign_path = urlparse(self.base_url + path).path
        headers = {
            'KALSHI-ACCESS-KEY': self.key_id,
            'KALSHI-ACCESS-SIGNATURE': self.create_signature(timestamp, method, sign_path),
            'KALSHI-ACCESS-TIMESTAMP': timestamp
        }
        response = self.session.request(
            method, self.base_url + path, headers=headers, json=data, timeout=15
        )
        if not response.ok:
            raise ValueError(f"Kalshi returned HTTP {response.status_code}: {response.text}")
        return response.json()

    def make_order(self, ticker, side, count, price, order_id, time_in_force, reduce_op):
        up_price = price if side == "yes" else Decimal("1") - price

        return self.request("POST", "/portfolio/events/orders", {
            "ticker": ticker,
            "side": "bid" if side == "yes" else "ask",
            "count": f"{count:.2f}",
            "price": f"{up_price:.4f}",
            "time_in_force": time_in_force,
            "reduce_only": reduce_op,
            "self_trade_prevention_type": "taker_at_cross",
            "client_order_id": order_id,
        })

    def transfer_between_indexes(self, source, destination, dollars, transfer_id):
        return self.request("POST", "/portfolio/intra_exchange_instance_transfer", {
            "amount": int(dollars * 10000),
            "source": "event_contract",
            "destination": "event_contract",
            "source_exchange_shard": source,
            "destination_exchange_shard": destination,
            "source_subaccount": 0,
            "destination_subaccount": 0,
            "client_transfer_id": transfer_id,
        })

    def markets(self, ticker):
        markets = []
        cursor = None
        for _ in range(10):
            params = {'series_ticker': ticker.upper(), 'status': 'open', 'limit': 200}
            if cursor:
                params['cursor'] = cursor
            response = self.session.get(self.base_url + '/markets', params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            markets.extend(data.get('markets', []))
            cursor = data.get('cursor')
            if not cursor:
                break
        return {'markets': markets}

    def market(self, ticker):
        response = self.session.get(self.base_url + '/markets/' + ticker, timeout=15)
        response.raise_for_status()
        return response.json()['market']

    def get_pages(self, path, collection, params=None):
        params = dict(params or {})
        result = []
        cursor = None
        for _ in range(100):
            query = dict(params)
            query['limit'] = 200
            if cursor:
                query['cursor'] = cursor
            data = self.get(path + '?' + urlencode(query))
            result.extend(data.get(collection, []))
            cursor = data.get('cursor')
            if not cursor:
                return result
        raise RuntimeError('Pagination limit exceeded; cannot safely verify exchange history.')

    def executable_bid(self, ticker, side):
        data = self.get('/markets/' + ticker + '/orderbook')
        book = data.get('orderbook_fp', {})
        rows = book.get('yes_dollars' if side == "yes" else 'no_dollars', [])
        if not rows:
            return None, Decimal('0')
        price = max(Decimal(str(row[0])) for row in rows)
        qty = sum((Decimal(str(row[1])) for row in rows if Decimal(str(row[0])) == price), Decimal('0'))
        return price, qty

    def verify_index_balance(self, market_ticker, estimated_total, portfolio):
        index = self.market(market_ticker)["exchange_index"] 
        balances_by_exchange = {
            entry["exchange_index"]: Decimal(entry["balance"])
            for entry in portfolio.get("balance_breakdown", [])
        }
        index_balance = balances_by_exchange.get(index)
        required = estimated_total
        shortfall = (Decimal(float(required) - float(index_balance))).quantize(Decimal("0.0001"), rounding=ROUND_UP)
        candidates = [(amount, source) for source, amount in balances_by_exchange.items() if source != index and amount >= shortfall]
        _, source = max(candidates)

        transfer_id = str(uuid4())

        if index_balance < estimated_total:
            self.transfer_between_indexes(source, index, shortfall, transfer_id)
        return