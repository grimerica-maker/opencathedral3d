"""Convert standard.glb into exchange formats. Runs as its own process: python -m oc3d.convert <standard.glb> <outdir> <basename>"""
import json, os, shutil, sys, zipfile
import numpy as np


def zipped(folder: str, target: str) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(os.listdir(folder)): z.write(os.path.join(folder, f), f)
    shutil.rmtree(folder)


def points(src: str, out: str, base: str) -> dict:
    import laspy, pye57, trimesh
    raw = src.replace("standard.glb", "scan.glb"); g = trimesh.load(raw if os.path.exists(raw) else src, process=False); P, C = [], []
    for x in (g.dump() if hasattr(g, "dump") else [g]):
        P.append(np.asarray(x.vertices)); c = np.asarray(x.colors)[:, :3] if x.colors is not None and len(x.colors) else np.full((len(x.vertices), 3), 200, np.uint8); C.append(c.astype(np.uint8))
    P, C = np.vstack(P), np.vstack(C)
    Z = np.column_stack([P[:, 0], -P[:, 2], P[:, 1]])     # survey formats are Z up
    f = {k: os.path.join(out, f"{base}.{k}") for k in ("ply", "las", "laz", "e57")}
    trimesh.PointCloud(Z, colors=C).export(f["ply"])
    h = laspy.LasHeader(point_format=7, version="1.4"); h.scales = [1e-4] * 3; h.offsets = Z.min(0)
    l = laspy.LasData(h); l.x, l.y, l.z = Z.T; l.red, l.green, l.blue = (C.astype(np.uint16) * 257).T
    l.write(f["las"]); l.write(f["laz"])
    e = pye57.E57(f["e57"], mode="w"); e.write_scan_raw({"cartesianX": Z[:, 0], "cartesianY": Z[:, 1], "cartesianZ": Z[:, 2], "colorRed": C[:, 0], "colorGreen": C[:, 1], "colorBlue": C[:, 2]}); e.close()
    return f


def meshes(src: str, out: str, base: str) -> dict:
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    f = {k: os.path.join(out, f"{base}.{k}") for k in ("fbx", "usdz", "usd", "stl", "ply", "blend")}
    bpy.ops.export_scene.fbx(filepath=f["fbx"], path_mode="COPY", embed_textures=True, object_types={"MESH", "EMPTY"}, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_UNITS")
    bpy.ops.wm.usd_export(filepath=f["usdz"], export_materials=True)
    d = os.path.join(out, "usd"); os.makedirs(d); bpy.ops.wm.usd_export(filepath=os.path.join(d, base + ".usdc"), export_materials=True)
    os.remove(f.pop("usd")) if os.path.exists(f["usd"]) else f.pop("usd")
    if os.path.isdir(os.path.join(d, "textures")):
        for t in os.listdir(os.path.join(d, "textures")): os.renames(os.path.join(d, "textures", t), os.path.join(d, "tex_" + t))
    shutil.rmtree(d)                                       # USDZ already carries the USD layer and its textures
    bpy.ops.wm.stl_export(filepath=f["stl"]); bpy.ops.wm.ply_export(filepath=f["ply"], export_colors="NONE")
    d = os.path.join(out, "obj"); os.makedirs(d); bpy.ops.wm.obj_export(filepath=os.path.join(d, base + ".obj"), path_mode="COPY", export_materials=True)
    f["obj"] = os.path.join(out, base + "_obj.zip"); zipped(d, f["obj"])
    d = os.path.join(out, "gltf"); os.makedirs(d); bpy.ops.export_scene.gltf(filepath=os.path.join(d, base + ".gltf"), export_format="GLTF_SEPARATE")
    f["gltf"] = os.path.join(out, base + "_gltf.zip"); zipped(d, f["gltf"])
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=f["blend"], compress=True)
    return f


if __name__ == "__main__":
    src, out, base = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
    kind = json.load(open(os.path.join(os.path.dirname(src), "report.json")))["source"]
    r = points(src, out, base) if kind["triangles"] == 0 else meshes(src, out, base)
    json.dump(r, open(os.path.join(out, "exports.json"), "w"))
