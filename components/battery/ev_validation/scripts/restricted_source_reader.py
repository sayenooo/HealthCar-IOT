from pathlib import Path
import tarfile,pickle,pickletools,io,codecs,collections,json
import numpy as np
import zipfile
D=Path(__file__).resolve().parent
class Restricted(pickle.Unpickler):
 def find_class(self,mod,name):
  allowed={('numpy.core.multiarray','_reconstruct'):np._core.multiarray._reconstruct,('numpy._core.multiarray','_reconstruct'):np._core.multiarray._reconstruct,('numpy.core.multiarray','scalar'):np._core.multiarray.scalar,('numpy._core.multiarray','scalar'):np._core.multiarray.scalar,('numpy','ndarray'):np.ndarray,('numpy','dtype'):np.dtype,('_codecs','encode'):codecs.encode,('collections','OrderedDict'):collections.OrderedDict}
  if (mod,name) not in allowed:raise ValueError('Unexpected pickle constructor '+mod+'.'+name)
  return allowed[(mod,name)]
def load(raw):
 if raw.startswith(b'PK'):
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   names=[n for n in z.namelist() if n.endswith('/data.pkl')]
   if len(names)!=1:raise ValueError('Expected one Torch archive data.pkl')
   raw=z.read(names[0])
 stream=io.BytesIO(raw)
 obj=Restricted(stream,encoding='latin1').load()
 if isinstance(obj,int):
  # Legacy torch.save wrapper with a NumPy tuple after three headers.
  for i in range(2):Restricted(stream,encoding='latin1').load()
  obj=Restricted(stream,encoding='latin1').load()
 return obj
if __name__=='__main__':
 members=json.loads((D/'archive_members.json').read_text());special=[x for x in members if 'label' in x['name'] or 'column' in x['name']];print('special',special[:30],flush=True)
 seen=False;extras=[]
 with tarfile.open(D/'battery_brand2.tar.gz','r|gz') as t:
  for m in t:
   if not m.isfile():continue
   if ('label' in m.name or 'column' in m.name) or (not seen and m.name.endswith('.pkl')):
    raw=t.extractfile(m).read();seen=True;print('inspect',m.name,len(raw),flush=True)
    try:
     x=load(raw) if m.name.endswith('.pkl') else raw.decode()
     if isinstance(x,tuple) and isinstance(x[0],np.ndarray):
      print('tuple',x[0].shape,x[1], 'firstrows',x[0][:2].tolist(),flush=True);seen=True
     else:print(type(x).__name__,str(x)[:4000],flush=True)
     extras.append(dict(member=m.name,description=str(x)[:4000]))
    except Exception as e:print(type(e).__name__,str(e),flush=True)
 (D/'schema_preview.json').write_text(json.dumps(extras,indent=2))
