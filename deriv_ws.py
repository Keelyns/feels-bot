"""Récupération des bougies Deriv via WebSocket (multi-cluster, avec retry).

Depuis GitHub Actions, le réseau atteint Deriv sans problème. Le code essaie
plusieurs clusters car leur disponibilité varie.
"""
import asyncio, json
import websockets

APP_ID = 1089
CLUSTERS = [
    "wss://ws.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://red.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://green.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://blue.derivws.com/websockets/v3?app_id=%d" % APP_ID,
]


async def _connect():
    last = None
    for url in CLUSTERS:
        try:
            ws = await websockets.connect(url, open_timeout=15, close_timeout=5, max_size=None)
            await ws.send(json.dumps({"ping": 1}))
            await asyncio.wait_for(ws.recv(), timeout=10)
            return ws
        except Exception as e:
            last = e
    raise ConnectionError(f"Aucun cluster Deriv joignable : {last!r}")


async def _fetch(symbol, granularity, count):
    ws = await _connect()
    try:
        for attempt in range(5):
            await ws.send(json.dumps({
                "ticks_history": symbol, "end": "latest", "count": count,
                "style": "candles", "granularity": granularity,
            }))
            resp = json.loads(await asyncio.wait_for(ws.recv(), timeout=40))
            if "error" in resp:
                await asyncio.sleep(1.5 * (attempt + 1))
                continue
            return resp.get("candles", [])
        raise RuntimeError(f"{symbol}: échec après retries")
    finally:
        await ws.close()


def fetch_candles(symbol, granularity, count):
    """Retourne une liste de bougies {epoch, open, high, low, close}."""
    return asyncio.run(_fetch(symbol, granularity, count))
