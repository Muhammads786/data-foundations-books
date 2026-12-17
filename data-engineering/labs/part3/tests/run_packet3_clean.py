"""Run the exact authored Part III from the verified Volume 1 inputs."""
from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path,PurePosixPath
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

def unpack(path,destination):
    with ZipFile(path) as z:
        for member in z.infolist():
            p=PurePosixPath(member.filename)
            if p.is_absolute() or '..' in p.parts or (member.external_attr>>16)&0o170000==0o120000:
                raise ValueError('Unsafe archive member')
        z.extractall(destination)

def sha(path):
    with path.open('rb') as f: return file_digest(f,'sha256').hexdigest()

def main():
    p=ArgumentParser()
    for o in ('inputs','p1-labs','p2-labs','p3-labs','work','pg-bin','jdbc-jar'):
        p.add_argument('--'+o,type=Path,required=True)
    p.add_argument('--p3-sha',required=True)
    a=p.parse_args()
    if sha(a.p3_labs)!=a.p3_sha:
        p.error('Part III archive differs from expected SHA-256')
    if sha(a.p2_labs)!='b98fa72e05d6d117becce1b3e67f8a66a40af7c4dad80c3bc61a5bffae6718eb':
        p.error('Use the pinned Part II archive')
    with TemporaryDirectory(prefix='df2-part3-src-',dir=a.work.resolve().parent) as td:
        paths=[Path(td)/f'packet-{i}' for i in (1,2,3)]
        sys.path[:0]=[str(x/'labs') for x in paths]
        for arc,dest in zip((a.p1_labs,a.p2_labs,a.p3_labs),paths):
            unpack(arc,dest)
        from packet2_runner import Packet2, checked_p1, configure_packet1
        from packet3_runner import Packet3
        checked_p1(a.p1_labs)
        runtime=configure_packet1(paths[0])
        with runtime.lab_session(inputs=a.inputs,packet=paths[0],work=a.work,
              pg_bin=a.pg_bin,jdbc_jar=a.jdbc_jar,python=sys.executable) as session:
            Packet2(session,paths[1],runtime).all()
            Packet3(session,paths[2],runtime).all()
if __name__=='__main__':
    main()
