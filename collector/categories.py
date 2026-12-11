"""Catégories du tableau de bord, à partir de la classe et sous-classe d'objet.

Classes d'objets de l'ère Classic : 0 = Consommable, 6 = Projectile (flèches, balles), 7 = Artisanat.
"""

CATEGORIES = [
    ("flacons", "Flacons"),
    ("elixirs", "Élixirs"),
    ("potions", "Potions"),
    ("huiles", "Huiles et pierres"),
    ("nourriture", "Nourriture"),
    ("parchemins", "Parchemins"),
    ("divers", "Divers"),
    ("munitions", "Munitions"),
    ("tissu", "Tissu"),
    ("metaux", "Métaux et pierres"),
    ("cuir", "Cuir"),
    ("herbes", "Herbes"),
    ("enchantement", "Enchantement"),
    ("autres", "Autres composants"),
]

_CONSUMABLE = {3: "flacons", 2: "elixirs", 1: "potions", 6: "huiles",
               5: "nourriture", 4: "parchemins", 0: "divers", 7: "divers", 8: "divers"}
_TRADE = {5: "tissu", 7: "metaux", 6: "cuir", 9: "herbes", 12: "enchantement"}


def category_for(class_id: int | None, subclass_id: int | None) -> str | None:
    """Renvoie la clé de catégorie, ou None si l'objet n'entre pas dans le tableau."""
    if class_id == 0:
        return _CONSUMABLE.get(subclass_id, "divers")
    if class_id == 6:
        return "munitions"
    if class_id == 7:
        return _TRADE.get(subclass_id, "autres")
    return None
