"""
Un passage du bot : pour chaque instrument x timeframe, récupère les bougies,
calcule les zones FEELS, détecte si le prix vient d'entrer dans une zone, et
envoie une notif ntfy. L'état (state.json) évite de ré-alerter tant que le prix
reste dans la même zone.

    python run_once.py                 # live (Deriv), envoie les notifs
    python run_once.py --test          # données CSV locales, n'envoie rien
    python run_once.py --test --send   # CSV locales + envoie (pour tester ntfy)
    python run_once.py --no-send       # live mais sans envoyer (dry-run)
"""
import os, sys, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
from feels import compute_live_zones, Params


def _load_state():
    try:
        with open(CFG.STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(s):
    with open(CFG.STATE_FILE, "w") as f:
        json.dump(s, f, indent=2)


def _arrays(candles):
    o = [float(x["open"]) for x in candles]
    h = [float(x["high"]) for x in candles]
    l = [float(x["low"]) for x in candles]
    c = [float(x["close"]) for x in candles]
    return o, h, l, c


def _candles_live(sym, gran):
    from deriv_ws import fetch_candles
    return fetch_candles(sym, gran, CFG.HISTORY_BARS)


def _candles_csv(sym, tfname):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", f"{sym}_{tfname}.csv")
    with open(path) as f:
        rows = list(csv.DictReader(f))
    return rows[-CFG.HISTORY_BARS:]


def run(test=False, send=True):
    state = _load_state()
    P = Params(CFG.PRESET)
    for name, sym in CFG.SYMBOLS.items():
        for tfname, gran in CFG.TIMEFRAMES.items():
            try:
                candles = _candles_csv(sym, tfname) if test else _candles_live(sym, gran)
            except Exception as e:
                print(f"[{name} {tfname}] fetch KO: {e!r}")
                continue
            if len(candles) < 200:
                print(f"[{name} {tfname}] pas assez de bougies ({len(candles)})")
                continue

            closed = candles[:-1]                       # on ignore la bougie en cours
            o, h, l, c = _arrays(closed)
            zones = compute_live_zones(o, h, l, c, P)
            forming = candles[-1]
            fh, fl, cur = float(forming["high"]), float(forming["low"]), float(forming["close"])

            key = f"{name}_{tfname}"
            prev_touched = set(state.get(key, {}).get("touched", []))

            current, newly = [], []
            for z in zones:
                if fh >= z.bot and fl <= z.top:         # la mèche touche la bande
                    zk = str(int(round(z.center)))
                    current.append(zk)
                    if zk not in prev_touched:
                        newly.append(z)

            for z in sorted(newly, key=lambda z: abs(z.center - cur)):
                role = "Résistance" if z.is_res else "Support"
                retest = z.pending
                title = f"{name} {tfname} - {'RETEST' if retest else 'Touche'} {'RES' if z.is_res else 'SUP'}"
                msg = (f"{name} {tfname} : le prix {cur:.1f} touche une zone {role} "
                       f"({z.touches} touches)"
                       f"{' — RETEST (zone cassee)' if retest else ''}.\n"
                       f"Zone {z.bot:.1f} - {z.top:.1f}")
                if send:
                    from notify import ntfy_send
                    ntfy_send(CFG.NTFY_SERVER, CFG.NTFY_TOPIC, title, msg,
                              priority="max", tags="rotating_light" if retest else "dart")
                print("ALERT:", title, "|", msg.replace("\n", " "))

            state[key] = {"touched": current}
            if not newly:
                print(f"ok {key}: prix={cur:.1f} | touche={current or 'aucune'}")
    _save_state(state)


if __name__ == "__main__":
    test = "--test" in sys.argv
    send = ("--send" in sys.argv) if test else ("--no-send" not in sys.argv)
    run(test=test, send=send)
