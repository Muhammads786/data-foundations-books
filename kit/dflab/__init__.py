"""dflab: builds the lab environment for one chapter notebook of the Data Foundations series.

Each chapter notebook starts with a setup cell that calls ``setup_lab(book, chapter)``. It:

1. checks (and in Google Colab installs) the pinned Python packages, Java 17 and PostgreSQL;
2. starts a private, local-only PostgreSQL cluster in a new working folder;
3. generates the SCT dataset (version 1.1.0, seed 2026, small) and loads it into ``raw``;
4. replays the code of the earlier chapters, quietly, so the database and the working
   folder are in the state the book describes at the start of this chapter;
5. registers the ``%%sql`` cell magic and makes printed results look exactly as they do in
   the book (pandas tables printed with ``to_string()``; ``display`` is ``print``).

The working folder becomes the notebook's current directory, so ``DATA = "data/small"``
works as printed. Nothing outside the working folder is written, apart from the packages
installed in Colab. All SCT people, companies and data are fictional.
"""

from __future__ import annotations

import atexit
import importlib.metadata
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
REPO = KIT.parent
DATASET = dict(dataset_version="1.1.0", seed=2026, size="small")

# The schemas the data science volumes (4, 4A and 4B) write to as the ds_ role.
DS_SCHEMAS = [
    "ds_core",
    "ds_stats",
    "ds_ops",
    "ds_features",
    "ds_models",
    "ds_forecast",
    "ds_anomaly",
    "ds_text",
    "ds_causal",
    "ds_experiment",
    "ds_addon",
    "ds_capstone",
]

# Books, in series order. "needs" lists the books whose end state a book starts from.
BOOKS = {
    "data-information-analytics": dict(title="Data & Information Analytics", needs=[]),
    "data-science": dict(
        title="Data Science",
        needs=["data-information-analytics"],
        role_prefix="ds_",
        schemas=DS_SCHEMAS,
        large_for={22},  # Chapter 22 reads the seed-2026 large dataset
        # Chapter 22 only writes Parquet files under scale_out/ that no later chapter reads,
        # so the replay for Chapters 23-24 skips it (and the large dataset it needs).
        replay_skip={22},
    ),
    # Volume 4 was split in two books: 4A (foundations and craft) and 4B (applied).
    "data-science-foundations": dict(
        title="Data Science: Foundations and Craft",
        needs=["data-information-analytics"],
        role_prefix="ds_",
        schemas=DS_SCHEMAS,
    ),
    "data-science-applied": dict(
        title="Data Science: Applied",
        needs=["data-information-analytics"],
        # Replayed as the ds_ role, after the role exists: 4B starts where 4A ends.
        track_needs=["data-science-foundations"],
        role_prefix="ds_",
        schemas=DS_SCHEMAS,
        chapters=21,
        # Chapter 19 and the answers to its exercises read the large dataset. Chapter 19
        # writes only Parquet files that no later chapter reads, so other replays skip it.
        large_for={19, 22},
        replay_skip={19},
    ),
    # Volume 3's chapters run as the practice role df3_lab (see dflab/df3.py).
    "data-analytics-bi": dict(
        title="Data Analytics & BI",
        needs=["data-information-analytics"],
    ),
    # Volume 2's labs run through the author's Part runners (see dflab/df2.py).
    "data-engineering": dict(
        title="Data Engineering",
        needs=["data-information-analytics"],
        role_prefix="de_",
        database="df_colab_sct_lab",
    ),
}

PG_USER, PG_PASSWORD, PG_DB = "postgres", "postgres", "sct"


def _pins():
    """Exact package pins from the repo's requirements.txt (jupyter excluded)."""
    pins = {}
    for line in (REPO / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if "==" in line:
            name, ver = line.split("==")
            pins[name.strip()] = ver.strip()
    return pins


def in_colab():
    return (
        "google.colab" in sys.modules
        or Path("/content").is_dir()
        and "COLAB_RELEASE_TAG" in os.environ
    )


def _say(msg):
    print(msg, flush=True)


def _run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(
            f"Command failed: {' '.join(map(str, cmd))}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"
        )
    return r


# ---------------------------------------------------------------------- packages
def ensure_packages():
    pins = _pins()
    wrong = {}
    for name, ver in pins.items():
        try:
            have = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            have = None
        if have != ver:
            wrong[name] = (have, ver)
    if not wrong:
        return
    if not in_colab():
        raise RuntimeError(
            "These packages differ from requirements.txt: "
            + ", ".join(f"{n} {h} (need {v})" for n, (h, v) in wrong.items())
            + ". Run: pip install -r requirements.txt"
        )
    _say("Installing the pinned Python packages (about 1-2 minutes) ...")
    _run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "--disable-pip-version-check",
            *[f"{n}=={v}" for n, (_, v) in wrong.items()],
        ]
    )
    loaded = [
        n for n in wrong if n.replace("-binary", "").replace("-", "_") in sys.modules
    ]
    if loaded:
        _say(
            "Restarting the runtime to load "
            + ", ".join(loaded)
            + ". When it reconnects, run this cell again."
        )
        time.sleep(1)
        os.kill(os.getpid(), 9)


# ---------------------------------------------------------------------- Java + PostgreSQL
def _pg_bindir():
    try:
        return Path(
            subprocess.check_output(["pg_config", "--bindir"], text=True).strip()
        )
    except (OSError, subprocess.CalledProcessError):
        pass
    found = sorted(
        Path("/usr/lib/postgresql").glob("*/bin/initdb"),
        key=lambda p: int(p.parents[1].name) if p.parents[1].name.isdigit() else 0,
    )
    return found[-1].parent if found else None


def _java_ok():
    java = shutil.which("java")
    if not java:
        return False
    r = subprocess.run([java, "-version"], capture_output=True, text=True)
    out = r.stderr + r.stdout
    try:
        major = int(out.split('version "')[1].split('"')[0].split(".")[0])
    except (IndexError, ValueError):
        return False
    return major >= 17


def ensure_system():
    """Java 17+ and PostgreSQL server binaries. Installs them with apt in Colab."""
    need = []
    if not _java_ok():
        need.append("openjdk-17-jre-headless")
    if _pg_bindir() is None or not (_pg_bindir() / "initdb").exists():
        need.append("postgresql")
    if need:
        if not (in_colab() and os.geteuid() == 0 and shutil.which("apt-get")):
            raise RuntimeError(
                "Install "
                + " and ".join(need)
                + " first (see README: Running locally)."
            )
        _say("Installing " + ", ".join(need) + " with apt (about 1 minute) ...")
        env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
        subprocess.run(["apt-get", "-qq", "update"], capture_output=True, env=env)
        _run(["apt-get", "-y", "-qq", "install", *need], env=env)
    if not _java_ok():
        javas = sorted(Path("/usr/lib/jvm").glob("java-17-openjdk-*/bin/java"))
        if not javas:
            raise RuntimeError("Java 17 not found")
        os.environ["JAVA_HOME"] = str(javas[0].parents[1])
        os.environ["PATH"] = f"{javas[0].parent}:{os.environ['PATH']}"


def _free_port():
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", 5432))
            return 5432
        except OSError:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]


def _random_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_postgres(work: Path):
    """initdb + start a private cluster that listens on 127.0.0.1 only; stopped at exit."""
    bindir = _pg_bindir()
    cluster = work / ".pg"
    cluster.mkdir(mode=0o700)
    prefix = []
    if os.geteuid() == 0:  # Colab runs as root; PostgreSQL refuses to run as root
        import pwd

        pg = pwd.getpwnam("postgres")
        prefix = ["runuser", "-u", "postgres", "--"]
        work.chmod(0o755)
        os.chown(cluster, pg.pw_uid, pg.pw_gid)
    pwfile = cluster / "pw"
    pwfile.write_text(PG_PASSWORD + "\n")
    if prefix:
        os.chown(pwfile, pg.pw_uid, pg.pw_gid)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    _run(
        [
            *prefix,
            bindir / "initdb",
            "-D",
            cluster / "db",
            "-A",
            "scram-sha-256",
            "-U",
            PG_USER,
            "--pwfile",
            pwfile,
            "--locale=C",
            "--encoding=UTF8",
        ],
        env=env,
    )
    pwfile.unlink()
    for attempt in range(5):  # another server may take the port between check and start
        port = _free_port() if attempt == 0 else _random_port()
        try:
            _run(
                [
                    *prefix,
                    bindir / "pg_ctl",
                    "-D",
                    cluster / "db",
                    "-l",
                    cluster / "postgres.log",
                    "-o",
                    f"-h 127.0.0.1 -p {port} -c unix_socket_directories=''",
                    "-w",
                    "start",
                ],
                env=env,
            )
            break
        except RuntimeError:
            if attempt == 4:
                raise
    atexit.register(
        lambda: subprocess.run(
            [
                *prefix,
                str(bindir / "pg_ctl"),
                "-D",
                str(cluster / "db"),
                "-m",
                "fast",
                "-w",
                "stop",
            ],
            capture_output=True,
        )
    )
    os.environ.update(
        PGHOST="127.0.0.1",
        PGPORT=str(port),
        PGUSER=PG_USER,
        PGPASSWORD=PG_PASSWORD,
        PGDATABASE="postgres",
    )
    _run([bindir / "createdb", PG_DB])
    os.environ["PGDATABASE"] = PG_DB
    return port


# ---------------------------------------------------------------------- dataset
def build_dataset(work: Path, large=False):
    data = work / "data"
    gen = KIT / "generator" / "generate_data.py"
    _run([sys.executable, gen, "--size", "small", "--seed", "2026", "--out", data])
    meta = json.loads((data / "small" / "_metadata.json").read_text())
    if any(meta.get(k) != v for k, v in DATASET.items()):
        raise RuntimeError(f"Unexpected dataset metadata: {meta}")
    _run(
        [
            sys.executable,
            KIT / "loader" / "load_postgres.py",
            "--data",
            data / "small",
            "--schema-sql",
            KIT / "sql" / "01_raw_schema.sql",
        ]
    )
    if large:
        _say(
            "Generating the seed-2026 large dataset for this notebook (a few minutes) ..."
        )
        _run([sys.executable, gen, "--size", "large", "--seed", "2026", "--out", data])


def provision_role(prefix, schemas, db=PG_DB, owned=True):
    """Restricted role for a track volume: uses its own schemas, reads the shared ones.

    owned=True makes the role the owner of its schemas; owned=False keeps the schemas
    owned by the administrator and grants the role USAGE and CREATE on them (as the
    series kit's provision_volume_role.py does, which Volume 2 was written against).
    """
    import psycopg2
    from psycopg2 import sql

    role, password = f"df_{prefix}runtime", "lab"
    with psycopg2.connect() as conn, conn.cursor() as cur:
        cur.execute(
            sql.SQL("REVOKE CREATE, TEMPORARY ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(db)
            )
        )
        cur.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        cur.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION "
                "NOBYPASSRLS PASSWORD %s"
            ).format(sql.Identifier(role)),
            (password,),
        )
        cur.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(db), sql.Identifier(role)
            )
        )
        cur.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname IN "
            "('raw','clean','dw','dq','governance','analysis')"
        )
        for (schema,) in cur.fetchall():
            ident = (sql.Identifier(schema), sql.Identifier(role))
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(*ident))
            cur.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(*ident)
            )
        for schema in schemas:
            ident = (sql.Identifier(schema), sql.Identifier(role))
            if owned:
                cur.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(*ident))
            else:
                cur.execute(sql.SQL("CREATE SCHEMA {}").format(ident[0]))
                cur.execute(
                    sql.SQL("GRANT USAGE, CREATE ON SCHEMA {} TO {}").format(*ident)
                )
    os.environ.update(PGUSER=role, PGPASSWORD=password)


def rename_database(new):
    """Rename the lab database (after Volume 1's replay) and point PGDATABASE at it."""
    import psycopg2
    from psycopg2 import sql

    conn = psycopg2.connect(dbname="postgres")
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
                sql.Identifier(PG_DB), sql.Identifier(new)
            )
        )
    conn.close()
    os.environ["PGDATABASE"] = new
    return new


JDBC = dict(
    version="42.7.4",
    sha256="188976721ead8e8627eb6d8389d500dccc0c9bebd885268a3047180274a6031e",
    urls=[  # Maven Central, then Google's official mirror of it
        "https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.4/"
        "postgresql-42.7.4.jar",
        "https://maven-central.storage-download.googleapis.com/maven2/org/postgresql/"
        "postgresql/42.7.4/postgresql-42.7.4.jar",
    ],
)


def local_jdbc_repo(work: Path):
    """Serve the PostgreSQL JDBC driver to Spark from a local Maven-style folder.

    sct_lab asks Spark for the package org.postgresql:postgresql:42.7.4. Instead of letting
    Spark's resolver query Maven Central at every start, dflab downloads that one jar once
    (checking its SHA-256), puts it in a local repository and points Spark's resolver at it
    first (spark.jars.ivySettings). Same driver, fewer network calls.
    """
    import hashlib
    import urllib.request

    cache = Path(os.environ.get("DFLAB_CACHE", Path.home() / ".cache" / "dflab"))
    cache.mkdir(parents=True, exist_ok=True)
    jar = cache / f"postgresql-{JDBC['version']}.jar"
    ok = (
        jar.is_file() and hashlib.sha256(jar.read_bytes()).hexdigest() == JDBC["sha256"]
    )
    for attempt in range(6):
        if ok:
            break
        url = JDBC["urls"][attempt % len(JDBC["urls"])]
        try:
            data = urllib.request.urlopen(url, timeout=60).read()
            if hashlib.sha256(data).hexdigest() == JDBC["sha256"]:
                jar.write_bytes(data)
                ok = True
                break
        except OSError:
            pass
        time.sleep(5 * (attempt + 1))
    if not ok:
        raise RuntimeError("Could not download the PostgreSQL JDBC driver 42.7.4")
    repo = work / ".m2repo"
    d = repo / "org" / "postgresql" / "postgresql" / JDBC["version"]
    d.mkdir(parents=True)
    shutil.copy(jar, d / jar.name)
    (d / f"postgresql-{JDBC['version']}.pom").write_text(
        '<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>'
        f"<groupId>org.postgresql</groupId><artifactId>postgresql</artifactId>"
        f"<version>{JDBC['version']}</version><packaging>jar</packaging></project>\n"
    )
    settings = work / ".ivysettings.xml"
    settings.write_text(f"""<ivysettings>
  <settings defaultResolver="chain"/>
  <resolvers>
    <chain name="chain" returnFirst="true">
      <ibiblio name="local" m2compatible="true" root="{repo.as_uri()}"/>
      <ibiblio name="central" m2compatible="true"/>
    </chain>
  </resolvers>
</ivysettings>
""")
    return settings


def prefetch_jdbc(work: Path, attempts=4):
    """Start Spark once, so its PostgreSQL JDBC driver is fetched from Maven Central now.

    sct_lab asks Spark for org.postgresql:postgresql:42.7.4; Spark caches it, so later
    sessions start without the network. Retries absorb a busy or briefly unreachable
    Maven Central.
    """
    code = "from sct_lab import spark_session; spark_session().stop()"
    env = {**os.environ, "PYTHONPATH": str(KIT / "lab")}
    for i in range(attempts):
        r = subprocess.run(
            [sys.executable, "-c", code],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )
        if r.returncode == 0:
            return
        if i < attempts - 1:
            _say(
                f"  Spark could not fetch the JDBC driver yet; retrying in {15 * (i + 1)} s"
            )
            time.sleep(15 * (i + 1))
    raise RuntimeError(
        "Spark could not start or fetch the PostgreSQL JDBC driver:\n"
        + r.stderr[-3000:]
    )


# ---------------------------------------------------------------------- replay
def notebooks(book):
    folder = REPO / book
    return sorted(
        folder.glob("ch*.ipynb"),
        key=lambda p: (int("".join(filter(str.isdigit, p.stem))), p.stem),
    )


def chapter_number(path):
    return int("".join(c for c in path.stem[2:] if c.isdigit()))


def replay(book, upto, work: Path):
    """Run the code of chapters before ``upto`` of ``book`` in a separate Python process."""
    skip = BOOKS[book].get("replay_skip", set())
    if upto in BOOKS[book].get("large_for", set()):
        skip = set()  # this notebook has the large dataset and reads what they wrote
    todo = [
        nb
        for nb in notebooks(book)
        if chapter_number(nb) < upto and chapter_number(nb) not in skip
    ]
    if not todo:
        return
    log = work / f".replay-{book}.log"
    t0 = time.time()
    nums = [chapter_number(nb) for nb in todo]
    skipped = sorted(skip & set(range(nums[0], nums[-1])))
    note = f" (Chapter {skipped[0]} is not needed)" if skipped else ""
    _say(
        f"Replaying {book} chapters {nums[0]}-{nums[-1]}{note} to rebuild the starting state ..."
    )
    env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONPATH": f"{KIT / 'lab'}:{KIT}"}
    with log.open("w") as f:
        r = subprocess.run(
            [sys.executable, "-m", "dflab.replay", *map(str, todo)],
            cwd=work,
            env=env,
            stdout=f,
            stderr=subprocess.STDOUT,
        )
    if r.returncode:
        tail = log.read_text()[-3000:]
        raise RuntimeError(f"Replay of earlier chapters failed (log {log}):\n{tail}")
    _say(f"  done ({time.time() - t0:.0f} s)")


# ---------------------------------------------------------------------- notebook display
def _install_display(book=None):
    try:
        ip = get_ipython()  # noqa: F821
    except NameError:
        return
    if ip is None:
        return
    if book == "data-engineering":
        from .df2 import register  # SQL runs through psql as the learner role
    else:
        from .sqlmagic import register

    register(ip)
    plain = ip.display_formatter.formatters["text/plain"]

    def as_printed(obj, p, cycle):  # what print() shows, as in the book's lab harness
        p.text(obj.to_string() if hasattr(obj, "to_string") else str(obj))

    for t in (object, dict, list, tuple, set, frozenset, str, bytes):
        plain.for_type(t, as_printed)
    ip.display_formatter.formatters["text/html"].enabled = False
    ip.user_ns["display"] = print
    import pandas as pd

    pd.set_option(
        "display.expand_frame_repr", False
    )  # print wide tables on one line, as the book does
    try:
        ip.run_line_magic("matplotlib", "inline")
    except Exception:
        pass


# ---------------------------------------------------------------------- entry point
def setup_lab(book, chapter):
    """Prepare the lab for ``book`` (a repo folder) at the start of chapter ``chapter``.

    ``chapter`` is a chapter number, or "answers" for the notebook that runs after the
    book's last chapter.
    """
    t0 = time.time()
    if book not in BOOKS:
        raise ValueError(f"Unknown book {book!r}; expected one of {sorted(BOOKS)}")
    cfg = BOOKS[book]
    label = f"Chapter {chapter}"
    if chapter == "answers":
        chapter, label = cfg["chapters"] + 1, "the answers"
    os.environ["TZ"] = "UTC"
    time.tzset()
    os.environ.setdefault("PGOPTIONS", "-c timezone=UTC")
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    ensure_packages()
    ensure_system()
    parent = Path("/content") if in_colab() else Path(tempfile.gettempdir())
    work = Path(tempfile.mkdtemp(prefix=f"sct-lab-{book}-ch{chapter:02d}-", dir=parent))
    _say(f"Working folder: {work}")
    port = start_postgres(work)
    _say(
        f"PostgreSQL {_server_version()} running on 127.0.0.1:{port}, database '{PG_DB}'"
    )
    build_dataset(work, large=chapter in cfg.get("large_for", set()))
    _say("Loaded the SCT dataset 1.1.0 (seed 2026, small) into schema raw")
    conf = work / ".spark-conf"  # quiet Spark: no console progress bars in the notebook
    conf.mkdir()
    ivy = local_jdbc_repo(work)
    (conf / "spark-defaults.conf").write_text(
        "spark.ui.showConsoleProgress false\n"
        f"spark.jars.ivySettings {ivy}\n"
        f"spark.jars.ivy {work / '.ivy'}\n"
    )
    os.environ["SPARK_CONF_DIR"] = str(conf)
    prefetch_jdbc(work)
    _say("Spark is ready, with the PostgreSQL JDBC driver 42.7.4")
    for need in cfg["needs"]:
        replay(need, 10**6, work)
    if book == "data-engineering":
        from . import df2

        db = rename_database(cfg["database"])  # Volume 1 code connects to 'sct' by name
        provision_role("de_", df2.schemas_for(chapter), db, owned=False)
        if chapter > 1:
            _say(
                f"Replaying Volume 2 chapters before Chapter {chapter}, with checks ..."
            )
        jar = Path(os.environ.get("DFLAB_CACHE", Path.home() / ".cache" / "dflab"))
        df2.prepare(
            work,
            chapter,
            _pg_bindir(),
            jar / f"postgresql-{JDBC['version']}.jar",
            work / ".replay-data-engineering.log",
        )
    elif book == "data-analytics-bi":
        from . import df3

        df3.prepare(work, chapter, PG_DB)
    elif cfg.get("role_prefix"):
        provision_role(cfg["role_prefix"], cfg["schemas"])
    addons = REPO / book / "addons"
    if addons.is_dir():
        (work / "addons").symlink_to(addons, target_is_directory=True)
    for need in cfg.get("track_needs", []):
        replay(need, 10**6, work)
    if book != "data-engineering":
        replay(book, chapter, work)
    os.chdir(work)
    for p in (KIT / "lab", KIT):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    _install_display(book)
    _say(
        f"Ready for {label} ({time.time() - t0:.0f} s; timings vary by machine)"
    )
    return work


def _server_version():
    import psycopg2

    with psycopg2.connect() as conn, conn.cursor() as cur:
        cur.execute("show server_version")
        return cur.fetchone()[0].split()[0]
