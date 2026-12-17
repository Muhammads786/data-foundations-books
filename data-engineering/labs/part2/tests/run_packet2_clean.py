"""Fresh integrated run using the exact Part I lab archive and unchanged Volume 1."""
from argparse import ArgumentParser
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile,Path as ZipPath

PACKET=Path(__file__).absolute().parents[1]
sys.path.insert(0,str(PACKET/'labs'))
from packet2_runner import Packet2, checked_p1, configure_packet1  # noqa: E402

def main():
    p=ArgumentParser()
    for option in ('inputs','p1-labs','work','pg-bin','jdbc-jar'):
        p.add_argument('--'+option,type=Path,required=True)
    p.add_argument('--java-home',type=Path)
    a=p.parse_args()
    # The exact approved review archive is pinned; decline any different archive.
    checked_p1(a.p1_labs)
    with tempfile.TemporaryDirectory(prefix='df2-p1-runtime-',dir=a.work.absolute().parent) as td:
        p1=Path(td)
        with ZipFile(a.p1_labs) as z:
            z.extractall(p1)
        runtime=configure_packet1(p1)
        with runtime.lab_session(inputs=a.inputs,packet=p1,work=a.work,python=sys.executable,pg_bin=a.pg_bin,
                                 jdbc_jar=a.jdbc_jar,java_home=a.java_home) as session:
            Packet2(session,PACKET,runtime).all()

if __name__=='__main__':
    main()
