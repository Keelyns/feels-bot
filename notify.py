"""Envoi d'une notification push via ntfy.sh (fait sonner/vibrer le téléphone)."""
import urllib.request


def ntfy_send(server, topic, title, message, priority="high", tags="rotating_light", click=None):
    """Envoie une notif ntfy. title/tags doivent rester en ASCII (en-têtes HTTP)."""
    url = f"{server.rstrip('/')}/{topic}"
    headers = {
        "Title": title.encode("ascii", "ignore").decode("ascii"),
        "Priority": priority,                 # max, high, default, low, min
        "Tags": tags,                         # emojis ntfy, ex: rotating_light
    }
    if click:
        headers["Click"] = click
    req = urllib.request.Request(url, data=message.encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status
