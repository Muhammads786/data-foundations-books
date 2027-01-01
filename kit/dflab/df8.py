"""Volume 8 (Agile Data Delivery) support for dflab.

Volume 8 needs PostgreSQL and nothing else: no Java, no Spark, no pinned Python packages and
no other volume. ``setup_worklog`` starts a private PostgreSQL cluster (installing the server
with apt first in Google Colab), creates the database ``sbt_worklog``, loads the simulated SBT
work log v1.0 with the same files the book tells readers to load, and stops if any of the
nine checks in ``worklog_v1.0_verify.sql`` fails.

``%%sql`` cells then run through psql with the settings at the top of the toolkit's SQL files,
so a notebook shows what the file shows.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import REPO, _pg_bindir, _run, _say, in_colab, start_postgres

TOOLKIT = REPO / "agile-data-delivery"
WORKLOG = TOOLKIT / "worklog"
DATABASE = "sbt_worklog"
SEED_SHA256 = "73e73c5073a653d8ba21346997cb9a29fe7a31dcfbf04161af1e68dbc1fa55a8"
CHECKS = 9


def ensure_postgres():
    """PostgreSQL server binaries. Installs them with apt in Colab."""
    bindir = _pg_bindir()
    if bindir is not None and (bindir / "initdb").exists():
        return
    if not (in_colab() and os.geteuid() == 0 and shutil.which("apt-get")):
        raise RuntimeError("Install PostgreSQL 14 or later first (see the README).")
    _say("Installing PostgreSQL with apt (about 1 minute) ...")
    env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
    subprocess.run(["apt-get", "-qq", "update"], capture_output=True, env=env)
    _run(["apt-get", "-y", "-qq", "install", "postgresql"], env=env)


def _psql(*args, **kw):
    cmd = [str(_pg_bindir() / "psql"), "-X", "-v", "ON_ERROR_STOP=1", *map(str, args)]
    return subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kw
    )


def load_worklog():
    """Load the schema and the seed, then run the nine checks."""
    seed = WORKLOG / "worklog_v1.0_seed.sql"
    if hashlib.sha256(seed.read_bytes()).hexdigest() != SEED_SHA256:
        raise RuntimeError("The seed file differs from the locked work log v1.0.")
    out = ""
    for name in ("schema", "seed", "verify"):
        r = _psql("-f", WORKLOG / f"worklog_v1.0_{name}.sql")
        if r.returncode:
            raise RuntimeError(f"worklog_v1.0_{name}.sql stopped:\n{r.stdout[-2000:]}")
        out = r.stdout
    block = out.split("== Consistency checks", 1)[1].split("==", 1)[0]
    failures = [int(n) for n in re.findall(r"\|\s*(\d+)\s*$", block, re.M)]
    if len(failures) != CHECKS or any(failures):
        raise RuntimeError(f"The work log failed its checks:\n{block}")


def run_sql(code):
    """Run one cell with psql, using the display settings of the toolkit's SQL files."""
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as f:
        f.write(code)
    try:
        r = _psql("-P", "null=(none)", "-P", "footer=off", "-q", "-f", f.name)
    finally:
        os.unlink(f.name)
    print(r.stdout.replace(f.name + ":", "psql:"), end="")
    if r.returncode:
        raise RuntimeError(f"psql stopped with exit code {r.returncode}")


def _register():
    try:
        ip = get_ipython()  # noqa: F821
    except NameError:
        return
    if ip is not None:
        ip.register_magic_function(
            lambda line, cell: run_sql(cell), magic_kind="cell", magic_name="sql"
        )


def setup_worklog():
    """Prepare the work log for one chapter notebook. Every notebook starts from here."""
    t0 = time.time()
    # A Colab session runs on UTC. Use it everywhere: every query names its own clock.
    os.environ["PGTZ"] = "UTC"
    ensure_postgres()
    parent = Path("/content") if in_colab() else Path(tempfile.gettempdir())
    work = Path(tempfile.mkdtemp(prefix="sbt-worklog-", dir=parent))
    start_postgres(work)
    _run([_pg_bindir() / "createdb", DATABASE])
    os.environ["PGDATABASE"] = DATABASE
    load_worklog()
    os.chdir(TOOLKIT)
    _register()
    version = _psql("-Atc", "show server_version").stdout.split()[0]
    _say(f"PostgreSQL {version} is running, with the database '{DATABASE}'")
    _say("Loaded the SBT work log v1.0 (seed 2026): 640 tickets, 9 of 9 checks passed")
    _say(f"Ready ({time.time() - t0:.0f} s; timings vary by machine)")
