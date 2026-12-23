"""Configuration du bot d'alertes FEELS."""
import os

# Instruments à surveiller : nom affiché -> symbole Deriv.
# 1HZ75V / 1HZ100V = variantes "1s" (comme ton V30 = 1HZ30V).
# Si ton graphe TradingView utilise les "Volatility 75/100 Index" standards,
# remplace par "R_75" / "R_100".
SYMBOLS = {
    "V75":  "1HZ75V",
    "V100": "1HZ100V",
}

# Timeframes surveillés : nom -> granularité en secondes.
TIMEFRAMES = {
    "H1": 3600,
    "H4": 14400,
}

HISTORY_BARS = 1500          # bougies récupérées pour construire les zones
PRESET       = "Swing"       # preset FEELS (Scalp/Local/Swing/Major)

# ntfy : topic secret (mets-le en variable d'environnement / secret GitHub).
NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
NTFY_TOPIC  = os.environ.get("NTFY_TOPIC",  "REMPLACE-MOI-keelyns-feels")

STATE_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
