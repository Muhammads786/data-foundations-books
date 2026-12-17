"""Reusable Part IV reader entry points; all writes stay in the lab session."""
from pathlib import Path

class Packet4:
    def __init__(self,session,folder,runtime,p3):
        self.s=session
        self.folder=Path(folder).resolve()
        self.r=runtime
        self.env=p3.env
        self.dataset=session.work/'dataset/small'

    def py(self,*args):
        return self.r.checked(self.s.python,*args,env=self.env,cwd=self.folder)

    def sql(self,*args):
        return self.r.checked(self.s.pg_bin/'psql','-X','-v','ON_ERROR_STOP=1',*args,
                              env=self.env,cwd=self.folder)

    def gates(self,ch):
        """Run a chapter and its assertions in the current isolated session."""
        if ch==19:
            self.py('labs/ch19_file_stream.py',self.dataset/'json/web_events.jsonl',self.s.work/'ch19-stream')
        elif ch==20:
            self.py('labs/ch20_freezer.py',self.dataset/'csv',self.s.work/'ch20-stream')
        elif ch==21:
            self.sql('-f','labs/21-recover.sql','-f','tests/check_ch21.sql')
        elif ch==22:
            self.sql('-f','labs/22-capstone.sql','-f','tests/check_ch22.sql')
            self.py('labs/ch22_parity.py')
        else:
            raise ValueError('Chapter outside Part IV')

    def all(self):
        for ch in range(19,23):
            print(f'\n=== Chapter {ch} ===',flush=True)
            self.gates(ch)
        print('PASS: Chapters 19–22 and exact capstone parity',flush=True)
