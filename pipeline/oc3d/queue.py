"""Postgres-backed queue. Start as many workers as you like, on as many machines as you like."""
import sys, time, traceback
from psycopg.types.json import Jsonb
from .db import connect

CLAIM = """UPDATE job SET state='running', locked_at=now(), attempts=attempts+1 WHERE id=(
  SELECT id FROM job WHERE (state='queued' AND run_after<=now()) OR (state='running' AND locked_at<now()-interval '1 hour')
  ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *"""

def enqueue(kind: str, payload: dict) -> None:
    with connect() as c:
        c.execute("INSERT INTO job (kind,payload) VALUES (%s,%s) ON CONFLICT (kind,payload) DO UPDATE SET state='queued', attempts=0, error=NULL, run_after=now()", (kind, Jsonb(payload)))

def handle(kind: str, p: dict):
    if kind == "process":
        from .process import process; return process(p["asset"])
    if kind == "discover":
        from .discover import run; return run([p["source"]])
    raise ValueError(kind)

def work(drain: bool) -> None:
    while True:
        with connect() as c: j = c.execute(CLAIM).fetchone()
        if not j:
            if drain: return
            time.sleep(5); continue
        try: print(handle(j["kind"], j["payload"]), flush=True); q = ("done", None)
        except Exception as e:
            traceback.print_exc(); q = ("failed" if j["attempts"] >= 3 else "queued", f"{type(e).__name__}: {e}"[:500])
        with connect() as c: c.execute("UPDATE job SET state=%s, error=%s, run_after=now()+(attempts*interval '1 minute') WHERE id=%s", (*q, j["id"]))

if __name__ == "__main__":
    if sys.argv[1] == "enqueue-assets":
        from .process import catalog
        for a in (sys.argv[2:] or catalog()): enqueue("process", {"asset": a})
    else: work("--drain" in sys.argv)
