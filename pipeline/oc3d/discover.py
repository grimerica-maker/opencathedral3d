"""Discovery agent: search every source, judge rights, match to a cathedral, keep the backlog. Run on a schedule."""
from __future__ import annotations
import re, sys, unicodedata
from collections import defaultdict
from psycopg.types.json import Jsonb
from .connectors import CONNECTORS, Found, MissingKey
from .db import connect
from .rights import MAP_RIP, assess

GENERIC = set("the of and saint st san santa santo sankt sao cathedral cathedrale catedral kathedrale cattedrale duomo dom basilica minster church katedra sobor собор de la le les di da do del der des du in holy our lady notre dame "
              "3d model scan photogrammetry interior exterior facade portal door window old new view north south east west low poly high quality lidar point cloud mary john peter paul trinity christ metropolitan metropolitana real ciudad city town inmaculada concepcion immaculate conception assumption asuncion nativity sacred heart coeur sagrado corazon "
              "michael george nicholas joseph james andrew stephen anthony thomas virgin blessed sacrament rosary guadalupe saviour savior transfiguration resurrection holy cross basilique eglise iglesia".split())
IS_CATHEDRAL = re.compile(r"cath[eé]?dr|kathedr|catedral|cattedral|duomo|minster|katedra|собор|domkirke|kathedraal|\bdom\b", re.I)


def words(s: str) -> set[str]:
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))
    return {w for w in re.findall(r"[^\W\d_]{3,}", s)}


class Matcher:
    """Match on distinctive words only. "St Peter's Cathedral" alone names dozens of buildings, so it matches none."""
    def __init__(self, cathedrals: list[dict]):
        self.rows = {c["id"]: words(c["name"]) - GENERIC for c in cathedrals}
        self.links = {c["id"]: c["sitelinks"] for c in cathedrals}
        self.index = defaultdict(set)
        for i, ws in self.rows.items():
            for w in ws: self.index[w].add(i)

    def match(self, title: str) -> tuple[str | None, float]:
        t = words(title) - GENERIC
        ids = {i for w in t for i in self.index.get(w, ())}
        best = sorted(((len(self.rows[i] & t) / len(self.rows[i]), len(self.rows[i] & t), self.links[i], i) for i in ids), reverse=True)
        if not best or best[0][0] < 0.99: return None, 0.0
        if len(best) > 1 and best[1][:2] == best[0][:2]:   # tie: only accept when one is far better known
            if best[0][2] < 3 * max(best[1][2], 1): return None, 0.5
            return best[0][3], 0.7
        return best[0][3], 1.0


def store(c, f: Found, m: Matcher, flagged: set) -> bool:
    v = assess({f.source: f.licence}, f.text, uploader_flagged=(f.source, f.creator) in flagged)
    cid, score = m.match(f.title)
    status = "rejected" if v.rights == "restricted" else "backlog" if v.publishable and cid else "needs_review"
    r = c.execute("""INSERT INTO candidate (source,source_id,title,creator,page_url,licence_raw,rights,rights_reason,flags,cathedral_id,match_score,status,meta)
      VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
      ON CONFLICT (source,source_id) DO UPDATE SET last_seen=now(), title=EXCLUDED.title, licence_raw=EXCLUDED.licence_raw, rights=EXCLUDED.rights, rights_reason=EXCLUDED.rights_reason,
        flags=EXCLUDED.flags, status=CASE WHEN candidate.status='acquired' THEN 'acquired' ELSE EXCLUDED.status END
      RETURNING (xmax=0) AS fresh""", (f.source, f.source_id, f.title[:300], (f.creator or "")[:200] or None, f.page_url, f.licence, v.rights, v.reason, v.flags, cid, score, status, Jsonb({**f.meta, "kind": f.kind, "files": f.files}))).fetchone()
    return r["fresh"]


def run(sources: list[str]) -> None:
    with connect(autocommit=True) as c:
        m = Matcher(c.execute("SELECT id,name,sitelinks FROM cathedral").fetchall())
        for s in sources:
            rid = c.execute("INSERT INTO discovery_run (source) VALUES (%s) RETURNING id", (s,)).fetchone()["id"]
            seen = new = 0; err = None
            try:
                found = {}
                for f in CONNECTORS[s]():
                    if IS_CATHEDRAL.search(f.title) or f.source == "opentopography": found[f.source_id] = f
                flagged = {(f.source, f.creator) for f in found.values() if MAP_RIP.search(f.text)}
                for f in found.values():
                    seen += 1; new += store(c, f, m, flagged)
            except MissingKey as e: err = f"Needs {e}"
            except Exception as e: err = f"{type(e).__name__}: {e}"[:300]   # one broken source never stops the others
            c.execute("UPDATE discovery_run SET finished_at=now(), seen=%s, new=%s, error=%s WHERE id=%s", (seen, new, err, rid))
            print(f"{s}: {seen} seen, {new} new{'; ' + err if err else ''}", flush=True)

if __name__ == "__main__":
    run(sys.argv[1:] or list(CONNECTORS))
