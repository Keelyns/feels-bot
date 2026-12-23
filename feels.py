"""
FEELS S/R zones — faithful Python port of the TradingView "Support and
Resistance Zones [FEELS] v2" engine, used to drive alerts.

Only the zone logic is ported (no drawing). Given OHLC candles it returns the
CURRENT live zones (top/bot/center/role/pending/touches), then we check whether
price has just entered one.

Deriv synthetic candles carry no volume, so the volume term is neutral (=1),
exactly like the indicator behaves on these instruments: zones are driven by
rejection wick + recency.
"""
from dataclasses import dataclass, field


# ----- presets (match the TradingView indicator) -----
PRESETS = {
    "Scalp": dict(piv_left=4,  piv_right=2,  cluster_tol=0.4, min_spacing=4),
    "Local": dict(piv_left=6,  piv_right=4,  cluster_tol=0.5, min_spacing=8),
    "Swing": dict(piv_left=15, piv_right=8,  cluster_tol=0.9, min_spacing=20),
    "Major": dict(piv_left=35, piv_right=15, cluster_tol=1.4, min_spacing=50),
}


@dataclass
class Params:
    preset: str = "Swing"
    atr_period: int = 50
    mem: int = 80            # pivots kept per type
    zone_count: int = 6      # active zones per side
    min_touches: int = 2
    max_cross: int = 4
    # resolved from preset in __post_init__
    piv_left: int = 15
    piv_right: int = 8
    cluster_tol: float = 0.9
    min_spacing: int = 20

    def __post_init__(self):
        p = PRESETS.get(self.preset, PRESETS["Swing"])
        self.piv_left, self.piv_right = p["piv_left"], p["piv_right"]
        self.cluster_tol, self.min_spacing = p["cluster_tol"], p["min_spacing"]


@dataclass
class Pivot:
    price: float
    bar: int
    wick: float
    is_high: bool
    seq: int


@dataclass
class Zone:
    mem: list = field(default_factory=list)
    top: float = 0.0
    bot: float = 0.0
    center: float = 0.0
    strength: float = 0.0
    touches: int = 0
    first_bar: int = 0
    last_touch: int = 0
    n_cross: int = 0
    is_res: bool = False
    pending: bool = False
    mixed: bool = False


# ----------------------------- indicators -----------------------------
def _rma(values, n):
    out = [None] * len(values)
    if len(values) < n:
        return out
    s = sum(values[:n]) / n
    out[n - 1] = s
    for i in range(n, len(values)):
        s = (s * (n - 1) + values[i]) / n
        out[i] = s
    return out


def _atr(h, l, c, n):
    tr = [0.0] * len(c)
    for i in range(len(c)):
        if i == 0:
            tr[i] = h[i] - l[i]
        else:
            tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return _rma(tr, n)


def _pivots(h, l, left, right):
    n = len(h)
    is_ph = [False] * n
    is_pl = [False] * n
    for j in range(left, n - right):
        hv = h[j]
        if all(hv > h[k] for k in range(j - left, j)) and all(hv > h[k] for k in range(j + 1, j + right + 1)):
            is_ph[j] = True
        lv = l[j]
        if all(lv < l[k] for k in range(j - left, j)) and all(lv < l[k] for k in range(j + 1, j + right + 1)):
            is_pl[j] = True
    return is_ph, is_pl


# ----------------------------- zone helpers -----------------------------
def _weight(p: Pivot, atr, t):
    age = max(1, t - p.bar)
    decay = 1.0 / (1.0 + age / 200.0)
    wick_norm = (p.wick / atr) if atr > 0 else 0.0
    return (1.0 + 0.5 + 0.5 * wick_norm) * decay   # volume term neutral (=1 -> 0.5)


def _refresh(z: Zone, atr, t):
    n = len(z.mem)
    if n == 0:
        return
    psum = wsum = 0.0
    earliest = z.mem[0].bar
    has_high = has_low = False
    for m in z.mem:
        w = _weight(m, atr, t)
        psum += m.price * w
        wsum += w
        earliest = min(earliest, m.bar)
        if m.is_high:
            has_high = True
        else:
            has_low = True
    if wsum > 0:
        pad = atr * 0.25
        z.center = psum / wsum
        z.top = z.center + pad
        z.bot = z.center - pad
        z.strength = wsum
        z.touches = n
        z.first_bar = earliest
        z.mixed = has_high and has_low


def _restrengthen(z: Zone, atr, t):
    z.strength = sum(_weight(m, atr, t) for m in z.mem)


def _spacing_ok(mem, p, min_spacing):
    if min_spacing <= 0:
        return True
    return all(abs(p.bar - m.bar) >= min_spacing for m in mem)


def _find_zone(zones, p, tol):
    best, best_d = -1, None
    for i, z in enumerate(zones):
        d = abs(p.price - z.center)
        if d <= tol and (best_d is None or d < best_d):
            best, best_d = i, d
    return best


def _on_pivot(zones, pool, graveyard, p, atr, t, close, P: Params):
    tol = atr * P.cluster_tol
    idx = _find_zone(zones, p, tol)
    if idx >= 0:
        z = zones[idx]
        if _spacing_ok(z.mem, p, P.min_spacing):
            z.mem.append(p)
            _refresh(z, atr, t)
            z.last_touch = max(z.last_touch, p.bar)
            natural = (z.is_res and p.is_high) or ((not z.is_res) and (not p.is_high))
            if natural:
                z.pending = False
                z.n_cross = 0
    else:
        members = [p]
        used = []
        for j, q in enumerate(pool):
            if abs(q.price - p.price) <= tol and _spacing_ok(members, q, P.min_spacing):
                members.append(q)
                used.append(j)
        if len(members) >= P.min_touches:
            for j in sorted(used, reverse=True):
                pool.pop(j)
            z = Zone(mem=members, last_touch=p.bar)
            _refresh(z, atr, t)
            if close > z.top:
                z.is_res = False
            elif close < z.bot:
                z.is_res = True
            else:
                z.is_res = p.is_high
            z.pending = not ((z.is_res and p.is_high) or ((not z.is_res) and (not p.is_high)))
            zones.append(z)
        else:
            pool.append(p)
            if len(pool) > P.mem * 2:
                pool.pop(0)


def _prune(zones, pool, graveyard, min_seq, atr, t, P: Params):
    pool[:] = [q for q in pool if q.seq >= min_seq]
    for i in range(len(zones) - 1, -1, -1):
        z = zones[i]
        before = len(z.mem)
        z.mem = [m for m in z.mem if m.seq >= min_seq]
        if len(z.mem) != before:
            if len(z.mem) < P.min_touches:
                graveyard.append(z)
                zones.pop(i)
            else:
                _refresh(z, atr, t)


def _trim(zones, graveyard, is_res, t, P: Params):
    while sum(1 for z in zones if z.is_res == is_res) > P.zone_count:
        worst, worst_s = -1, None
        for i, z in enumerate(zones):
            if z.is_res == is_res and (worst_s is None or z.strength < worst_s):
                worst, worst_s = i, z.strength
        if worst < 0:
            break
        graveyard.append(zones[worst])
        zones.pop(worst)


# ----------------------------- main entry -----------------------------
def compute_live_zones(o, h, l, c, P: Params = None):
    """Return the list of live Zone objects at the last bar."""
    P = P or Params()
    n = len(c)
    atr = _atr(h, l, c, P.atr_period)
    is_ph, is_pl = _pivots(h, l, P.piv_left, P.piv_right)

    zones, pool, graveyard = [], [], []
    seq = 0
    r = P.piv_right

    for t in range(n):
        a = atr[t]
        if a is None or a <= 0:
            continue
        # 1) crossings
        for i in range(len(zones) - 1, -1, -1):
            z = zones[i]
            crossed = (z.is_res and c[t] > z.top) or ((not z.is_res) and c[t] < z.bot)
            if crossed:
                z.n_cross += 1
                if z.n_cross >= P.max_cross:
                    graveyard.append(z)
                    zones.pop(i)
                else:
                    z.is_res = not z.is_res
                    z.pending = True
        # 2) pivots confirmed at bar t  (pivot sits r bars back)
        j = t - r
        new_piv = False
        if j >= 0 and is_ph[j]:
            seq += 1
            uw = h[j] - max(o[j], c[j])
            _on_pivot(zones, pool, graveyard, Pivot(h[j], j, uw, True, seq), a, t, c[t], P)
            new_piv = True
        if j >= 0 and is_pl[j]:
            seq += 1
            lw = min(o[j], c[j]) - l[j]
            _on_pivot(zones, pool, graveyard, Pivot(l[j], j, lw, False, seq), a, t, c[t], P)
            new_piv = True
        if new_piv:
            _prune(zones, pool, graveyard, seq - 2 * P.mem, a, t, P)
            for z in zones:
                _restrengthen(z, a, t)
            _trim(zones, graveyard, True, t, P)
            _trim(zones, graveyard, False, t, P)
    return zones


def detect_entries(zones, prev_close, cur_high, cur_low):
    """Return list of (zone, is_retest) for zones the price just entered."""
    hits = []
    for z in zones:
        touching = cur_high >= z.bot and cur_low <= z.top
        was_outside = prev_close > z.top or prev_close < z.bot
        if touching and was_outside:
            hits.append((z, z.pending))
    return hits
