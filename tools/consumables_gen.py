# Génère data/consumables.json : python tools/consumables_gen.py data/consumables.json
import json
# id: (cat, nom FR (Wowhead Forever fr), qualité, icône wowhead, effet court)
C = {
 274273:("flacon","Flacon de justesse naturelle","UNCOMMON","inv_potionc_5","+30 Endurance ; +2 % toucher à Hyjal et aux Profondeurs des Saisons. 2 h."),
 274275:("flacon","Flacon de précision naturelle","UNCOMMON","inv_potionc_3","+30 Endurance ; −2 % d'esquive/parade adverses à Hyjal et aux Profondeurs des Saisons. 2 h."),
 274274:("flacon","Flacon d’agression naturelle","UNCOMMON","inv_potionc_1","+30 Endurance ; +2 % critique à Hyjal et aux Profondeurs des Saisons. 2 h."),
 274276:("flacon","Flacon de rapidité naturelle","UNCOMMON","inv_potionc_4","+30 Endurance ; +2 % hâte à Hyjal et aux Profondeurs des Saisons. 2 h."),
 13512:("flacon","Flacon de pouvoir suprême","COMMON","inv_potion_41","+150 dégâts des sorts. 2 h, persiste après la mort."),
 13510:("flacon","Flacon des Titans","COMMON","inv_potion_62","+1200 points de vie max. 2 h."),
 13511:("flacon","Flacon de sagesse distillée","COMMON","inv_potion_97","+2000 mana max. 2 h."),
 13513:("flacon","Flacon de résistance chromatique","COMMON","inv_potion_48","+25 à toutes les résistances. 2 h."),
 250328:("elixir","Élixir de ruse","COMMON","inv_potion_166","+25 Agilité et +25 Intelligence. 30 min."),
 250350:("elixir","Élixir de férocité","COMMON","inv_potion_161","+18 Force et +18 Agilité. 30 min."),
 250351:("elixir","Élixir du grizzly","COMMON","inv_potion_160","+25 Force, +2 % critique. 30 min."),
 13452:("elixir","Elixir de la Mangouste","COMMON","inv_potion_32","+25 Agilité, +2 % critique. 30 min."),
 250337:("elixir","Élixir de la chouette","COMMON","inv_potion_164","+25 Intelligence, +2 % critique. 30 min."),
 250338:("elixir","Élixir des sages","COMMON","inv_potion_165","+25 Esprit, +2 % critique. 30 min."),
 250348:("elixir","Élixir de la baleine","COMMON","inv_potion_163","+25 Esprit, +2 % critique. 30 min."),
 9187:("elixir","Elixir d'Agilité supérieure","COMMON","inv_potion_94","+25 Agilité. 1 h."),
 9206:("elixir","Élixir de Force supérieure","COMMON","inv_potion_59","+25 Force. 1 h."),
 13454:("elixir","Elixir des arcanes supérieur","COMMON","inv_potion_109","+35 dégâts des sorts. 1 h."),
 9264:("elixir","Elixir de Puissance de l'ombre","COMMON","inv_potion_48","+40 dégâts d'ombre. 30 min."),
 250343:("elixir","Élixir de puissance de la nature","COMMON","inv_potion_97","+40 dégâts de nature. 30 min."),
 21546:("elixir","Élixir de puissance sacrée","COMMON","inv_potion_62","+40 dégâts du sacré. 30 min."),
 6373:("elixir","Élixir de puissance du feu","COMMON","inv_potion_55","+10 dégâts de feu. 30 min."),
 250341:("elixir","Élixir magesang supérieur","COMMON","inv_potion_168","20 mana toutes les 5 s. 30 min."),
 250333:("elixir","Élixir des clercs supérieur","COMMON","inv_potion_150","+40 aux soins. 30 min."),
 13447:("elixir","Elixir des Sages","COMMON","inv_potion_29","+18 Intelligence et Esprit. 1 h."),
 9179:("elixir","Elixir d'Intelligence supérieure","COMMON","inv_potion_10","+25 Intelligence. 1 h."),
 250335:("elixir","Élixir de robustesse supérieure","COMMON","inv_potion_45","+400 points de vie max. 30 min."),
 250329:("elixir","Élixir de la phalange","COMMON","trade_alchemy_dpotion_a25","+400 points de vie max et +500 Armure. 30 min."),
 13445:("elixir","Élixir de défense supérieure","COMMON","inv_potion_66","+450 Armure. 1 h."),
 20004:("elixir","Élixir de sang de Troll majeur","COMMON","inv_potion_82","20 vie toutes les 5 s. 1 h."),
 12820:("elixir","Eau de feu des Tombe-hiver","COMMON","inv_potion_92","+35 puissance d'attaque en mêlée. 20 min."),
 246948:("elixir","Eau-de-feu distillée","COMMON","inv_potion_92","+35 puissance d'attaque en mêlée. 20 min."),
 250943:("potion","Potion de frénésie majeure","COMMON","inv_potione_6","+80 puissance d'attaque pendant 30 s."),
 250937:("potion","Potion d’explosion de sorts majeure","COMMON","inv_potione_4","+47 dégâts des sorts pendant 30 s."),
 250949:("potion","Potion de soigneur majeure","COMMON","inv_potione_2","+88 aux soins pendant 30 s."),
 250955:("potion","Potion de tueur de bêtes","COMMON","inv_alchemy_80_potion02yellow","+180 puissance d'attaque contre les bêtes. 5 min."),
 250954:("potion","Potion de purge d’élémentaires","COMMON","inv_alchemy_80_potion02blue","+105 dégâts des sorts contre les élémentaires. 5 min."),
 250953:("potion","Potion de feu draconique","COMMON","inv_potion_33","280 dégâts de feu en cône, puis 35 toutes les 2 s."),
 13442:("potion","Potion de rage puissante","COMMON","inv_potion_41","45 à 75 rage et +60 Force pendant 20 s."),
 13444:("potion","Potion de mana majeure","COMMON","inv_potion_76","Rend 1350 à 2250 mana."),
 13446:("potion","Potion de soins majeure","COMMON","inv_potion_54","Rend 1050 à 1750 vie."),
 18253:("potion","Potion de régénération majeure","COMMON","inv_potion_47","Rend 1440 à 1760 vie et mana."),
 13455:("potion","Potion de Bouclier de pierre supérieure","COMMON","inv_potion_69","+2000 Armure pendant 2 min."),
 13457:("potion","Potion de protection contre le Feu supérieure","COMMON","inv_potion_24","Absorbe 1950 à 3250 dégâts de feu."),
 13456:("potion","Potion de protection contre le Givre supérieure","COMMON","inv_potion_20","Absorbe 1950 à 3250 dégâts de givre."),
 13458:("potion","Potion de protection contre la Nature supérieure","COMMON","inv_potion_22","Absorbe 1950 à 3250 dégâts de nature."),
 13459:("potion","Potion de protection contre l'Ombre supérieure","COMMON","inv_potion_23","Absorbe 1950 à 3250 dégâts d'ombre."),
 13461:("potion","Potion de protection contre les Arcanes supérieure","COMMON","inv_potion_83","Absorbe 1950 à 3250 dégâts des arcanes."),
 5634:("potion","Potion de libre action","COMMON","inv_potion_04","Immunité aux étourdissements et ralentissements, 30 s."),
 20008:("potion","Potion de vive action","COMMON","inv_potion_07","Immunité aux étourdissements et ralentissements, 5 s, et les retire."),
 3387:("potion","Potion d'invulnérabilité limitée","COMMON","inv_potion_62","Insensible aux attaques physiques pendant 6 s."),
 250072:("nourriture","Steak de frappe rapide","COMMON","inv_misc_food_49","Bien nourri : +20 Agilité, 15 min."),
 250071:("nourriture","Steak de cerf fumant","COMMON","inv_misc_food_meat_cooked_01","Bien nourri : +20 Force, 15 min."),
 250075:("nourriture","Effiloché de raptor préhistorique","COMMON","inv_misc_food_124_skewer","Bien nourri : +20 Intelligence, 15 min."),
 250068:("nourriture","Ragoût de tortue savoureux","COMMON","inv_misc_food_cooked_braisedturtle","Bien nourri : +20 Endurance, 15 min."),
 250067:("nourriture","Hachis de chauve-souris","COMMON","inv_misc_food_115_condorsoup","Bien nourri : +20 Intelligence, 15 min."),
 13932:("nourriture","Saumon solécaille poché","COMMON","inv_misc_fish_19","Bien nourri : +40 puissance d'attaque, 15 min."),
 13934:("nourriture","Steak de barracuda","COMMON","inv_misc_food_47","Bien nourri : +40 puissance d'attaque, 15 min."),
 13935:("nourriture","Pain de saumon","COMMON","inv_misc_fish_20","Bien nourri : +28 dégâts des sorts, 15 min."),
 13933:("nourriture","Ragoût de homard","COMMON","inv_drink_17","Bien nourri : +28 dégâts des sorts, 15 min."),
 13928:("nourriture","Calmar grillé","COMMON","inv_misc_fish_13","Bien nourri : +1 % critique, 15 min."),
 249870:("nourriture","Thé des sages","COMMON","inv_drink_15","Boisson. Bien nourri : +44 aux soins, 15 min."),
 238639:("nourriture","Omelette du Lever de soleil","COMMON","inv_misc_food_35","Bien nourri : +25 dégâts des sorts, +55 aux soins (et plus)."),
 12217:("nourriture","Chili de souffle de dragon","COMMON","inv_drink_17","Enflamme parfois les ennemis frappés en mêlée. Se cumule avec Bien nourri."),
 21151:("nourriture","Rhum de Rumsey label noir","COMMON","inv_drink_04","+15 Endurance, 15 min. Se cumule avec Bien nourri."),
 20749:("arme","Huile de sorcier brillante","COMMON","inv_potion_105","+36 dégâts et soins des sorts, +1 % critique des sorts. 30 min."),
 20750:("arme","Huile de sorcier","COMMON","inv_potion_104","+24 dégâts et soins des sorts. 30 min."),
 20748:("arme","Huile de mana brillante","COMMON","inv_potion_100","15 mana toutes les 5 s, +30 aux soins. 30 min."),
 12404:("arme","Pierre à aiguiser dense","COMMON","inv_stone_sharpeningstone_05","+8 dégâts, armes tranchantes. 30 min."),
 12643:("arme","Caillou dense","COMMON","inv_stone_weightstone_05","+8 dégâts, armes contondantes. 30 min."),
 18262:("arme","Pierre à aiguiser élémentaire","UNCOMMON","inv_stone_02","+2 % critique en mêlée. 30 min."),
 3824:("arme","Huile des ténèbres","COMMON","inv_potion_23","15 % de chances de lancer Trait de l'ombre en mêlée. 30 min."),
 3829:("arme","Huile glaciale","COMMON","inv_potion_20","10 % de chances de lancer Éclair de givre en mêlée. 30 min."),
 2892:("arme","Poison mortel","COMMON","ability_rogue_dualweild","Poison de voleur (lié, fabriqué par le voleur)."),
 6947:("arme","Poison instantané","COMMON","ability_poisons","Poison de voleur (lié, fabriqué par le voleur)."),
 274387:("autre","Flèche plumevive","EPIC","inv_ammo_arrow_06","Flèches, +24,5 dégâts par seconde."),
 274388:("autre","Munitions de frappe rapide","EPIC","inv_ammo_bullet_06","Balles, +24,5 dégâts par seconde."),
 18283:("autre","Hyperviseur Biznicks 247 x 128","RARE","inv_misc_spyglass_02","Lunette permanente : +3 % toucher (arc, arme à feu)."),
 279272:("autre","Lunettes d’ultra-précision SUR-T","RARE","inv_engineering_90_scope_blue","Lunette permanente : +2 % critique (arc, arme à feu, arbalète)."),
 20520:("autre","Rune ténébreuse","UNCOMMON","spell_shadow_sealofkings","Rend 900 à 1500 mana, coûte 600 à 1000 vie."),
 7676:("autre","Thé de chardon","COMMON","inv_drink_milk_05","Rend 100 énergie."),
 14530:("autre","Bandage épais en étoffe runique","COMMON","inv_misc_bandage_12","Rend 2000 vie en 8 s."),
 10646:("autre","Charge de sapeur gobelin","COMMON","spell_fire_selfdestruct","450 à 750 dégâts de feu autour de soi (ingénieur)."),
 18588:("autre","Dynamite Ev-Lan II","COMMON","inv_misc_bomb_03","213 à 287 dégâts de feu en zone (ingénieur)."),
 277500:("autre","Parchemin d’imprégnation de flamme supérieure","UNCOMMON","inv_10_inscription2_repcontracts_scroll_02_uprez_color2","+20 dégâts de feu, 1 h."),
 277501:("autre","Parchemin d’imprégnation de givre supérieur","UNCOMMON","inv_10_inscription2_repcontracts_scroll_02_uprez","+20 dégâts de givre, 1 h."),
 277502:("autre","Parchemin d’imprégnation de précision","UNCOMMON","inv_10_inscription2_repcontracts_scroll_02_uprez_color4","+1 % critique, 1 h."),
 277493:("autre","Parchemin de familier chat","COMMON","inv_10_inscription2_repcontracts_scroll_02_uprez_color1","Familier chat, +12 Intelligence, 1 h."),
 10305:("autre","Parchemin de Protection IV","COMMON","inv_scroll_07","+240 Armure, 30 min."),
}
NAT = "Bonus seulement à Hyjal et aux Profondeurs des Saisons ; ailleurs (Onyxia), prends l'alternative."
CRIT = "Les élixirs de critique ne se cumulent pas entre eux : un seul."
M, A, S = 0, 1, 2   # principal, alternative, situationnel
G = "https://www.method.gg/wow-forever/class-guides/{}/enchants-and-consumables"
W = "https://www.wowhead.com/forever/guide/classes/{}/enchants-consumables-pve-{}"
def mel_str(): return [[12404,M,"Arme tranchante"],[12643,M,"Arme contondante"],[18262,A,"Pas encore vue à l'HV"]]
war_dps = [[274275,M,NAT],[13510,A,"Pour Onyxia"],[13452,A,"Ajout : agilité et critique. "+CRIT],[250351,A,CRIT],[9206,A,""],[12820,A,"Puissance d'attaque"],
           [13442,M,""],[13446,S,""],[13934,M,""],[250071,A,""]] + mel_str()
caster_mage = lambda scroll: [[13512,M,""],[13454,M,""],[250341,M,""],[250335,M,""],[250338,A,CRIT],[250937,M,""],[13444,M,""],[13446,S,""],
           [13935,M,""],[13933,A,""],[20749,M,"Pas encore vue à l'HV"],[20750,A,"En attendant l'huile brillante"],[scroll,M,""],[277493,M,""],[10305,A,""],[20520,A,""]]
lock = [[274274,M,NAT],[13512,A,"Pour Onyxia"],[9264,M,""],[13454,M,""],[250937,M,""],[18253,M,""],[20008,S,"Pas encore vue à l'HV"],
        [13935,M,""],[13933,A,""],[20749,M,"Pas encore vue à l'HV"],[20750,A,""],[20520,M,""]]
rogue = [[274273,M,NAT],[13510,A,"Pour Onyxia"],[13452,M,CRIT],[9187,A,""],[250943,M,""],[13446,M,""],
         [250072,M,"Viande exclusive à Forever"],[13928,A,"+1 % critique (choix de Method)"],[2892,M,"Fabriqué par le voleur lui-même"],[6947,M,"Fabriqué par le voleur lui-même"],[18262,A,"Pas encore vue à l'HV"],
         [7676,M,""],[14530,M,""],[10646,S,"Ingénieur"]]
hunter = [[274274,M,"Bonus seulement à Hyjal et aux Profondeurs des Saisons. Aucun flacon classique n'aide vraiment le chasseur à Onyxia."],[274273,A,"Même zone que le flacon d'agression."],[250328,M,"Agilité et intelligence"],[13452,A,CRIT],[250341,A,""],[250943,M,""],[250955,S,"Contre les bêtes"],[13444,M,""],
          [250072,M,"Viande exclusive à Forever"],[13932,A,""],[12217,A,""],[274388,M,"Arme à feu"],[274387,M,"Arc"],
          [279272,S,"Permanent, ingénieur"],[18283,S,"Permanent, ingénieur"],[18588,S,"Ingénieur"],[20520,A,""]]
heal = lambda flask_alt: [[13511,M,""],[274276,A,NAT] if flask_alt else None,[250333,M,""],[250341,M,""],[13447,A,""],[13444,M,""],[18253,M,""],[250949,A,""],
          [249870,M,""],[238639,A,"Pas encore vue à l'HV"],[20748,M,"Pas encore vue à l'HV"],[20749,A,"Pas encore vue à l'HV"],[20520,M,""]]
CLASSES = [
 ("Guerrier", [
   ("Armes","DPS mêlée",war_dps,G.format("arms-warrior"),"likely"),
   ("Fureur","DPS mêlée",war_dps,G.format("fury-warrior"),"likely"),
   ("Protection","Tank",[[274275,M,NAT],[13510,A,"Pour Onyxia"],[250329,M,""],[13445,A,""],[250335,A,""],[13455,M,""],[13446,M,""],[5634,S,""],
      [250068,M,""],[21151,M,""],[12217,A,""]] + mel_str(),G.format("protection-warrior"),"likely")]),
 ("Voleur", [
   ("Assassinat","DPS mêlée",rogue,G.format("assassination-rogue"),"likely"),
   ("Combat","DPS mêlée",rogue,G.format("combat-rogue"),"likely"),
   ("Finesse","DPS mêlée",rogue,G.format("subtlety-rogue"),"likely")]),
 ("Chasseur", [
   ("Maîtrise des bêtes","DPS distance",hunter,G.format("beast-mastery-hunter"),"likely"),
   ("Précision","DPS distance",hunter,W.format("hunter/marksmanship","dps"),"likely"),
   ("Survie","DPS distance",hunter,G.format("survival-hunter"),"likely")]),
 ("Mage", [
   ("Arcanes","Lanceur",caster_mage(277502),G.format("arcane-mage"),"likely"),
   ("Feu","Lanceur",caster_mage(277500)+[[6373,M,""]],G.format("fire-mage"),"likely"),
   ("Givre","Lanceur",caster_mage(277501),G.format("frost-mage"),"likely")]),
 ("Démoniste", [
   ("Affliction","Lanceur",lock,G.format("affliction-warlock"),"likely"),
   ("Démonologie","Lanceur",lock,G.format("demonology-warlock"),"likely"),
   ("Destruction","Lanceur",lock,G.format("destruction-warlock"),"likely")]),
 ("Prêtre", [
   ("Discipline","Soigneur",heal(True),None,"guessing"),
   ("Sacré","Soigneur",heal(True),None,"guessing"),
   ("Ombre","Lanceur",[[13512,M,""],[250337,M,CRIT],[13454,M,""],[9264,M,""],[250341,M,""],[250335,A,""],[250937,M,""],[13444,M,""],[3387,S,"Perd la menace"],[5634,S,""],
      [13935,M,""],[20749,M,"Pas encore vue à l'HV"],[20750,A,""],[20520,A,""]],G.format("shadow-priest"),"likely")]),
 ("Druide", [
   ("Équilibre","Lanceur",[[13512,M,""],[250337,M,CRIT],[13454,M,""],[250343,M,""],[250341,M,""],[250335,A,""],[250937,M,""],[250954,S,"Contre les élémentaires"],[13444,M,""],
      [250953,S,"Zone, en mêlée"],[13935,M,""],[20749,M,"Pas encore vue à l'HV"],[20750,A,""],[20520,M,""]],G.format("balance-druid"),"likely"),
   ("Farouche (DPS)","DPS mêlée",[[274274,M,NAT],[13510,A,"Pour Onyxia"],[13452,M,CRIT],[250351,A,CRIT],[12820,M,""],[246948,A,""],[13442,M,""],[250943,A,""],
      [250072,M,"Viande exclusive à Forever"],[250071,A,""],[13932,A,""],[7676,S,""],[10646,S,"Ingénieur"],[20520,A,""]],G.format("feral-dps-druid"),"likely"),
   ("Farouche (tank)","Tank",[[13510,M,""],[274275,A,NAT],[250329,M,""],[13452,M,CRIT],[13454,A,"Renforce le chili"],[13455,M,""],[13446,M,""],
      [250068,M,""],[21151,M,""],[12217,M,""],[10646,S,"Ingénieur"]],G.format("feral-tank-druid"),"likely"),
   ("Restauration","Soigneur",heal(True),G.format("restoration-druid"),"likely")]),
 ("Paladin", [
   ("Sacré","Soigneur",heal(False),G.format("holy-paladin"),"likely"),
   ("Protection","Tank",[[13512,M,"Tank aux sorts"],[274275,A,NAT],[13510,A,""],[250329,M,""],[13454,M,""],[21546,M,""],[13445,A,""],[13455,M,""],[13444,M,""],[13446,M,""],[5634,S,""],
      [13935,M,""],[250068,A,""],[21151,M,""],[12217,M,""],[20750,M,""],[10646,S,"Ingénieur"],[20520,M,""]],G.format("protection-paladin"),"likely"),
   ("Vindicte","DPS mêlée",[[13512,M,""],[21546,M,""],[13454,M,""],[250351,M,CRIT],[250329,A,""],[250937,M,""],[250943,A,""],[13444,M,""],[13446,S,""],
      [13933,M,""],[12217,M,""],[21151,A,""],[3824,M,""],[20749,A,"Pas encore vue à l'HV"],[12404,A,""],[12820,A,""],[20520,M,""]],W.format("paladin/retribution","dps"),"likely")]),
 ("Chaman", [
   ("Élémentaire","Lanceur",[[13512,M,""],[13454,M,""],[250343,M,""],[250341,M,""],[250337,A,CRIT],[250937,M,""],[13444,M,""],
      [13935,M,""],[13933,A,""],[20749,M,"Pas encore vue à l'HV"],[20750,A,""],[20520,M,""]],W.format("shaman/elemental","dps"),"guessing"),
   ("Amélioration","DPS mêlée",[[13512,M,"Choix de Wowhead"],[250351,M,CRIT],[9187,A,""],[13454,M,""],[250329,A,""],[250341,A,""],[12820,M,""],[246948,A,""],
      [13444,M,""],[250943,A,""],[13928,M,""],[250072,A,"Viande exclusive à Forever"],[12217,A,""],[3824,M,""],[20520,M,""]],W.format("shaman/enhancement","dps"),"likely"),
   ("Restauration","Soigneur",heal(True),None,"guessing")]),
]
specs = []
for cls, sl in CLASSES:
    for spec, role, picks, src, conf in sl:
        p = [x for x in picks if x]
        for x in p: assert x[0] in C, x
        specs.append({"class": cls, "spec": spec, "role": role, "source": src, "confidence": conf, "picks": p})
out = {
 "_comment": "Consommables de raid de WoW Forever, par spé. Noms et effets : Wowhead Forever (patch 1.60.1). Choix par spé : guides Method et Wowhead Forever de novembre 2026. picks = [id, 0 principal | 1 alternative | 2 situationnel, note]. confidence guessing = spé sans guide de raid, liste adaptée d'une spé proche.",
 "notes": ["Sur Forever, flacon et élixirs se cumulent.",
           "Les flacons « naturels » (exclusifs à Forever) ne donnent leur bonus qu'au mont Hyjal, au sommet d'Hyjal et aux Profondeurs des Saisons : pour Onyxia, reprends un flacon classique.",
           "La nourriture de Forever donne +20 à une caractéristique (viandes exclusives) au lieu des anciens bonus de 10 ; le calmar grillé donne désormais +1 % critique."],
 "categories": [["flacon","Flacons"],["elixir","Élixirs"],["potion","Potions"],["nourriture","Nourriture et boissons"],["arme","Armes : huiles, pierres, poisons"],["autre","Autres : runes, parchemins, munitions, explosifs"]],
 "items": {str(k): {"cat": v[0], "name": v[1], "q": v[2], "icon": v[3], "effect": v[4]} for k, v in C.items()},
 "specs": specs,
 "everyone": [[13457,M,"Onyxia : souffle de feu. Probable à chaque raid de 40."],[13513,S,"Résistances, combats magiques"],[5634,S,"Contre les étourdissements"],[3387,S,"Contre les dégâts physiques"],
              [13456,S,""],[13458,S,""],[13459,S,""],[13461,S,""],[13446,M,"Tout le monde en garde quelques-unes"]],
}
import sys
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(C), "objets,", len(specs), "spés")
