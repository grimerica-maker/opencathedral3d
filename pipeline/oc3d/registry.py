"""Load the cathedral registry from a Wikidata pull (live query or saved result)."""
from __future__ import annotations
import json, re, sys
from collections import defaultdict
from psycopg.types.json import Jsonb  # noqa: F401
from .db import connect

DESTROYED = re.compile(r"destroyed|demolished|lost building", re.I)
RUINED = re.compile(r"ruin|partially destroyed", re.I)
FORMER = re.compile(r"former cathedral", re.I)
TRADITIONS = [("Eastern Orthodox", "Orthodox"), ("Romanian Orthodox", "Orthodox"), ("Oriental Orthodox", "Oriental Orthodox"), ("Catholic", "Catholic"),
              ("Anglican", "Anglican"), ("Lutheran", "Lutheran"), ("sobor", "Orthodox")]
qid = lambda r: r["c"]["value"].rsplit("/", 1)[1]
val = lambda r, k: (r.get(k) or {}).get("value")


def building_state(types: str, status: str) -> str:
    """Conservation status wins. An item typed as both a cathedral and a destroyed building was lost and often rebuilt,
    so a "preserved" status keeps it as existing."""
    if RUINED.search(status): return "ruined"
    if "reconstruction" in status: return "existing"
    if DESTROYED.search(status): return "destroyed"
    if status and "preserved" in status: return "existing"
    if DESTROYED.search(types): return "destroyed"
    if RUINED.search(types): return "ruined"
    return "former" if FORMER.search(types) else "existing"


def rows(data: dict):
    label, types, status, styles, dims = {}, defaultdict(set), defaultdict(set), defaultdict(set), {}
    for r in data["label"]:
        label[qid(r)] = val(r, "en") or val(r, "mul") or val(r, "any")
    for r in data["type"]:
        types[qid(r)].add(r["tl"]["value"])
    for r in data["status"]:
        # "Dissolved" dates are ignored: they often mean an abbey or an earlier building, not the cathedral standing today.
        if val(r, "sl"): status[qid(r)].add(val(r, "sl"))
    for r in data["style"]:
        styles[qid(r)].add(r["sl"]["value"])
    for r in data["dims"]:
        d = dims.setdefault(qid(r), {})
        for k, lo, hi in (("h", 4, 200), ("len", 5, 300), ("w", 3, 200)):  # drop unit mistakes
            v = val(r, k)
            if v and lo <= float(v) <= hi: d[k] = max(d.get(k, 0), float(v))
    inc = {qid(r): int(r["inc"]["value"]) for r in data["dates"]}
    media = {qid(r): r for r in data["media"]}
    wiki = {qid(r): r["a"]["value"].rsplit("/wiki/", 1)[1] for r in data["enwiki"]}
    for r in data["core"]:
        q = qid(r)
        if not label.get(q):
            continue
        m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", val(r, "coord") or "")
        t = " | ".join(types[q]); s = " | ".join(status[q])
        state = building_state(t, s)
        md = media.get(q, {}); d = dims.get(q, {})
        yield dict(id=q, name=label[q], country=val(r, "cc"), lon=float(m[1]) if m else None, lat=float(m[2]) if m else None, state=state,
                   inception=inc.get(q), tradition=next((n for k, n in TRADITIONS if k.lower() in t.lower()), None), styles=sorted(styles[q]),
                   h=d.get("h"), l=d.get("len"), w=d.get("w"), commons=val(md, "ccat"), enwiki=wiki.get(q), photo=bool(val(md, "img")),
                   plan=bool(val(md, "plan")), links=int(val(r, "links") or 0), source="Wikidata (CC0)")

UPSERT = """INSERT INTO cathedral (id,name,country,geom,state,inception,tradition,styles,height_m,length_m,width_m,commons_category,enwiki,has_photo,has_plan,sitelinks,coverage,source)
VALUES (%(id)s,%(name)s,%(country)s, CASE WHEN %(lon)s::float8 IS NULL THEN NULL ELSE ST_SetSRID(ST_MakePoint(%(lon)s::float8,%(lat)s::float8),4326)::geography END,
 %(state)s,%(inception)s,%(tradition)s,%(styles)s,%(h)s,%(l)s,%(w)s,%(commons)s,%(enwiki)s,%(photo)s,%(plan)s,%(links)s,
 (CASE WHEN %(photo)s OR %(plan)s OR %(commons)s::text IS NOT NULL THEN 'historical_only' ELSE 'awaiting' END)::coverage_class, %(source)s)
ON CONFLICT (id) DO UPDATE SET name=EXCLUDED.name,country=EXCLUDED.country,geom=EXCLUDED.geom,state=EXCLUDED.state,inception=EXCLUDED.inception,tradition=EXCLUDED.tradition,
 styles=EXCLUDED.styles,height_m=EXCLUDED.height_m,length_m=EXCLUDED.length_m,width_m=EXCLUDED.width_m,commons_category=EXCLUDED.commons_category,enwiki=EXCLUDED.enwiki,
 has_photo=EXCLUDED.has_photo,has_plan=EXCLUDED.has_plan,sitelinks=EXCLUDED.sitelinks,source=EXCLUDED.source,updated_at=now()"""

# Cathedrals with a model in the library that the Wikidata "cathedral" query doesn't return.
EXTRA = [
    dict(id="Q2204013", name="La Seu Vella (Old Cathedral of Lleida)", country="ES", lat=41.61778, lon=0.62667, inception=1203, commons="Old Cathedral of Lleida", enwiki="Old_Cathedral_of_Lleida", tradition="Catholic", state="former", source="Wikidata (CC0)"),
    dict(id="Q56148505", name="Cathedral of Panagia Portaitissa of Iberia (Makhata)", country="GE", lat=41.71406, lon=44.84104, inception=2019, commons="Makhata Cathedral, Tbilisi", enwiki="Cathedral_of_Panagia_Portaitissa_of_Iberia", tradition="Orthodox", source="Wikidata (CC0)"),
    dict(id="Q3047420", name="Old Cathedral of Salamanca", country="ES", lat=40.96045, lon=-5.66646, inception=1200, commons="Catedral Vieja de Salamanca", enwiki="Old_Cathedral_of_Salamanca", tradition="Catholic", source="Wikidata (CC0)"),
    dict(id="Q605621", name="Cathedral of San Vicente, Roda de Isábena", country="ES", lat=42.29149, lon=0.52834, inception=956, commons="Cathedral of Roda de Isábena", enwiki="Roda_de_Isábena_Cathedral", tradition="Catholic", state="former", source="Wikidata (CC0)"),
    dict(id="Q601540", name="Magnus Cathedral, Kirkjubøur", country="FO", lat=61.9553, lon=-6.7917, inception=1300, commons=None, enwiki=None, tradition="Catholic", state="ruined", source="Wikidata (CC0)"),
    dict(id="oc-pskov-st-john-baptist", name="St John the Baptist Cathedral, Pskov", country="RU", tradition="Orthodox", source="Model description; no Wikidata match yet"),
    dict(id="oc-pryluky-holy-nativity", name="Cathedral of the Holy Nativity, Pryluky", country="UA", tradition="Orthodox", source="Model description; no Wikidata match yet"),
]

def load(data: dict) -> int:
    n = 0
    blank = dict(lat=None, lon=None, state="existing", inception=None, tradition=None, styles=[], h=None, l=None, w=None, commons=None, enwiki=None, photo=False, plan=False, links=0)
    with connect() as c:
        for r in list(rows(data)) + [{**blank, **e} for e in EXTRA]:
            c.execute(UPSERT, r); n += 1
    return n

if __name__ == "__main__":
    print(load(json.load(open(sys.argv[1]))["data"]), "cathedrals loaded")
