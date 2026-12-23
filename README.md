# Bot d'alertes FEELS (gratuit, 24/7)

Surveille les **zones S/R FEELS** sur **V75 et V100** en **H1 et H4**, et envoie une
**notif push** sur ton téléphone (ntfy) dès que le prix **touche une zone**, avec un
tag spécial quand c'est un **retest après cassure**.

Tourne gratuitement sur **GitHub Actions** (toutes les ~15 min), sans PC allumé.

```
Deriv (bougies H1/H4 V75+V100) → zones FEELS (Python) → entrée dans une zone ? → ntfy → 📱
```

## Fichiers
- `feels.py` — moteur de zones FEELS (port fidèle du Pine).
- `deriv_ws.py` — récupération des bougies Deriv (multi-cluster).
- `run_once.py` — un passage : calcule, détecte, notifie.
- `notify.py` — envoi ntfy.
- `config.py` — instruments, timeframes, réglages.
- `state.json` — mémoire anti-spam (mis à jour à chaque run).
- `../.github/workflows/feels-alert.yml` — le planificateur (cron 15 min).

## Réglages (config.py)
- **Instruments** : `1HZ75V` / `1HZ100V` (variantes « 1s », comme ton V30=1HZ30V).
  👉 Si ton graphe TradingView utilise les *Volatility 75/100 Index* standards, mets `R_75` / `R_100` pour que les zones correspondent.
- **Timeframes** : H1 + H4.
- **Preset** : `Swing` (comme sur ton graphe).

## Installation (tout dans le navigateur, pas besoin de git)

### 1. ntfy (le téléphone)
1. Installe l'appli **ntfy** (Android/iOS).
2. Choisis un **topic secret** unique, ex. `keelyns-feels-a1b2c3`.
3. Dans l'appli : **+ → S'abonner à un sujet** → entre ce nom.

### 2. GitHub (l'hébergement gratuit)
1. Crée un compte sur **github.com** (gratuit).
2. **New repository** → nom au choix → **Public** (⚠️ public = minutes Actions illimitées gratuites) → *Create*.
3. **Add file → Upload files** → dépose le dossier `alertbot/` **et** le dossier `.github/`. Commit.
4. **Settings → Secrets and variables → Actions → New repository secret** :
   - Name : `NTFY_TOPIC`  — Value : ton topic (ex. `keelyns-feels-a1b2c3`).
5. Onglet **Actions** → active les workflows si demandé.
6. **Actions → FEELS alert bot → Run workflow** (pour tester tout de suite).

→ Ensuite ça tourne **tout seul toutes les 15 min**. Dès qu'un prix touche une zone FEELS, ton téléphone sonne.

## Notes
- Les bougies Deriv n'ont **pas de volume** → zones pilotées par mèche + récence (comme sur ton graphe pour les synthétiques).
- Latence ~15 min (le cron). Parfait pour des niveaux H1/H4.
- Les alertes peuvent **légèrement** différer du graphe TradingView (données/volume), mais les zones sont calculées avec la **même logique**.
- `state.json` est ré-écrit à chaque run (anti-spam). C'est normal de voir des commits « state [skip ci] ».
