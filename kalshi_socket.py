import asyncio
import threading
import base64
import json
import time
import logging
import websockets
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from config import (MARKET_DATA, MARKETS)

WS_PROD_URL = "wss://external-api-ws.kalshi.com/trade-api/ws/v2"
WS_DEMO_URL = "wss://external-api-ws.demo.kalshi.co/trade-api/ws/v2"

def get_cf_index(ticker):
    if ticker not in MARKETS:
        raise Exception("Invalid market")

    data = MARKET_DATA.get(ticker, None)

    if data is None:
        raise Exception("Invalid market")

    return f"{data['cf_tag']}"

def sign_text(private_key, text: str) -> str:
    """Sign message with the key's algorithm: Ed25519, or RSA-PSS for RSA keys"""
    message = text.encode('utf-8')
    if isinstance(private_key, Ed25519PrivateKey):
        signature = private_key.sign(message)
    else:
        signature = private_key.sign(
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH
            ),
            hashes.SHA256()
        )
    return base64.b64encode(signature).decode('utf-8')

def create_headers(key_id, private_key, method: str, path: str) -> dict:
    """Create authentication headers"""
    timestamp = str(int(time.time() * 1000))
    msg_string = timestamp + method + path.split('?')[0]
    signature = sign_text(private_key, msg_string)

    return {
        "Content-Type": "application/json",
        "KALSHI-ACCESS-KEY": key_id,
        "KALSHI-ACCESS-SIGNATURE": signature,
        "KALSHI-ACCESS-TIMESTAMP": timestamp,
    }

class KalshiSocket:
    def __init__(self, series_ticker, login_details, current_market_ticker):
        self.key_id = login_details['api_key']
        self.private_key_path = login_details['private_path']
        self.ws_url = WS_PROD_URL if login_details['env'] == "Production" else WS_DEMO_URL
        self.crypto_benchmark = None
        self.market_ticker = None
        self.series_ticker = series_ticker
        self.private_key = None
        self.ws = None
        self.current_market_ticker = current_market_ticker

        stream = threading.Thread(target=self.stream_market, daemon=True)
        stream.start()

    def stream_market(self):
        try:
            asyncio.run(self.connect())
        except Exception as exc:
            logging.warning('%s metadata: %s', 'kalshi_socket.py', exc)

    def add_market(self, ticker):
        try:
            asyncio.run(self.add_market_subscription(self.ws,ticker))
        except Exception as exc:
            logging.warning('%s metadata: %s', 'kalshi_socket.py', exc)

    def delete_market(self, ticker):
        try:
            asyncio.run(self.delete_market_subscription(self.ws,ticker))
        except Exception as exc:
            logging.warning('%s metadata: %s', 'kalshi_socket.py', exc)
 
    async def subscribe_to_benchmarks(self, websocket, index_ids):
        subscription = {
            "id": 1,
            "cmd": "subscribe",
            "params": {
                "channels": ["cfbenchmarks_value"],
                "index_ids": index_ids
            }
        }
        await websocket.send(json.dumps(subscription))

    async def subscribe_to_tickers(self, websocket, market_ticker):
        subscription = {
            "id": 2,
            "cmd": "subscribe",
            "params": {
                "channels": ["ticker"],
                "market_tickers": [market_ticker]
            }
        }
        await websocket.send(json.dumps(subscription))

    async def add_market_subscription(self, websocket, market_ticker):
        if market_ticker == self.current_market_ticker:
            return
        self.current_market_ticker = market_ticker
        subscription = {
            "id": 3,
            "cmd": "update_subscription",
            "params": {
                "sid": 2,
                "action": "add_markets",
                "market_tickers": [market_ticker]
            }
        }
        await websocket.send(json.dumps(subscription))

    async def delete_market_subscription(self, websocket, market_ticker):
        subscription = {
            "id": 4,
            "cmd": "update_subscription",
            "params": {
                "sid": 2,
                "action": "delete_markets",
                "market_tickers": [market_ticker]
            }
        }
        await websocket.send(json.dumps(subscription))

    async def process_message(self, message):
        data = json.loads(message)
        msg_type = data.get("type")

        if msg_type == "ticker":
            market = data["msg"]["market_ticker"]
            series = market.split("-", 1)[0]
            if series == self.series_ticker:
                self.market_ticker = data["msg"]

        elif msg_type == "cfbenchmarks_value":
            self.crypto_benchmark = data['msg']

        elif msg_type == "error":
            error_code = data.get("msg", {}).get("code")
            error_msg = data.get("msg", {}).get("msg")
            print(f"Error {error_code}: {error_msg}")

    async def connect(self):
        backoff = 1  # Start with a 1-second delay
        max_backoff = 60

        while True:
            try:
                key_id = self.key_id
                private_key_path = self.private_key_path
                ws_url = self.ws_url

                if (self.private_key == None):
                    with open(private_key_path, 'rb') as f:
                        private_key = serialization.load_pem_private_key(
                            f.read(),
                            password=None
                        )
                    self.private_key = private_key

                private_key = self.private_key
                ws_headers = create_headers(key_id, private_key, "GET", "/trade-api/ws/v2")
                indices = [get_cf_index(self.series_ticker)]

                async with websockets.connect(
                    ws_url, 
                    additional_headers=ws_headers,
                    ping_interval=20,
                    ping_timeout=20
                ) as ws:
                    self.ws = ws
                    print("Connected to Kalshi WebSocket")
                    backoff = 1

                    await self.subscribe_to_benchmarks(ws, indices)
                    await self.subscribe_to_tickers(ws, self.current_market_ticker)

                    async for message in ws:
                        await self.process_message(message)

            except (websockets.ConnectionClosed, OSError, asyncio.TimeoutError) as e:
                logging.warning('%s metadata: %s', 'kalshi_socket.py', e)
                print(f"Connection dropped ({e}). Reconnecting in {backoff}s...")
            except Exception as e:
                logging.warning('%s metadata: %s', 'kalshi_socket.py', e)
                print(f"Unexpected error ({e}). Reconnecting in {backoff}s...")

            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, max_backoff)  

