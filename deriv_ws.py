"""Récupération des bougies Deriv via WebSocket (multi-cluster, headers navigateur)."""
import asyncio, json
import websockets

APP_ID = 1089
CLUSTERS = [
    "wss://ws.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://red.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://green.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://blue.derivws.com/websockets/v3?app_id=%d" % APP_ID,
    "wss://ws.binaryws.com/websockets/v3?app_id=%d" % APP_ID,
]
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Origin": "https://app.deriv.com",
}


async def _try_connect(url):
    for kw in ({"additional_headers": HEADERS}, {"extra_headers": HEADERS}, {}):
        try:
            ws = await websockets.connect(url, open_timeout=15, close_timeout=5,
                                          max_size=None, **kw)
            await ws.send(json.dumps({"ping": 1}))
            await asyncio.wait_for(ws.recv(), timeout=10)
            return ws
        except TypeError:
            continue
        except Exception:
            return None
    return None


async def _connect():
    last = None
    for attempt in range(2):
        for url in CLUSTERS:
            ws = await _try_connect(url)
            if ws is not None:
                return ws
        await asyncio.sleep(1.0)
    raise ConnectionError("Aucun cluster Deriv joignable")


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
        raise RuntimeError(f"{symbol}: echec apres retries")
    finally:
        await ws.close()


def fetch_candles(symbol, granularity, count):
    return asyncio.run(_fetch(symbol, granularity, count))
