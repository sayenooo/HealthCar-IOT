"""Read only hash-pinned original archives. Never extract or deserialize untrusted files."""
import hashlib
import json
from pathlib import Path
import zipfile
from iot.core import require

ROOT=Path(__file__).resolve().parents[1]

def sha256(data):
    return hashlib.sha256(data).hexdigest()

class VerifiedArchive:
    def __init__(self, component, path, root=ROOT):
        self.root=Path(root)
        self.registry=json.loads((self.root/"components/research_packages.json").read_text())["packages"][component]
        self.path=Path(path)
        self.file=None
        self.zip=None

    def __enter__(self):
        self.file=self.path.open("rb")
        try:
            h=hashlib.file_digest(self.file,"sha256").hexdigest()
            require(h==self.registry["sha256"],"original archive SHA-256 mismatch")
            self.file.seek(0)
            self.zip=zipfile.ZipFile(self.file)
            return self
        except BaseException:
            self.file.close()
            raise

    def read(self, member, expected_sha256):
        require(self.zip is not None,"archive must be opened")
        name=self.registry["archive_root"]+"/"+member
        require(len([x for x in self.zip.namelist() if x==name])==1,"missing or duplicate archive member")
        raw=self.zip.read(name)
        require(sha256(raw)==expected_sha256,"archive member SHA-256 mismatch: "+member)
        return raw

    def __exit__(self,*args):
        if self.zip is not None:
            self.zip.close()
        if self.file is not None:
            self.file.close()
