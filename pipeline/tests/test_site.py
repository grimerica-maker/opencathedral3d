"""End-to-end checks against a running site. Set OC3D_SITE, e.g. http://localhost:3100"""
import hashlib, os, pytest, requests
S = os.environ.get("OC3D_SITE")
pytestmark = pytest.mark.skipif(not S, reason="OC3D_SITE not set")
get = lambda p, **k: requests.get(S + p, timeout=60, **k)

def test_every_page():
    ids = [m["id"] for m in get("/api/v1/models").json()["items"]]
    for p in ["/", "/models", "/atlas", "/cathedrals", "/cathedrals?q=rouen", "/compare", "/coverage", "/developers", "/cathedrals/Q37222", *[f"/models/{i}" for i in ids], *[f"/compare?a={i}" for i in ids]]:
        assert get(p).status_code == 200, p

def test_missing_things_are_404():
    for p in ["/models/nope", "/cathedrals/Q0", "/api/v1/models/nope", "/api/v1/cathedrals/Q0", "/files/" + "0" * 64 + "/x.glb", "/files/..%2f..%2fetc/passwd"]:
        assert get(p).status_code == 404, p

def test_registry_search():
    r = get("/api/v1/cathedrals?q=uzes").json(); assert any(c["name"] == "Uzès Cathedral" for c in r["items"])
    assert all(c["country"] == "GE" for c in get("/api/v1/cathedrals?country=ge").json()["items"])
    b = get("/api/v1/cathedrals?bbox=44,41,46,43&limit=500").json(); assert b["total"] and all(44 <= c["lon"] <= 46 for c in b["items"])
    assert get("/api/v1/cathedrals?bbox=1,2").status_code == 400
    g = get("/api/v1/cathedrals?country=GE&format=geojson").json(); assert g["type"] == "FeatureCollection" and len(g["features"]) > 5

def test_only_open_licences_are_published():
    for m in get("/api/v1/models").json()["items"]:
        assert m["rights"] in ("cc_by", "cc_by_sa", "cc0", "public_domain") and m["creator"] in m["attribution"] and m["licence_url"].startswith("https://creativecommons.org/")
        assert m["original_url"] and m["rights_evidence"]

def test_files_match_their_checksums():
    for m in get("/api/v1/models").json()["items"]:
        for f in m["files"]:
            if f["role"] in ("lod2", "thumbnail"):
                b = get("/" + f["url"].split("/", 3)[3]).content; assert hashlib.sha256(b).hexdigest() == f["sha256"] and len(b) == f["bytes"]

def test_ranges_and_download_name():
    f = next(f for f in get("/api/v1/models/bagrati").json()["files"] if f["role"] == "lod2"); u = "/" + f["url"].split("/", 3)[3]
    r = get(u, headers={"Range": "bytes=0-3"}); assert r.status_code == 206 and r.content == b"glTF"
    assert get(u, headers={"Range": "bytes=-4"}).content == get(u).content[-4:]

def test_downloads_point_at_the_files_branch():
    n = 0
    for m in get("/api/v1/models").json()["items"]:
        assert not [f for f in m["files"] if f["role"] == "original"] and m["original"]["page"].startswith("https://")
        for f in m["files"]:
            if f["role"] == "export":
                r = get("/" + f["url"].split("/", 3)[3], allow_redirects=False); n += 1
                assert r.status_code == 302 and r.headers["location"] == f"https://raw.githubusercontent.com/grimerica-maker/opencathedral3d/files/{m['id']}/{f['name']}" and f["bytes"] <= 95e6
    assert n > 60

def test_bulk_script(tmp_path):
    t = get("/api/v1/manifest?format=glb&as=sh").text; assert t.count("curl ") == get("/api/v1/manifest?format=glb").json()["total"] >= 60 and "ATTRIBUTION" in t
    (tmp_path / "s.sh").write_text(t); assert os.system(f"sh -n {tmp_path}/s.sh") == 0
    assert get("/api/v1/manifest?format=web").json()["total"] == len(get("/api/v1/models").json()["items"])
