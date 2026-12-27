"""Volume 3 (Data Analytics & BI) support for dflab.

After Volume 1's replay (run as the database administrator) this module:

1. loads the DF3 add-on (``bi_ref.store_monthly_targets``, DF3-ADDON 1.0.1) and checks
   it against ``curated.daily_sales``, as the book's front matter says;
2. creates the practice role ``df3_lab`` the book's chapters run as: it can read the
   Volume 1 schemas and ``bi_ref`` and create its own ``bi_*`` schemas;
3. for Chapter 14 and later, runs ``labs/ch14-setup.sql`` as the practice database
   owner (the book asks the owner to run it once before Chapter 14);
4. for Chapter 15 and later, runs ``labs/ch15-setup.sql`` (the owner listing printed
   in the chapter) and sets lab passwords for the two store-reader logins it creates;
5. for Chapter 17 and later, runs ``labs/ch17-setup.sql`` (the ``bi_ops`` schema and
   the monitor inputs) and for Chapter 19 and later ``labs/ch19-setup.sql`` (read-only
   ``raw.products``), both owner-only steps the book asks for before those chapters.

From then on the notebook connects as ``df3_lab``. ``login(role)`` switches the
notebook's connection settings to another practice login, for the Chapter 15 cell the
book runs "in a fresh Python kernel" as ``df3_store_s002``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from . import REPO

BOOK = REPO / "data-analytics-bi"
ROLE, PASSWORD = "df3_lab", "lab"
READERS = ("df3_store_s002", "df3_store_unassigned")
SHARED = ("raw", "clean", "curated", "dw", "dq", "governance", "analysis", "bi_ref")


def _owner_sql(cur, path: Path):
    cur.execute(path.read_text(encoding="utf-8"))


def prepare(work: Path, chapter: int, db: str):
    """Add-on, practice roles and owner set-up steps for ``chapter``; as the owner."""
    import psycopg2
    from psycopg2 import sql

    subprocess.run(
        [
            sys.executable,
            str(BOOK / "addons" / "df3" / "generate_targets.py"),
            "--data",
            str(work / "data" / "small"),
            "--out",
            str(work / "scratch" / "df3-targets"),
            "--verify-curated",
            "--load-pg",
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=work,
    )
    conn = psycopg2.connect()
    conn.autocommit = True
    with conn.cursor() as cur:
        role = sql.Identifier(ROLE)
        cur.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS "
                "PASSWORD %s"
            ).format(role),
            (PASSWORD,),
        )
        cur.execute(
            sql.SQL("GRANT CONNECT, CREATE, TEMPORARY ON DATABASE {} TO {}").format(
                sql.Identifier(db), role
            )
        )
        cur.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)", (list(SHARED),)
        )
        for (schema,) in cur.fetchall():
            ident = sql.Identifier(schema)
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(ident, role))
            cur.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(
                    ident, role
                )
            )
        if chapter >= 14:
            _owner_sql(cur, BOOK / "labs" / "ch14-setup.sql")
        if chapter >= 15:
            _owner_sql(cur, BOOK / "labs" / "ch15-setup.sql")
            for reader in READERS:
                cur.execute(
                    sql.SQL("ALTER ROLE {} PASSWORD %s").format(sql.Identifier(reader)),
                    (PASSWORD,),
                )
        for n in (17, 19):
            if chapter >= n:
                _owner_sql(cur, BOOK / "labs" / f"ch{n}-setup.sql")
    conn.close()
    os.environ.update(PGUSER=ROLE, PGPASSWORD=PASSWORD)


def login(role: str):
    """Use another practice login for the rest of the notebook (before sct_lab loads)."""
    if role not in (ROLE, *READERS):
        raise ValueError(f"Not a Volume 3 practice login: {role}")
    if "sct_lab" in sys.modules:
        raise RuntimeError("sct_lab is already loaded; restart the kernel first")
    os.environ.update(PGUSER=role, PGPASSWORD=PASSWORD)
    print(f"Connected as {role} for the next cells.")
