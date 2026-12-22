"""Write the repository's "files" branch: one folder per model with the hosted files and a credit note. Pushes in small commits, because a single push of gigabytes is refused."""
import json, os, shutil, subprocess, sys
from pathlib import Path
from . import storage
DATA = Path(__file__).parents[2] / "web/data"; REMOTE = os.environ.get("OC3D_REMOTE", "https://github.com/grimerica-maker/opencathedral3d")

def main(work, chunk=300e6):
    cfg = json.load(open(DATA / "release.json")); models = json.load(open(DATA / "models.json")); work = Path(work); git = lambda *a: subprocess.run(["git", "-C", str(work), *a], check=True, capture_output=True, text=True).stdout
    if not (work / ".git").exists():
        work.mkdir(parents=True, exist_ok=True); git("init", "-q", "-b", "files"); git("remote", "add", "origin", REMOTE); git("config", "user.name", "Darren Grimes"); git("config", "user.email", "grimerica-maker@users.noreply.github.com"); git("config", "core.compression", "0"); git("config", "gc.auto", "0")
    keep = lambda f: f["role"].startswith(("lod", "thumb")) or (f["role"] == "export" and f["format"] in cfg["formats"] and f["bytes"] <= cfg["max_bytes"])
    size = 0
    def push(msg):
        nonlocal size
        git("add", "-A")
        if git("status", "--porcelain"): git("commit", "-qm", msg); git("push", "-q", "-u", "origin", "files"); print(msg, round(size / 1e6), "MB", flush=True)
        size = 0
    for d in work.iterdir():
        if d.is_dir() and d.name != ".git" and d.name not in {m["id"] for m in models}: shutil.rmtree(d)
    (work / "README.md").write_text("# OpenCathedral3D model files\n\nOne folder per model. Each has a `CREDIT.txt` with the credit line and licence you need to keep.\n")
    for m in models:
        d = work / m["id"]; d.mkdir(exist_ok=True); want = {f["name"]: f for f in m["files"] if keep(f)}
        for p in d.iterdir():
            if p.name not in want: p.unlink()
        for n, f in want.items():
            src = os.path.join(storage.ROOT, storage.key(f["sha256"])); p = d / n
            if not p.exists() or p.stat().st_size != f["bytes"] or storage.sha256(str(p)) != f["sha256"]: shutil.copyfile(src, p); size += f["bytes"]
        (d / "CREDIT.txt").write_text(f"{m['attribution']}\nLicence: {m['licence_name']}, {m['licence_url']}\nSource: {m['original_url']}\n")
        if size > chunk: push(f"Files up to {m['id']}")
    push("Files up to date")

if __name__ == "__main__": main(sys.argv[1])
