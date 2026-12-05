"""Client minimal pour l'API Battle.net, version WoW: Forever.

L'API de l'hôtel des ventes de Forever n'est pas documentée officiellement.
Routes relevées par la communauté (forum API Blizzard, novembre 2026) :
  /data/wow/ruleset/index                               (dynamic-forever-{region})
  /data/wow/ruleset/{id}/auctions/                      (barre oblique finale obligatoire)
  /data/wow/ruleset/{id}/auctions/{houseId}             -> auctions (objets)
  /data/wow/ruleset/{id}/auctions/{houseId}/commodities -> commodities
"""
from __future__ import annotations

import base64
import http.client
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request


class BlizzardError(RuntimeError):
    pass


class Client:
    def __init__(self, client_id: str, client_secret: str, region: str = "eu", locale: str = "en_GB"):
        self.region = region.lower()
        self.locale = locale
        self._id = client_id
        self._secret = client_secret
        self._token: str | None = None
        self._token_exp = 0.0

    # --- authentification -------------------------------------------------
    def _auth(self) -> str:
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        creds = base64.b64encode(f"{self._id}:{self._secret}".encode()).decode()
        req = urllib.request.Request(
            "https://oauth.battle.net/token",
            data=b"grant_type=client_credentials",
            headers={"Authorization": f"Basic {creds}",
                     "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
        self._token = body["access_token"]
        self._token_exp = time.time() + int(body.get("expires_in", 3600))
        return self._token

    # --- requêtes ---------------------------------------------------------
    def get(self, path: str, namespace: str, locale: bool = True, retries: int = 4, flavor: str = "forever"):
        params = {"namespace": f"{namespace}-{flavor}-{self.region}"}
        if locale:
            params["locale"] = self.locale
        url = f"https://{self.region}.api.blizzard.com{path}?{urllib.parse.urlencode(params)}"
        delay = 2.0
        for attempt in range(retries):
            req = urllib.request.Request(url, headers={
                "Authorization": f"Bearer {self._auth()}",
                "Accept-Encoding": "gzip",
            })
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    raw = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                    return json.loads(raw)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code == 429:
                    print("API Blizzard : limite de requêtes atteinte, pause.", flush=True)
                if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise BlizzardError(f"{e.code} sur {path}") from e
            except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
                if attempt < retries - 1:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise
        raise BlizzardError(f"échec sur {path}")

    # --- hôtel des ventes -------------------------------------------------
    def rulesets(self):
        return self.get("/data/wow/ruleset/index", "dynamic")

    def houses(self, ruleset_id: int):
        return self.get(f"/data/wow/ruleset/{ruleset_id}/auctions/", "dynamic")

    def house_auctions(self, ruleset_id: int, house_id: int):
        return self.get(f"/data/wow/ruleset/{ruleset_id}/auctions/{house_id}", "dynamic", locale=False)

    def house_commodities(self, ruleset_id: int, house_id: int):
        return self.get(f"/data/wow/ruleset/{ruleset_id}/auctions/{house_id}/commodities", "dynamic", locale=False)

    # --- objets -----------------------------------------------------------
    # Beaucoup d'objets en vente sur Forever n'ont pas de fiche dans static-forever.
    # On se rabat alors sur la base Classic Era (static-classic1x), qui a les mêmes objets.
    def item(self, item_id: int, flavor: str = "forever"):
        return self.get(f"/data/wow/item/{item_id}", "static", flavor=flavor)

    def item_media(self, item_id: int, flavor: str = "forever"):
        return self.get(f"/data/wow/media/item/{item_id}", "static", locale=False, flavor=flavor)
