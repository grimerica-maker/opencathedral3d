"""Content-addressable storage. Local folder by default; any S3-compatible bucket when OC3D_S3_BUCKET is set."""
import hashlib, os, shutil
from functools import lru_cache

ROOT = os.environ.get("OC3D_BLOBS", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/blobs")))
TYPES = dict(glb="model/gltf-binary", webp="image/webp", zip="application/zip", usdz="model/vnd.usdz+zip", stl="model/stl", ply="application/octet-stream")

def sha256(path: str) -> str:
    with open(path, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()

def key(sha: str) -> str: return f"{sha[:2]}/{sha}"

@lru_cache
def _s3():
    import boto3
    return boto3.client("s3", endpoint_url=os.environ.get("OC3D_S3_ENDPOINT"))

def put(path: str) -> tuple[str, int, str]:
    sha, size, mt = sha256(path), os.path.getsize(path), TYPES.get(path.rsplit(".", 1)[-1].lower(), "application/octet-stream")
    if b := os.environ.get("OC3D_S3_BUCKET"):
        try: _s3().head_object(Bucket=b, Key=key(sha))
        except Exception: _s3().upload_file(path, b, key(sha), ExtraArgs={"ContentType": mt, "CacheControl": "public,max-age=31536000,immutable"})
    else:
        dst = os.path.join(ROOT, key(sha))
        if not os.path.exists(dst): os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(path, dst + ".part"); os.replace(dst + ".part", dst)
    return sha, size, mt
