"""Re-open every published export with an independent reader and compare its size with the standard mesh."""
import io, json, os, sys, tempfile, zipfile
import numpy as np
from . import storage
from .db import connect

def dims(v): return np.sort(np.ptp(np.asarray(v), axis=0))

def read(fmt, path, tmp):
    import trimesh
    if fmt in ("glb", "stl", "ply"):
        g = trimesh.load(path, file_type=fmt, process=False, **({"skip_materials": True} if fmt == "glb" else {}))   # shapes only: textures can need gigabytes
        if hasattr(g, "dump"):
            parts = g.dump(); return np.vstack([p.vertices for p in parts]), sum(len(getattr(p, "faces", ())) for p in parts)
        return g.vertices, len(getattr(g, "faces", ()))
    if fmt in ("obj", "gltf"):
        zipfile.ZipFile(path).extractall(tmp); f = next(os.path.join(tmp, x) for x in os.listdir(tmp) if x.endswith("." + fmt))
        g = trimesh.load(f, process=False, skip_materials=True); parts = g.dump() if hasattr(g, "dump") else [g]
        return np.vstack([p.vertices for p in parts]), sum(len(p.faces) for p in parts)
    if fmt == "usdz":
        from pxr import Usd, UsdGeom
        s = Usd.Stage.Open(path); V, n = [], 0
        for p in s.Traverse():
            if p.IsA(UsdGeom.Mesh):
                m = UsdGeom.Mesh(p); M = np.array(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(0)); v = np.array(m.GetPointsAttr().Get()); V.append(np.c_[v, np.ones(len(v))] @ M[:, :3]); n += len(m.GetFaceVertexCountsAttr().Get())
        return np.vstack(V), n
    if fmt in ("fbx", "blend"):
        import bpy
        if fmt == "blend": bpy.ops.wm.open_mainfile(filepath=path)
        else: bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=path)
        V, n = [], 0
        for o in bpy.data.objects:
            if o.type == "MESH":
                v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); M = np.array(o.matrix_world); V.append(np.c_[v.reshape(-1, 3), np.ones(len(v) // 3)] @ M.T[:, :3]); n += len(o.data.polygons)
        return np.vstack(V), n
    if fmt in ("las", "laz"):
        import laspy; l = laspy.read(path); return np.asarray(l.xyz), len(l.points)
    if fmt == "e57":
        import pye57; d = pye57.E57(path).read_scan_raw(0); return np.column_stack([d["cartesianX"], d["cartesianY"], d["cartesianZ"]]), len(d["cartesianX"])

if __name__ == "__main__":
    if len(sys.argv) < 2:   # one process per file keeps memory low
        import subprocess
        with connect() as c: ids = [f"{r['asset_id']}:{r['format']}" for r in c.execute("SELECT asset_id, format FROM asset_file WHERE role='export' ORDER BY 1, 2")]
        done = [subprocess.run([sys.executable, "-m", "oc3d.verify", i], capture_output=True, text=True) for i in ids]
        for i, r in zip(ids, done):
            for l in r.stdout.splitlines():
                if l.startswith(("MISMATCH", "FAILED")): print(l)
            if "exports verified" not in r.stdout: print("CRASHED", i, r.returncode)
        print(sum(int(r.stdout.split(" exports verified")[0].split()[-1]) for r in done if "exports verified" in r.stdout), "exports verified across", len({i.split(":")[0] for i in ids}), "models,", sum(r.returncode != 0 for r in done), "files with problems"); sys.exit(any(r.returncode for r in done))
    bad = ok = 0
    with connect() as c: rows = c.execute("SELECT f.*, a.stats FROM asset_file f JOIN asset a ON a.id=f.asset_id WHERE role='export' AND (asset_id = ANY(%s) OR asset_id || ':' || format = ANY(%s)) ORDER BY asset_id, format", (sys.argv[1:], sys.argv[1:])).fetchall()
    for r in rows:
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, r["filename"]); os.symlink(os.path.join(storage.ROOT, storage.key(r["sha256"])), p)
            try:
                v, n = read(r["format"], p, t); want = np.sort(r["stats"]["size"]); d = dims(v); std = r["stats"]["standard"]; k = std["triangles"] or std["points"]
                good = np.allclose(d, want, rtol=.06 if std["triangles"] else .05)   # simplifying can drop stray specks at the edges
                good = good and (r["format"] in ("ply", "glb") and not std["triangles"] or abs(n - k) <= .01 * k)
                ok += good; bad += not good
                if not good: print("MISMATCH", r["asset_id"], r["format"], d.round(3), want.round(3), n, k)
            except Exception as e: bad += 1; print("FAILED", r["asset_id"], r["format"], type(e).__name__, str(e)[:160])
    print(ok, "exports verified,", bad, "problems"); sys.exit(bool(bad))
