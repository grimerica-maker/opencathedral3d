"""One module-level function per source. Each yields Found records; none of them downloads or publishes anything."""
from __future__ import annotations
import os, re, time
from dataclasses import dataclass, field
from html import unescape
from typing import Callable, Iterator
import requests

UA = "OpenCathedral3D/0.1 (open heritage catalogue; contact via project repository)"
WORDS = ["cathedral", "cathédrale", "catedral", "kathedrale", "cattedrale", "duomo", "katedra", "собор", "catedrala", "kathedraal", "domkirke"]
MODEL_EXT = re.compile(r"\.(glb|gltf|obj|stl|ply|fbx|usdz?|e57|la[sz]|blend|splat|spz)$", re.I)


@dataclass
class Found:
    source: str; source_id: str; title: str; page_url: str
    licence: str | None = None
    creator: str | None = None
    text: str = ""                      # everything the rights engine should read
    kind: str = "model"                 # model | image | drawing | dataset | text
    files: list[dict] = field(default_factory=list)
    meta: dict = field(default_factory=dict)


class MissingKey(RuntimeError):
    pass


def get(url: str, params=None, headers=None, tries=4) -> dict:
    for n in range(tries):
        r = requests.get(url, params=params, headers={"User-Agent": UA, **(headers or {})}, timeout=60)
        if r.status_code in (429, 500, 502, 503, 504) and n + 1 < tries:
            time.sleep(min(60, float(r.headers.get("Retry-After") or 2 ** (n + 1)))); continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("unreachable")


def plain(h: str | None) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def sketchfab(limit=2000) -> Iterator[Found]:
    seen = 0
    for lic in ("cc0", "by", "by-sa"):
        for w in WORDS:
            url, params = "https://api.sketchfab.com/v3/search", dict(type="models", q=w, downloadable="true", license=lic, count=24)
            while url and seen < limit:
                d = get(url, params); params = None
                for m in d.get("results", []):
                    seen += 1
                    tags = [t.get("slug") or t.get("name", "") for t in m.get("tags") or []]
                    yield Found("sketchfab", m["uid"], m["name"], m["viewerUrl"], (m.get("license") or {}).get("label") or lic, (m.get("user") or {}).get("displayName"),
                                " ".join([m["name"], m.get("description") or "", *tags]), meta=dict(faces=m.get("faceCount"), tags=tags, published=m.get("publishedAt")))
                url = d.get("next")


def zenodo() -> Iterator[Found]:
    for w in WORDS:
        for page in range(1, 9):
            d = get("https://zenodo.org/api/records", dict(q=f'(title:("{w}") OR description:("{w}"))', size=25, page=page))
            hits = d["hits"]["hits"]
            for h in hits:
                m = h["metadata"]; files = [dict(name=f["key"], bytes=f["size"], checksum=f.get("checksum"), url=f"https://zenodo.org/api/records/{h['id']}/files/{f['key']}/content") for f in h.get("files") or [] if MODEL_EXT.search(f["key"])]
                if files and m.get("access_right", "open") == "open":
                    yield Found("zenodo", str(h["id"]), m["title"], f"https://zenodo.org/records/{h['id']}", (m.get("license") or {}).get("id"),
                                "; ".join(c["name"] for c in m.get("creators") or []), f"{m['title']} {plain(m.get('description'))}", files=files, meta=dict(doi=h.get("doi")))
            if len(hits) < 25: break


def commons() -> Iterator[Found]:
    """3D files, floor plans and elevations. Each file's own licence is read, never the category's."""
    api = "https://commons.wikimedia.org/w/api.php"
    searches = [("model", f"{w} filemime:application/sla") for w in WORDS] + [("drawing", f'intitle:"{t}" {w}') for w in WORDS[:5] for t in ("floor plan", "elevation", "section", "grundriss", "plan")]
    for kind, q in searches:
        cont: dict = {}
        for _ in range(6):
            d = get(api, dict(action="query", format="json", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=50, prop="imageinfo", iiprop="url|size|sha1|mime|extmetadata", **cont))
            for p in (d.get("query") or {}).get("pages", {}).values():
                i = p["imageinfo"][0]; x = i.get("extmetadata") or {}; v = lambda k: plain((x.get(k) or {}).get("value"))
                yield Found("commons", p["title"], p["title"].removeprefix("File:"), i["descriptionurl"], v("LicenseUrl") or v("LicenseShortName") or None, v("Artist") or None,
                            f"{p['title']} {v('ImageDescription')} {v('Credit')}", kind=kind, files=[dict(name=p["title"][5:], bytes=i["size"], checksum="sha1:" + i["sha1"], url=i["url"])])
            cont = d.get("continue") or {}
            if not cont: break


def internet_archive(rows=500) -> Iterator[Found]:
    for kind, q in (("image", "title:(cathedral OR cathedrale OR catedral OR kathedrale) AND mediatype:image"),
                    ("text", "title:(cathedral) AND mediatype:texts AND date:[1500-01-01 TO 1928-12-31]")):
        d = get("https://archive.org/advancedsearch.php", {"q": q, "fl[]": ["identifier", "title", "creator", "licenseurl", "date", "possible-copyright-status", "collection"], "rows": rows, "output": "json"})
        for x in d["response"]["docs"]:
            one = lambda k: (x[k][0] if isinstance(x.get(k), list) else x.get(k))
            pcs = one("possible-copyright-status")
            lic = one("licenseurl") or ("Public domain (NOT_IN_COPYRIGHT, stated by the holding library)" if pcs == "NOT_IN_COPYRIGHT" else None)
            yield Found("internet_archive", x["identifier"], str(one("title")), f"https://archive.org/details/{x['identifier']}", lic, str(one("creator") or "") or None, str(one("title")), kind=kind, meta=dict(date=one("date")))


def github() -> Iterator[Found]:
    head = {"Accept": "application/vnd.github+json"}
    if os.environ.get("OC3D_GITHUB_TOKEN"): head["Authorization"] = "Bearer " + os.environ["OC3D_GITHUB_TOKEN"]
    for q in ("cathedral 3d model", "cathedral photogrammetry", "cathedral blender", "cathedral reconstruction", "church photogrammetry", "basilica 3d model"):
        for r in get("https://api.github.com/search/repositories", dict(q=q, per_page=50), head)["items"]:
            spdx = (r.get("license") or {}).get("spdx_id")
            yield Found("github", r["full_name"], r["name"].replace("-", " ").replace("_", " "), r["html_url"], None if spdx == "NOASSERTION" else spdx, r["owner"]["login"], f"{r['name']} {r.get('description') or ''}", kind="dataset", meta=dict(kb=r["size"], description=r.get("description")))
        time.sleep(6.5)  # unauthenticated search allows 10 requests a minute


def datacite() -> Iterator[Found]:
    """Open Heritage 3D / CyArk (DOI prefix 10.26301) and any university repository that registers DOIs."""
    for params in (dict(prefix="10.26301", query="cathedral OR church OR basilica"), dict(query="titles.title:(cathedral OR cathedrale OR catedral OR kathedrale) AND types.resourceTypeGeneral:(Model OR Dataset)")):
        url, p = "https://api.datacite.org/dois", {**params, "page[size]": 100, "page[cursor]": 1}
        for _ in range(10):
            d = get(url, p); p = None
            for x in d.get("data", []):
                a = x["attributes"]; r = (a.get("rightsList") or [{}])[0]
                yield Found("datacite", a["doi"], (a.get("titles") or [{}])[0].get("title", a["doi"]), "https://doi.org/" + a["doi"], r.get("rightsUri") or r.get("rights"), "; ".join(c.get("name", "") for c in (a.get("creators") or [])[:4]),
                            " ".join(t.get("description", "") for t in a.get("descriptions") or [])[:4000], kind="dataset", meta=dict(publisher=a.get("publisher"), year=a.get("publicationYear")))
            url = (d.get("links") or {}).get("next")
            if not url: break


def europeana() -> Iterator[Found]:
    key = os.environ.get("EUROPEANA_API_KEY")
    if not key: raise MissingKey("EUROPEANA_API_KEY")
    for t, kind in (("3D", "model"), ("IMAGE", "image")):
        cursor = "*"
        for _ in range(20):
            d = get("https://api.europeana.eu/record/v2/search.json", dict(wskey=key, query="cathedral OR cathédrale OR kathedrale OR catedral", qf=f"TYPE:{t}", reusability="open", rows=100, cursor=cursor, profile="rich"))
            for x in d.get("items", []):
                yield Found("europeana", x["id"], (x.get("title") or ["Untitled"])[0], f"https://www.europeana.eu/item{x['id']}", (x.get("rights") or [None])[0], "; ".join(x.get("dcCreator") or []), " ".join(x.get("dcDescription") or [])[:2000], kind=kind, meta=dict(provider=x.get("dataProvider")))
            cursor = d.get("nextCursor")
            if not cursor: break


def opentopography() -> Iterator[Found]:
    """LiDAR surveys whose footprint is worth checking against the registry. Coverage is matched later in PostGIS."""
    d = get("https://portal.opentopography.org/API/otCatalog", dict(productFormat="PointCloud", minx=-180, miny=-90, maxx=180, maxy=90, detail="true", outputFormat="json", include_federated="true"))
    for x in d.get("Datasets", []):
        ds = x.get("Dataset", x); i = str((ds.get("identifier") or {}).get("value") or ds.get("alternateName"))
        yield Found("opentopography", i, ds.get("name", i), ds.get("url", "https://opentopography.org"), ds.get("license"), None, plain(ds.get("description"))[:2000], kind="dataset", meta=dict(footprint=(ds.get("spatialCoverage") or {}).get("geo")))


CONNECTORS: dict[str, Callable[[], Iterator[Found]]] = dict(sketchfab=sketchfab, zenodo=zenodo, commons=commons, internet_archive=internet_archive, github=github, datacite=datacite, europeana=europeana, opentopography=opentopography)
