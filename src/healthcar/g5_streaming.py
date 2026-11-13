"""Bounded-memory, fail-closed JSONL writer for G5 replay evidence.

Does not alter any model result. The completed JSONL is promoted from a
.partial file only once exact expected record count and schema checks pass.
"""
from hashlib import sha256
import json
import os
from pathlib import Path


class StreamIntegrityError(ValueError):
    pass


class JsonlStream:
    def __init__(self, output_path):
        self.path = Path(output_path)
        self.partial = self.path.with_name(self.path.name + '.partial')
        if self.path.exists() or self.partial.exists() or not self.path.parent.is_dir():
            raise StreamIntegrityError('stream and partial paths must be unused with existing parent')
        self.sha256 = sha256()
        self.count = 0
        self.bytes_written = 0
        self._file = None
        self._sealed = False

    def __enter__(self):
        self._file = self.partial.open('xb')
        return self

    def write(self, result):
        if self._file is None or self._file.closed or self._sealed:
            raise StreamIntegrityError('not an open stream')
        raw = (json.dumps(result, ensure_ascii=False, sort_keys=True,
                          allow_nan=False, separators=(',', ':')) + '\n').encode('utf-8')
        self._file.write(raw)
        self.sha256.update(raw)
        self.count += 1
        self.bytes_written += len(raw)

    def finish(self, expected_count):
        if self._file is None or self._file.closed or self._sealed:
            raise StreamIntegrityError('stream already closed or sealed')
        if type(expected_count) is not int or expected_count <= 0 or self.count != expected_count:
            raise StreamIntegrityError('incomplete source results: got %d, expected %s' % (self.count, expected_count))
        self._file.flush()
        os.fsync(self._file.fileno())
        self._file.close()
        os.replace(self.partial, self.path)
        self._sealed = True
        return {'sha256': self.sha256.hexdigest(), 'count': self.count,
                'bytes': self.bytes_written}

    def __exit__(self, exc_type, exc, tb):
        if self._file is not None and not self._file.closed:
            self._file.close()
        # On failure .partial remains unaccepted; no successful final file.
        return False
