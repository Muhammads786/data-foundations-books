"""Chapter-level entry points for the same tests in local review and Colab."""
import json
import os
from pathlib import Path
import subprocess

P2_HASH='b98fa72e05d6d117becce1b3e67f8a66a40af7c4dad80c3bc61a5bffae6718eb'


class Packet3:
    def __init__(self, session, folder, runtime):
        self.s=session
        self.folder=Path(folder).resolve()
        self.r=runtime
        jar=self.s.runtime_env['DF_JDBC_JAR']
        if any(c.isspace() for c in jar):
            raise ValueError('Use the supplied lab workspace for the JDBC jar')
        self.env={**self.s.runtime_env,'DF2_TRAINING_DB':'yes',
                  'DF_PSQL':str(session.pg_bin/'psql'),'PYTHONPATH':str(self.folder/'labs'),
                  'PYSPARK_SUBMIT_ARGS':f'--master local[2] --jars {jar} pyspark-shell'}

    def py(self,*args):
        return self.r.checked(self.s.python,*args,env=self.env,cwd=self.folder)

    def gates(self,ch):
        """Run a chapter and its assertions in the current isolated session."""
        if ch in (13,14,16):
            self.py(self.folder/'tests'/f'check_ch{ch}.py')
        elif ch==15:
            self.py('-m','sct_delivery','--run-id','ch15-cli','--day','2025-11-04','--engine','sql')
            neg=subprocess.run([str(self.s.python),'-m','pytest','-q','tests/test_ch15.py::test_required_page_present'],
                               cwd=self.folder,env={**self.env,'DF2_DEMO_DROPPED_PAGE':'yes'},
                               capture_output=True,text=True)
            if neg.returncode!=1 or 'MISSING_KEY' not in neg.stdout:
                raise RuntimeError('The negative control did not fail for the intended reason')
            print('Expected negative-control failure: MISSING_KEY')
            self.py('-m','pytest','-q','-rs','tests/test_ch15.py')
        elif ch==17:
            self.py('labs/ch17_scale.py',self.s.work/'dataset/small/parquet',
                    self.s.work/'ch17-small.json','--sql-parity')
        elif ch==18:
            self.py('labs/ch18_layout.py',self.s.work/'de_lake')
        else:
            raise ValueError('Chapter outside Part III')

    def large_profile(self):
        """Generate the large projection, measure Spark and print learner evidence."""
        self.py('labs/ch17_generate_projection.py',
                self.s.work/'sct-data-foundations/generator/generate_data.py',
                self.s.work/'ch17-large')
        self.py('labs/ch17_scale.py',self.s.work/'ch17-large',self.s.work/'ch17-large.json')
        evidence_path = self.s.work / 'ch17-large.json'
        evidence = json.loads(evidence_path.read_text())
        stores = {r['store_id']: r['count'] for r in evidence['store_line_counts']}
        buckets = [r['count'] for r in evidence['hash_partitions']]
        observed = (sum(stores.values()), stores['S000'], stores['S017'],
                    len(buckets), max(buckets), min(buckets))
        expected = (1505932, 742249, 34038, 8, 917886, 22759)
        if observed != expected:
            raise AssertionError(f'Large Spark fixture figures differ: {observed} != {expected}')
        print(f'Line counts: {observed[0]:,} total; S000 {observed[1]:,}; S017 {observed[2]:,}.')
        print(f'Spark-only 8 hash buckets: {observed[4]:,} max; {observed[5]:,} min.')
        print(f'Spark plans and measurements: {evidence_path}')

    def all(self):
        for ch in range(13,19):
            print(f'\n=== Chapter {ch} ===',flush=True)
            self.gates(ch)
        self.large_profile()
        print('PASS: Chapters 13–18 and large Spark profile',flush=True)
