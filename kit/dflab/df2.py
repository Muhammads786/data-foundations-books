"""Volume 2 (Data Engineering) support for dflab.

Volume 2's labs ship as four Part folders (``data-engineering/labs/part1`` to ``part4``),
kept exactly as the author released them (each has its own ``SHA256SUMS``). Each Part's
code runs through the objects the book calls ``lab`` and ``session``:

- ``lab.run(ch)`` runs a chapter's lab file and its checks, ``lab.check(ch)`` reports it;
- ``lab.query(sql)`` and the ``%%sql`` cells run SQL as the restricted learner role;
- ``session.tests(...)`` and ``session.spark()`` run the end-of-Part checks.

The author's Part notebooks rebuild Volume 1 from the foundation archives. Here dflab has
already rebuilt the same Volume 1 end state from this repository's Volume 1 notebooks, so
``prepare`` only creates the learner session and quietly replays the earlier chapters of
Volume 2 (with their checks), as the author's notebooks do.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from . import KIT, REPO

LABS = REPO / "data-engineering" / "labs"
PARTS = {1: range(1, 6), 2: range(6, 13), 3: range(13, 19), 4: range(19, 23)}
SCHEMAS = ["de_ops", "de_landing", "de_staging", "de_serving", "de_quarantine"]
DATABASE = "df_colab_sct_lab"  # the Part labs only run against a df_colab_* database

lab = None
session = None


def part_of(chapter):
    return next(p for p, chs in PARTS.items() if chapter in chs)


def schemas_for(chapter):
    """Part I uses five learner schemas; Part II adds de_dw (as in the author's runner)."""
    return SCHEMAS + (["de_dw"] if part_of(chapter) >= 2 else [])


def verify_part(folder: Path):
    """Check every file of a Part folder against the author's SHA256SUMS."""
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()):
            raise ValueError(f"Unsafe path in {folder}/SHA256SUMS: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{path} differs from the released Part lab files")


def prepare(work: Path, chapter: int, pg_bin: Path, jdbc_jar: Path, log: Path):
    """Create ``session`` and ``lab`` for ``chapter`` and replay the chapters before it."""
    global lab, session
    part = part_of(chapter)
    dirs = {i: LABS / f"part{i}" for i in range(1, part + 1)}
    for folder in dirs.values():
        verify_part(folder)
        if str(folder / "labs") not in sys.path:
            sys.path.insert(0, str(folder / "labs"))
    # Paths the Part runners expect inside the working folder.
    (work / "dataset").symlink_to(work / "data", target_is_directory=True)
    (work / "sct-data-foundations").symlink_to(KIT, target_is_directory=True)

    import packet_runtime as runtime
    from df2_learner import LearnerLab

    if part >= 2:
        from packet2_runner import Packet2, configure_packet1

        runtime = configure_packet1(dirs[1])
    if part >= 3:
        from packet3_runner import Packet3
    if part >= 4:
        from packet4_runner import Packet4

    python = Path(sys.executable)
    env = dict(os.environ)  # PGHOST/PGPORT/PGDATABASE and the learner role's login
    env.update(
        PGOPTIONS="-c timezone=UTC",
        MPLBACKEND="Agg",
        SPARK_LOCAL_IP="127.0.0.1",
        SPARK_DRIVER_MEMORY="2g",
        JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4",
        PYSPARK_PYTHON=str(python),
        PYSPARK_DRIVER_PYTHON=str(python),
        DF_JDBC_JAR=str(jdbc_jar),
        DF_EVIDENCE=str(work / "spark-parity.json"),
    )
    session = runtime.LabSession(work, dirs[1], pg_bin, python, env)
    p2 = Packet2(session, dirs[2], runtime) if part >= 2 else None
    p3 = Packet3(session, dirs[3], runtime) if part >= 3 else None
    p4 = Packet4(session, dirs[4], runtime, p3) if part >= 4 else None
    lab = LearnerLab(part=part, session=session, p2=p2, p3=p3, p4=p4)
    earlier = [c for c in PARTS[part] if c < chapter]
    with log.open("w") as f, contextlib.redirect_stdout(f):
        if part == 2:
            p2.prior_state()
        if part >= 3:
            p2.all()
        if part == 4:
            for ch in PARTS[
                3
            ]:  # the large Chapter 17 profile only writes evidence files
                p3.gates(ch)
        for ch in earlier:
            lab.run(ch)
    return lab, session


def run_sql(code):
    """Run a printed SQL listing with psql as the learner role, as lab.query does."""
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as f:
        f.write(code)
    try:
        r = subprocess.run(
            [str(session.pg_bin / "psql"), "-X", "-v", "ON_ERROR_STOP=1", "-f", f.name],
            env=session.runtime_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    finally:
        os.unlink(f.name)
    print(r.stdout.replace(f.name + ":", "psql:"), end="")
    if r.returncode:
        raise RuntimeError(f"psql stopped with exit code {r.returncode}")


def register(ip):
    def sql(line, cell):
        run_sql(cell)

    ip.register_magic_function(sql, magic_kind="cell", magic_name="sql")
    ip.user_ns.update(lab=lab, session=session)
