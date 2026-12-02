# Cours de l'hôtel des ventes, WoW: Forever

Tableau de bord des variations sur 24 h de l'hôtel des ventes de WoW: Forever, par catégorie, avec les objets les plus échangés, les plus fortes hausses et les plus fortes baisses.

## Comment ça marche

```
API Battle.net (toutes les heures)
   └─ collector/collect.py   → data/ah.sqlite  (agrégats par objet, 8 jours d'historique)
         └─ collector/build.py → site/dashboard.json
               └─ site/index.html (page statique, GitHub Pages)
```

- **Source** : routes de l'hôtel des ventes de Forever dans l'API Battle.net (`dynamic-forever-eu`, `/data/wow/ruleset/{id}/auctions/{maison}` et `/commodities`). Elles ne sont **pas documentées officiellement** et peuvent changer sans prévenir.
- **Prix de marché** : moyenne pondérée des 15 % d'unités les moins chères, pour résister aux annonces isolées.
- **Variation d'une catégorie** : variation médiane du prix de marché de ses objets entre le dernier relevé et celui d'il y a 24 h (± 3 h). Un objet ne compte que s'il a au moins 3 annonces aux deux relevés.
- **« Les plus échangés » est une estimation.** L'API ne donne que les annonces en vente, jamais les ventes. On compte les annonces disparues entre deux relevés, hors celles qui allaient expirer. Les annulations y sont incluses : c'est une borne haute.
- **Noms d'objets** : environ 40 % des objets en vente n'ont pas de fiche dans l'API objets de Forever. Ils s'affichent « Objet n° … » et ne sont pas classés tant qu'on ne les ajoute pas dans `data/item_overrides.json`.

## Mise en place (GitHub Actions + GitHub Pages, gratuit)

1. Créer une application sur https://develop.battle.net/access/clients pour obtenir un identifiant et un secret client.
2. Dans le dépôt : *Settings → Secrets and variables → Actions*
   - Secrets : `BNET_CLIENT_ID`, `BNET_CLIENT_SECRET`
   - Variables : `WOW_REGION` = `eu`, `WOW_RULESET_ID` = `1` (JcJ), `WOW_HOUSE_ID` = la maison Horde à suivre
3. *Settings → Pages* : source « GitHub Actions ».
4. Lancer le workflow « Relevé horaire » à la main une première fois. Les variations apparaissent après 24 h de relevés.

Pour trouver la maison : `BNET_CLIENT_ID=… BNET_CLIENT_SECRET=… python collector/collect.py --list-houses`

## Tester sans clé API

```
python collector/demo.py          # écrit site/dashboard.json avec des données FICTIVES
python -m http.server -d site     # puis http://localhost:8000
```

Python 3.10+ sans dépendance externe.
