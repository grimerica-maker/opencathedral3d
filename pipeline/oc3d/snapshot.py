"""Publish the database as read-only JSON for the website and API. The site needs no database of its own."""
import json, os, sys
from collections import Counter
from .db import connect
from .process import catalog
from .rights import PUBLISHABLE, attribution

def write(out: str) -> None:
    os.makedirs(out, exist_ok=True)
    with connect() as c:
        cath = c.execute("""SELECT id,name,country,ST_Y(geom::geometry) lat,ST_X(geom::geometry) lon,state,inception,tradition,styles,height_m,length_m,width_m,commons_category,enwiki,has_photo,has_plan,sitelinks,coverage,source
                            FROM cathedral ORDER BY sitelinks DESC, id""").fetchall()
        assets = c.execute("SELECT * FROM asset ORDER BY (coverage='complete_scan') DESC, (quality->>'score')::int DESC, id").fetchall()
        files = c.execute("SELECT f.*, b.bytes, b.media_type FROM asset_file f JOIN blob b USING (sha256) ORDER BY role, format").fetchall()
        cand = c.execute("SELECT source,source_id,title,creator,page_url,rights,rights_reason,flags,cathedral_id,status,meta->>'kind' kind FROM candidate WHERE status<>'acquired' ORDER BY source,title").fetchall()
        runs = c.execute("SELECT DISTINCT ON (source) source,finished_at,seen,new,error FROM discovery_run WHERE finished_at IS NOT NULL ORDER BY source, id DESC").fetchall()
    for x in cath:
        for k in ("lat", "lon"): x[k] = None if x[k] is None else round(x[k], 5)
    cat = catalog()
    for a in assets:
        a["cam"] = cat[a["id"]]["cam"][:2]; a["walk"] = cat[a["id"]].get("walk")
        assert a["rights"] in PUBLISHABLE
        a["attribution"] = attribution(a["title"], a["creator"], a["licence_name"], a["licence_url"], a["original_url"], "recentred, simplified and converted by OpenCathedral3D")
        a["files"] = [dict(role=f["role"], format=f["format"], name=f["filename"], sha256=f["sha256"], bytes=f["bytes"], detail=f["detail"]) for f in files if f["asset_id"] == a["id"]]
    summary = dict(total=len(cath), located=sum(x["lat"] is not None for x in cath), countries=len({x["country"] for x in cath if x["country"]}), models=len(assets),
                   coverage=Counter(x["coverage"] for x in cath), state=Counter(x["state"] for x in cath), licences=Counter(a["licence_name"] for a in assets),
                   candidates=Counter(x["status"] for x in cand), bySource={s: Counter(x["status"] for x in cand if x["source"] == s) for s in {x["source"] for x in cand}}, runs=runs)
    dump = lambda n, d: json.dump(d, open(f"{out}/{n}.json", "w"), ensure_ascii=False, separators=(",", ":"), default=str)
    dump("cathedrals", cath); dump("models", assets); dump("candidates", cand); dump("summary", summary)
    print({k: summary[k] for k in ("total", "located", "countries", "models")}, dict(summary["candidates"]))

if __name__ == "__main__": write(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "../../web/data"))
