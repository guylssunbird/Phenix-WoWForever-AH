import re, sys, json, html as H
def parse(path):
    h = open(path, encoding="utf-8").read()
    # nom -> id depuis la charge RSC : ["$","li","15417",{"children":[[..."children":[14," x ","Devilsaur Leather"
    name2id = {}
    for m in re.finditer(r'\\"li\\",\\"(\d+)\\",\{\\"children\\":\[\[\\"\$\\",\\"span\\",null,\{\\"children\\":\[(\d+),\\" x \\",\\"((?:[^\\"]|\\\\.)+?)\\"', h):
        name2id[m.group(3)] = int(m.group(1))
    recipes = []
    body = h.split("<tbody", 1)[1] if "<tbody" in h else h
    for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        pm = re.search(r'href="https://www\.60\.tools/items/(\d+)-[^"]*"', tr)
        if not pm or "ah-breakdown" not in tr:
            continue
        nm = re.search(r'<span class="q(\d)">([^<]+)</span>', tr)
        regs = []
        for q, name, src, coins in re.findall(r"<li><span>(\d+)<!-- --> x <!-- -->(.*?)<!-- --> <small>\(<!-- -->(.*?)<!-- -->\)</small></span>(.*?)</li>", tr):
            name = H.unescape(name)
            cu = 0
            for v, u in re.findall(r"(\d+)<!-- -->([gsc])<", coins):
                cu += int(v) * {"g": 10000, "s": 100, "c": 1}[u]
            regs.append([int(q), name, src, cu])
        tds = re.findall(r'<td class="ah-num[^"]*">(.*?)</td>', tr, re.S)
        skill = int(re.sub(r"\D", "", tds[0]) or 0) if tds else None
        sold = re.sub(r"<[^>]+>", "", tds[-1]) if tds else ""
        recipes.append({"product": int(pm.group(1)), "name_en": H.unescape(nm.group(2)) if nm else None,
                        "quality": int(nm.group(1)) if nm else None, "skill": skill,
                        "sold24_60tools": sold, "reagents": regs})
    return recipes, name2id
if __name__ == "__main__":
    r, n = parse(sys.argv[1])
    miss = {x[1] for rr in r for x in rr["reagents"] if x[1] not in n}
    print(len(r), len(n), "missing", len(miss), list(miss)[:20])
    print(json.dumps(r[0])[:500])
