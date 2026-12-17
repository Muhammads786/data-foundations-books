"""Disposable, loopback-only runtime for the DF2 Part I labs."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path, PurePosixPath
import secrets
import shutil
import socket
import subprocess
import sys
import zipfile

INPUT_SHA256 = {
    'DF-SERIES-KIT-v1.0.zip': 'b089a5cb9fbd2a3101769836fc9d01f52ef0e93c54bbedd5e85d5ddb1727a098',
    'DF1-LABKIT-v1.3.zip': '66ebe2edb6d8297f479530b5c1b6ab862503ddb95b3f816fe27f144998cfb263',
    'DF1-B1-CH00-CH15-v0.1-AUTHOR-REVIEW.zip': '7508dab10287ba9cf62e966f4cece0700d90269dab4386b30299dff141c5eda3',
    'DF1-B2-CH16-CH31-v0.1-AUTHOR-REVIEW.zip': 'c23890395c43bbd43a8a32054ef85e6108de23aed577ff077b930cd3716aae3f',
}
JDBC_HASH = '188976721ead8e8627eb6d8389d500dccc0c9bebd885268a3047180274a6031e'
JDBC_URL = 'https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.4/postgresql-42.7.4.jar'
SCHEMAS = ('de_ops','de_landing','de_staging','de_serving','de_quarantine')
B1 = next(k for k in INPUT_SHA256 if k.startswith('DF1-B1-'))
B2 = next(k for k in INPUT_SHA256 if k.startswith('DF1-B2-'))


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify_inputs(inputs):
    for name, expected in INPUT_SHA256.items():
        path = Path(inputs) / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f'Missing or wrong archive: {name}')


def unpack(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            rel = PurePosixPath(member.filename)
            if rel.is_absolute() or '..' in rel.parts or (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Unsafe archive member')
        z.extractall(destination)


def checked(*args, env=None, stdout=None, cwd=None):
    result = subprocess.run([str(a) for a in args], env=env,
                            stdout=stdout if stdout is not None else subprocess.PIPE,
                            stderr=subprocess.STDOUT, cwd=cwd, text=True)
    if result.stdout:
        print(result.stdout, end='', flush=True)
    result.check_returncode()
    return result


@dataclass(repr=False)
class LabSession:
    work: Path
    packet: Path
    pg_bin: Path
    python: Path
    runtime_env: dict

    def sql(self, chapter, *, gate=False):
        """Run a packaged chapter SQL file and any configured group gate."""
        # Resolve a numbered packaged file, not an arbitrary external path.
        files = sorted((self.packet/'labs').glob(f'{chapter:02d}-*.sql'))
        if len(files) != 1:
            raise ValueError(f'No unique SQL lab for Chapter {chapter}')
        checked(self.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1','-f',files[0],env=self.runtime_env)
        if gate:
            selected = {2:'01-02-sql-gates.sql',4:'03-04-sql-gates.sql',5:'05-sql-gates.sql'}.get(chapter)
            if selected:
                self.tests(selected)

    def tests(self, selected):
        """Check an allow-listed, packaged SQL test file."""
        if selected not in {'01-02-sql-gates.sql','03-04-sql-gates.sql','05-sql-gates.sql','worked-answer-gates.sql'}:
            raise ValueError('Unknown test file')
        checked(self.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1','-f',self.packet/'tests'/selected,env=self.runtime_env)

    def query(self, sql):
        """Run a SQL query under the restricted training role."""
        # For the reader's scratch lab SQL. The PostgreSQL role is the actual write boundary.
        checked(self.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1','-c',sql,env=self.runtime_env)

    def spark(self):
        """Check Part I using PySpark and the checksum-pinned JDBC driver."""
        checked(self.python,self.packet/'labs/spark_compare.py',env=self.runtime_env)


@contextmanager
def lab_session(*, inputs, packet, work, python, pg_bin, jdbc_jar, java_home=None):
    """Build a clean state and keep the server alive only inside the session."""
    if sys.version_info[:2] not in {(3,12), (3,13)}:
        raise RuntimeError('This learner lab requires Python 3.12 or 3.13.')
    inputs, packet, work, python, pg_bin, jdbc_jar = map(lambda p:Path(p).absolute(),
                                                        (inputs,packet,work,python,pg_bin,jdbc_jar))
    verify_inputs(inputs)
    if digest(jdbc_jar) != JDBC_HASH:
        raise ValueError('JDBC driver checksum mismatch')
    work.mkdir(exist_ok=False)
    if os.geteuid()==0:
        import pwd
        account = pwd.getpwnam('postgres')
        prefix = ['runuser','-u','postgres','--']
    else:
        account = None
        prefix = []
    cluster = work/'cluster'
    cluster.mkdir(mode=0o700)
    if account:
        os.chown(cluster,account.pw_uid,account.pw_gid)
    unpack(inputs/'DF-SERIES-KIT-v1.0.zip', work)
    unpack(inputs/'DF1-LABKIT-v1.3.zip', work)
    kit = work/'DF-SERIES-KIT-v1.0'
    labkit = work/'sct-data-foundations'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    host, owner = '127.0.0.1', 'df_fixture_owner'
    db = 'df_colab_' + secrets.token_hex(6)
    password = secrets.token_urlsafe(24)
    pw_file = cluster/'owner-password'
    f = os.open(pw_file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(f,'w') as handle:
        handle.write(password+'\n')
    if account:
        os.chown(pw_file,account.pw_uid,account.pw_gid)
    # Do not inherit database/session routing settings from the author or notebook.
    env = {k:v for k,v in os.environ.items() if not k.startswith('PG')}
    env.update(PGHOST=host,PGPORT=str(port),PGUSER=owner,PGPASSWORD=password,PGDATABASE=db,
               PGOPTIONS='-c timezone=UTC', MPLBACKEND='Agg', SPARK_LOCAL_IP=host,
               SPARK_DRIVER_MEMORY='2g',JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=4',
               PYSPARK_PYTHON=str(python),PYSPARK_DRIVER_PYTHON=str(python),
               DF_JDBC_JAR=str(jdbc_jar),DF_EVIDENCE=str(work/'spark-parity.json'))
    if java_home:
        env.update(JAVA_HOME=str(java_home), PATH=str(Path(java_home)/'bin')+':'+env.get('PATH',''))
    data = cluster/'db'
    try:
        checked(*prefix,pg_bin/'initdb','-D',data,'-A','scram-sha-256','-U',owner,
                '--pwfile',pw_file,'--locale=C','--encoding=UTF8',env=env)
    finally:
        pw_file.unlink(missing_ok=True)
    checked(*prefix,pg_bin/'pg_ctl','-D',data,'-l',cluster/'postgres.log',
            '-o',f"-h {host} -p {port} -c unix_socket_directories=''",'-w','start',env=env)
    creds_path = work/'role-private.env'
    try:
        checked(pg_bin/'createdb',db,env=env)
        with (work/'volume1-bootstrap.log').open('w') as log:
            checked(python,kit/'bootstrap/build_vol1_state.py','--b1',inputs/B1,'--b2',inputs/B2,
                    '--labkit-dir',labkit,'--data-root',work/'dataset','--run-dir',work/'reference',
                    '--jdbc-jar',jdbc_jar,'--load-raw','--confirm-disposable',env=env,stdout=log)
        checked(python,kit/'tools/provision_volume_role.py','--prefix','de_',
                *(x for schema in SCHEMAS for x in ('--schema',schema)),
                '--private-env',creds_path,env=env)
        credentials = dict(line.split('=',1) for line in creds_path.read_text().splitlines())
        creds_path.unlink()
        yield LabSession(work,packet,pg_bin,python,{**env, **credentials})
    finally:
        creds_path.unlink(missing_ok=True)
        checked(*prefix,pg_bin/'pg_ctl','-D',data,'-m','fast','-w','stop',env=env)
