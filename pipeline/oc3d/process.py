"""Take one catalogued asset from original file to published derivatives."""
from __future__ import annotations
import hashlib, json, math, os, subprocess, sys, tempfile
from datetime import date
from psycopg.types.json import Jsonb
from . import storage
from .db import connect
from .rights import assess

HERE = os.path.dirname(__file__); BASE = os.path.abspath(os.path.join(HERE, "../.."))
RANK = ["awaiting", "historical_only", "approximate_reconstruction", "image_reconstruction", "architectural_model", "partial_scan", "complete_scan"]
CHECKSUMS = {}; COUNTS = {}

def catalog() -> dict: return {a["id"]: a for a in json.load(open(f"{BASE}/catalog/assets.json"))}

def quality(a: dict, rep: dict) -> dict:
    """Four published parts, 100 points. Describes the file, not how accurate it is: no model here is checked against a survey."""
    s = rep["source"]; n = s["triangles"] or s["points"] / 2
    detail = round(max(0, min(40, 40 * (math.log10(max(n, 1)) - 4) / 2.5)))         # 10k = 0, about 3.2M = 40
    colour = 20 if s["textures"] or s["points"] else 0
    whole = a["part"].lower().startswith(("whole", "interior:"))
    extent = 30 if whole else 18 if "tower" in a["part"].lower() or a["part"] in ("West façade", "Façade", "West portals") or a.get("walk") else 10
    record = 10 if a["method_stated"] else 0
    return dict(score=detail + colour + extent + record, detail=detail, colour=colour, extent=extent, record=record)

def scan_to_glb(src: str, out: str) -> str:
    """LAS, LAZ or PLY point cloud to GLB. Survey scans are Z up and GLB is Y up; units are untouched."""
    import numpy as np, trimesh
    if src.endswith(".zip"):   # several E57 sections that share one coordinate system
        import pye57, zipfile
        P, C, total = [], [], 0
        with tempfile.TemporaryDirectory(dir=os.path.dirname(out)) as d, zipfile.ZipFile(src) as z:
            names = sorted(n for n in z.namelist() if n.endswith(".e57"))
            for n in names:
                f = pye57.E57(z.extract(n, d))
                for i in range(f.scan_count):
                    r = f.read_scan(i, colors=True, ignore_missing_fields=True); p = np.column_stack([r["cartesianX"], r["cartesianY"], r["cartesianZ"]]); c = np.column_stack([r["colorRed"], r["colorGreen"], r["colorBlue"]]); total += len(p)
                    k = np.random.default_rng(i).random(len(p)) < 9e6 / (len(names) * f.scan_count * len(p)); P.append(p[k]); C.append(c[k].astype(np.uint8))   # an even share of 9 million points each
                del f; os.remove(f"{d}/{n}")
        P, C = np.vstack(P), np.vstack(C); COUNTS[src] = total
    elif src.endswith(".ply"):
        g = trimesh.load(src, process=False); P = np.asarray(g.vertices); C = np.asarray(g.colors)[:, :3]
    else:
        import laspy
        l = laspy.read(src); P = np.asarray(l.xyz); C = np.stack([l.red, l.green, l.blue], 1); C = (C / 257 if C.max() > 255 else C)
        lo, hi = np.percentile(P, [0.02, 99.98], axis=0); k = ((P > lo - 3) & (P < hi + 3)).all(1); P, C = P[k], C[k]   # stray returns far from everything else
    P = P - np.floor(P.min(0)); order = np.random.default_rng(1).permutation(len(P)); P, C = P[order], C[order].astype(np.uint8)
    trimesh.Scene(trimesh.PointCloud(np.column_stack([P[:, 0], P[:, 2], -P[:, 1]]).astype(np.float32), colors=np.column_stack([C, np.full(len(C), 255, np.uint8)]))).export(out)
    return out

def process(aid: str) -> str:
    a = catalog()[aid]; src = f"{BASE}/originals/{a['file']}"
    lic = a.get("licence") or ["CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/", "cc_by", "CC Attribution"]
    zen, ads, day = a.get("zenodo"), a.get("ads"), "21 December 2026"
    v = assess({"ads": lic[3]} if ads else {**({"zenodo": lic[0]} if zen else {}), "sketchfab": lic[3]}, a["method"])
    if not v.publishable or v.rights != lic[2]: raise PermissionError(f"Rights check failed: {v}")
    want = CHECKSUMS.get(a["file"]) or json.load(open(f"{BASE}/catalog/checksums.json"))[a["file"]]
    with open(src, "rb") as f: got = hashlib.file_digest(f, "md5").hexdigest()
    if got != want: raise ValueError("Checksum doesn't match the recorded one")
    uid = a["file"][:-4]; page = ads["url"] if ads else f"https://sketchfab.com/3d-models/{uid}"
    origin = ("Archaeology Data Service", ads["url"], page, ads["doi"], f"Archaeology Data Service collection page: {lic[3]}. Read on {day}.") if ads else ("Zenodo", f"https://zenodo.org/records/{zen}", page, f"10.5281/zenodo.{zen}", f"Zenodo record: {lic[0]}. Original Sketchfab page: {lic[3]}. Both read on {day}.") if zen else ("Sketchfab", page, page, None, f"Creator's own Sketchfab page: {lic[3]}. Read on {day}.")
    with tempfile.TemporaryDirectory(dir=os.environ.get("OC3D_TMP")) as t:
        ext = src.rsplit(".", 1)[-1].lower(); glb = src if ext == "glb" else scan_to_glb(src, f"{t}/in.glb")
        subprocess.run(["node", "--max-old-space-size=5500", f"{BASE}/pipeline/mesh/optimize.mjs", glb, t, *([",".join(map(str, a["up"]))] if a.get("up") else [])], check=True, stdout=subprocess.DEVNULL, env={**os.environ, **({} if ext == "glb" else {"OC3D_SCAN": "1"})})
        rep = json.load(open(f"{t}/report.json"))
        if ext != "glb": rep["source"]["generator"] = "E57 scan" if ext == "zip" else f"{ext.upper()} scan"
        if src in COUNTS: rep["source"]["points"] = COUNTS[src]
        subprocess.run([sys.executable, "-m", "oc3d.convert", f"{t}/standard.glb", f"{t}/x", aid], check=True, stdout=subprocess.DEVNULL, cwd=f"{BASE}/pipeline")
        json.dump([dict(file=f"{t}/lod0.glb", out=f"{t}/thumb.webp", cam=a["cam"])], open(f"{t}/jobs.json", "w"))
        if a.get("thumb") == "inside":   # rooms whose outer shell says nothing: picture them from the walking viewpoint
            w = a["walk"]; json.dump([dict(file=f"{t}/lod0.glb", out=f"{t}/in", shots=[[w["eye"], w["az"], w["pitch"], 66, .0012]])], open(f"{t}/jobs.json", "w"))
            subprocess.run(["node", f"{BASE}/pipeline/mesh/walk.mjs", f"{t}/jobs.json"], check=True); from PIL import Image; Image.open(f"{t}/in_0.jpg").convert("RGB").resize((1200, 900)).save(f"{t}/thumb.webp", quality=84)
        else: subprocess.run(["node", f"{BASE}/pipeline/mesh/thumb.mjs", f"{t}/jobs.json"], check=True)
        files = [("original", ext, src, f"{aid}_original.{ext}", rep["source"])] + [(l, "glb", f"{t}/{l}.glb", f"{aid}_{l}.glb", rep[l]) for l in ("lod0", "lod1", "lod2")]
        files += [("thumbnail", "webp", f"{t}/thumb.webp", f"{aid}.webp", {}), ("export", "glb", f"{t}/standard.glb", f"{aid}.glb", rep["standard"])]
        files += [("export", k, p, os.path.basename(p), rep["standard"]) for k, p in json.load(open(f"{t}/x/exports.json")).items()]
        put = [(role, fmt, name, storage.put(p), d) for role, fmt, p, name, d in files]
    with connect() as c:
        c.execute("DELETE FROM asset WHERE id=%s", (aid,))
        c.execute("""INSERT INTO asset (id,cathedral_id,title,part,view,coverage,geometry_basis,method,method_stated,creator,creator_url,rights,licence_name,licence_url,source,source_url,original_url,doi,rights_checked_at,rights_evidence,scale_verified,stats,quality,notes)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (aid, a["cathedral"], a["title"], a["part"], a["view"], a["coverage"], a["basis"], a["method"], a["method_stated"], a["creator"], None, v.rights, lic[0], lic[1], origin[0], origin[1], origin[2], origin[3], date(2026, 12, 21), origin[4], bool(a.get("metres")), Jsonb(rep), Jsonb(quality(a, rep)), a.get("notes")))
        for role, fmt, name, (sha, size, mt), d in put:
            c.execute("INSERT INTO blob VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (sha, size, mt))
            c.execute("INSERT INTO asset_file VALUES (%s,%s,%s,%s,%s,%s)", (aid, role, fmt, name, sha, Jsonb(d)))
        best = max((r["coverage"] for r in c.execute("SELECT coverage FROM asset WHERE cathedral_id=%s", (a["cathedral"],))), key=RANK.index)
        c.execute("UPDATE cathedral SET coverage=%s WHERE id=%s", (best, a["cathedral"]))
    return f"{aid}: {rep['source']['triangles'] or rep['source']['points']:,} -> {len(put)} files, {sum(p[3][1] for p in put)/1e6:.0f} MB"
