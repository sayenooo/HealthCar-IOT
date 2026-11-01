"""Read numeric legacy Torch storage through an allowlist; no Torch dependency."""
import collections,io,pickle,struct
import numpy as np

class Storage:
    def __init__(self,key,dtype,count):
        self.key=key;self.dtype=np.dtype(dtype);self.count=int(count);self.data=None

class StorageType:
    def __init__(self,dtype):self.dtype=dtype

class StorageReader(pickle.Unpickler):
    def __init__(self,stream):super().__init__(stream);self.storages={}
    def find_class(self,module,name):
        if module=='torch' and name in ['DoubleStorage','FloatStorage','LongStorage']:
            return StorageType({'DoubleStorage':'<f8','FloatStorage':'<f4','LongStorage':'<i8'}[name])
        raise ValueError('Unsupported storage constructor '+module+'.'+name)
    def persistent_load(self,pid):
        if not isinstance(pid,tuple) or len(pid)!=6 or pid[0]!='storage':raise ValueError('Unsupported storage reference')
        _,kind,key,location,count,view=pid
        if not isinstance(kind,StorageType) or view is not None or not isinstance(key,str):raise ValueError('Unsupported storage metadata')
        if not isinstance(count,int) or count<0 or count*8>512*1024**2:raise ValueError('Storage exceeds reader bounds')
        if key not in self.storages:self.storages[key]=Storage(key,kind.dtype,count)
        return self.storages[key]

def load_storage(raw):
    if not isinstance(raw,bytes):raise ValueError('Expected embedded bytes')
    stream=io.BytesIO(raw);u=StorageReader(stream)
    magic=u.load();version=u.load();system=u.load()
    if magic!=0x1950a86a20f9469cfc6c or version!=1001 or system.get('little_endian') is not True:
        raise ValueError('Unsupported legacy storage format')
    obj=u.load();keys=u.load()
    if not isinstance(obj,Storage) or not isinstance(keys,list) or set(keys)!=set(u.storages):raise ValueError('Unsupported storage collection')
    for key in keys:
        storage=u.storages[key];count_bytes=stream.read(8)
        if len(count_bytes)!=8 or struct.unpack('<q',count_bytes)[0]!=storage.count:raise ValueError('Storage length mismatch')
        payload=stream.read(storage.count*storage.dtype.itemsize)
        if len(payload)!=storage.count*storage.dtype.itemsize:raise ValueError('Truncated storage')
        storage.data=np.frombuffer(payload,dtype=storage.dtype)
    if stream.read(1):raise ValueError('Unexpected trailing storage bytes')
    return obj

def rebuild(storage,offset,size,stride,requires_grad,hooks,*extra):
    if not isinstance(storage,Storage) or storage.data is None:raise ValueError('Missing decoded storage')
    if not isinstance(size,tuple) or not isinstance(stride,tuple) or len(size)!=len(stride):raise ValueError('Invalid tensor dimensions')
    if any(type(v)!=int or v<0 for v in (offset,*size,*stride)):raise ValueError('Invalid tensor layout')
    last=offset+sum((n-1)*s for n,s in zip(size,stride) if n)
    if last>=storage.count or len(size)>4:raise ValueError('Tensor exceeds storage')
    return np.ndarray(size,dtype=storage.dtype,buffer=storage.data,offset=offset*storage.dtype.itemsize,strides=tuple(s*storage.dtype.itemsize for s in stride)).copy()

class TensorReader(pickle.Unpickler):
    def find_class(self,module,name):
        allowed={('torch._utils','_rebuild_tensor_v2'):rebuild,('torch.storage','_load_from_bytes'):load_storage,('collections','OrderedDict'):collections.OrderedDict}
        if (module,name) not in allowed:raise ValueError('Unsupported tensor constructor '+module+'.'+name)
        return allowed[(module,name)]

def load(raw):
    stream=io.BytesIO(raw);obj=TensorReader(stream).load()
    if not isinstance(obj,np.ndarray) or stream.read(1):raise ValueError('Expected one numeric tensor')
    return obj
