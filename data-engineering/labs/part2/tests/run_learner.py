"""Execute the trusted, release-matched learner notebook on local Linux."""
import argparse
import json
import os
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('notebook', type=Path)
parser.add_argument('--inputs', required=True, type=Path)
parser.add_argument('--pg-bin', required=True, type=Path)
parser.add_argument('--java-home', required=True, type=Path)
parser.add_argument('--jdbc-jar', required=True, type=Path)
parser.add_argument('--inputs-verified', action='store_true',
                    help='Confirm that you verified the release ZIP and notebook SHA-256 values.')
args = parser.parse_args()
if not args.inputs_verified:
    parser.error('Verify the release checksums, then supply --inputs-verified.')
for key in ('inputs','pg_bin','java_home','jdbc_jar'):
    os.environ[f'DF2_LOCAL_{key.upper()}'] = str(getattr(args,key).resolve())
namespace = {'__name__': '__main__'}
notebook = json.loads(args.notebook.read_text(encoding='utf-8'))
try:
    for i, cell in enumerate(notebook['cells'], 1):
        if cell['cell_type'] == 'code':
            print(f'\n=== Notebook cell {i} ===', flush=True)
            exec(compile(''.join(cell['source']), f'{args.notebook} cell {i}', 'exec'), namespace)
finally:
    if 'finish_lab' in namespace:
        namespace['finish_lab']()
