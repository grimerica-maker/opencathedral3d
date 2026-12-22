"""Upload each model's files to its own GitHub release. Reads the site snapshot, so it needs no database. Skips files already there with the same size and SHA-256."""
import json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import storage
REPO = os.environ.get("OC3D_REPO", "grimerica-maker/opencathedral3d"); DATA = Path(__file__).parents[2] / "web/data"

def gh(*a, tries=5):
    for n in range(1, tries + 1):
        r = subprocess.run(["gh", *a], capture_output=True, text=True)
        if r.returncode == 0: return r.stdout
        if n == tries or "HTTP 404" in r.stderr or "HTTP 403" in r.stderr: raise RuntimeError(r.stderr.strip()[:300])
        time.sleep(4 * n)

def notes(m, cath):
    where = f"{cath['name']}: {m['part']}."
    return "\n\n".join([where, f"**Credit line:** {m['attribution']}", f"**Licence:** [{m['licence_name']}]({m['licence_url']}). {m['rights_evidence']}", f"**How it was made:** {m['method']}.", m["notes"] or "",
                        "| File | Size | SHA-256 |\n|---|---|---|\n" + "\n".join(f"| {f['name']} | {f['bytes']/1e6:.1f} MB | `{f['sha256']}` |" for f in m["files"])])

def push(m, cath):
    tag = m["id"]; have = {a["name"]: a for p in json.loads(gh("api", "--paginate", "--slurp", f"repos/{REPO}/releases?per_page=100")) for r in p if r["tag_name"] == tag for a in r["assets"]} if m["_exists"] else {}
    todo = [f for f in m["files"] if not (f["name"] in have and have[f["name"]]["state"] == "uploaded" and have[f["name"]].get("digest") == "sha256:" + f["sha256"])]
    with tempfile.TemporaryDirectory() as d:
        body = Path(d) / "notes.md"; body.write_text(notes(m, cath)); title = f"{cath['name']}: {m['part']}"
        gh("release", "edit" if m["_exists"] else "create", tag, "-R", REPO, "--title", title, "--notes-file", str(body), "--latest=false")
        for f in todo:
            p = Path(d) / f["name"]; os.symlink(os.path.abspath(os.path.join(storage.ROOT, storage.key(f["sha256"]))), p); gh("release", "upload", tag, str(p), "-R", REPO, "--clobber")
    return tag, len(todo), sum(f["bytes"] for f in todo)

def main(only):
    models = [m for m in json.load(open(DATA / "models.json")) if not only or m["id"] in only]; cath = {c["id"]: c for c in json.load(open(DATA / "cathedrals.json"))}
    tags = {r["tag_name"] for p in json.loads(gh("api", "--paginate", "--slurp", f"repos/{REPO}/releases?per_page=100")) for r in p}
    for m in models: m["_exists"] = m["id"] in tags
    with ThreadPoolExecutor(4) as ex:
        for tag, n, b in ex.map(lambda m: push(m, cath[m["cathedral_id"]]), models): print(f"{tag}: {n} files, {b/1e6:.0f} MB", flush=True)

if __name__ == "__main__": main(set(sys.argv[1:]))
