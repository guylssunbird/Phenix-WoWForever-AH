import json, re, sys, collections
sys.path.insert(0, "/tmp/claude-0/r60tools")
from parse import parse
FR = {"alchemy": "alchimie", "engineering": "ingénierie", "blacksmithing": "forge",
      "leatherworking": "travail du cuir", "tailoring": "couture", "enchanting": "enchantement"}
vendor = {}; out = {}; srcs = collections.Counter(); multi = 0
for slug, fr in FR.items():
    h = open(f"/tmp/claude-0/r60/{slug}.html", encoding="utf-8").read()
    recs, n2i = parse(f"/tmp/claude-0/r60/{slug}.html")
    yields = {}
    for m in re.finditer(r'items/(\d+)-[^"]*"[^>]*>.*?<span class="q\d">[^<]*</span>(?:<small>makes (\d+)</small>)?', h):
        if m.group(2): yields[int(m.group(1))] = int(m.group(2))
    seen = set(); lst = []
    for r in recs:
        key = (r["product"], tuple((q, n) for q, n, _, _ in r["reagents"]))
        if key in seen: continue
        seen.add(key)
        for _, _, s, _ in r["reagents"]: srcs[s] += 1
        e = {"product": r["product"], "skill": r["skill"], "quality": r["quality"],
             "reagents": [[n2i[n], q] for q, n, _, _ in r["reagents"]]}
        for q, n, s, cu in r["reagents"]:
            if s == "vendor" and cu and q:
                vendor[n2i[n]] = round(cu / q)
        if r["product"] in yields: e["yield"] = yields[r["product"]]; multi += 1
        lst.append(e)
    if fr == "alchimie":
        ess = {7076, 7080, 7082, 7078, 12803, 12808}
        for e in lst:
            if e["product"] == 12360: e["cooldown_h"] = 48
            elif e["product"] in ess and len(e["reagents"]) == 1 and e["reagents"][0][0] in ess: e["cooldown_h"] = 24
    out[fr] = sorted(lst, key=lambda e: -(e["skill"] or 0))
    print(fr, len(lst))
print(srcs, "multi-yield", multi)
json.dump({"_comment": "Recettes de WoW Forever (relevées sur 60.tools le 4 décembre 2026). reagents : [id, quantité]. yield : nombre d'objets créés. cooldown_h : temps de recharge (ajouté à la main).",
           "vendor_prices": {str(k): v for k, v in sorted(vendor.items())}, **out}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
