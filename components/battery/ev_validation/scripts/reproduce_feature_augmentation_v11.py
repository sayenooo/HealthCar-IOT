"""Reproduce frozen v11 with its exact as-run dependency, without changing v10."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--cache',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 source=ROOT/'scripts/conditional_response_v10.py';snapshot=ROOT/'reference/v11/conditional_response_v10.as_run.py'
 expected=json.loads((ROOT/'protocols/feature_augmentation_v11_freeze.json').read_text())['hashes']['scripts/conditional_response_v10.py']
 assert snapshot.read_bytes()==source.read_bytes()+b'\n','Unexpected source difference'
 assert hashlib.sha256(snapshot.read_bytes()).hexdigest()==expected,'As-run snapshot mismatch'
 with tempfile.TemporaryDirectory(prefix='healthcar_v11_') as directory:
  root=Path(directory)/'validation'
  shutil.copytree(ROOT,root,ignore=shutil.ignore_patterns('reports','models','__pycache__'))
  shutil.copyfile(snapshot,root/'scripts/conditional_response_v10.py')
  command=[sys.executable,str(root/'scripts/feature_augmentation_v11.py'),'--raw',str(a.raw.resolve()),'--cache',str(a.cache.resolve()),'--out',str(a.out.resolve())]
  env=os.environ.copy();env.setdefault('OPENBLAS_NUM_THREADS','1');env.setdefault('OMP_NUM_THREADS','1')
  subprocess.run(command,env=env,check=True)
if __name__=='__main__':main()
