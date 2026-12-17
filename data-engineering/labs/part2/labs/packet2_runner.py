"""Run Part II exercises on a verified, disposable Part I/Volume 1 starting state."""
from pathlib import Path
import hashlib
import sys

P1_LAB_SHA256='afb55820f18adc577f3d673f83e3289b070b095c00c1b2efaa26845b71e855bf'


def checked_p1(path):
    path=Path(path)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=P1_LAB_SHA256:
        raise ValueError('Use the exact Part I lab archive listed in the Appendix A.')


def configure_packet1(packet1):
    sys.path.insert(0,str(Path(packet1)/'labs'))
    import packet_runtime
    packet_runtime.SCHEMAS=tuple(dict.fromkeys([*packet_runtime.SCHEMAS,'de_dw']))
    return packet_runtime


class Packet2:
    def __init__(self, session, folder, runtime):
        self.session=session
        self.folder=Path(folder).absolute()
        self.runtime=runtime

    def prior_state(self):
        """Rebuild the Part I chapter state and its SQL gates."""
        for ch in range(1,6):
            self.session.sql(ch,gate=True)

    def sql(self,ch):
        """Run the numbered Part II SQL lab."""
        f=tuple((self.folder/'labs').glob(f'{ch:02d}-*.sql'))
        if not 6<=ch<=12 or len(f)!=1:
            raise ValueError('Expected this packet’s numbered SQL file')
        self.runtime.checked(self.session.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1','-f',f[0],
                             env=self.session.runtime_env)

    def gate(self,group):
        """Run a packaged group of Part II SQL assertions."""
        if group not in ('06-07','09-10','11-12'):
            raise ValueError('Unknown gate')
        self.runtime.checked(self.session.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1','-f',
                             self.folder/'tests'/f'{group}-sql-gates.sql',env=self.session.runtime_env)

    def compare(self,group):
        """Run the independent Spark and SQL checks for a group."""
        scripts={'06-07':'06-07-spark.py','08':'08-files-spark.py','09-12':'09-12-spark.py'}
        if group not in scripts:
            raise ValueError('Unknown comparison')
        overrides={}
        if group=='08':
            overrides={'DF_DATA_SMALL': str(self.session.work/'dataset/small'),
                       'DF_CH08_WORK':str(self.session.work/'ch08-file-landing')}
        self.runtime.checked(self.session.python,self.folder/'labs'/scripts[group],
                             env={**self.session.runtime_env,**overrides})

    def spark_06_after_sql(self):
        """Restore training receipts before the independent Spark overlap check."""
        # Restore only the scoped training receipt tables; no source baseline changes.
        self.session.query("""
          TRUNCATE de_landing.order_increment,de_serving.ch06_published_receipts,de_ops.ch06_publish_attempt;
          UPDATE de_ops.source_cursor SET created_through=timestamp '2025-11-04 09:00',release_through=3
            WHERE source_name='orders_training';
          INSERT INTO de_serving.ch06_published_receipts SELECT * FROM de_ops.ch06_sealed_source WHERE release_seq<=3;
        """)
        self.compare('06-07')

    def all(self):
        self.prior_state()
        for ch in (6,7):
            self.sql(ch)
        self.gate('06-07')
        self.spark_06_after_sql()
        self.sql(8)
        self.compare('08')
        for ch in (9,10,11,12):
            self.sql(ch)
        self.gate('09-10')
        self.gate('11-12')
        self.compare('09-12')
        print('PASS: Part II bounded SQL controls, Spark/JDBC comparisons and file reconciliation.')
