import os
import psycopg
from psycopg.rows import dict_row

DSN = os.environ.get("DATABASE_URL", "host=/tmp port=5433 user=oc3d dbname=opencathedral3d")

def connect(**kw):
    return psycopg.connect(DSN, row_factory=dict_row, **kw)
