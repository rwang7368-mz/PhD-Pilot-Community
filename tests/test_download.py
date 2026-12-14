import hashlib
import io
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))


class Reply(io.BytesIO):
    def __init__(self, payload, offset=0):
        super().__init__(payload[offset:])
        self.status = 206 if offset else 200
        self.headers = {'Content-Range': f'bytes {offset}-{len(payload)-1}/{len(payload)}'}


class ModelDownload(unittest.TestCase):
    def setUp(self):
        import get_model
        self.model = get_model
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder = Path(t.name)/'models'/'base.en'
        self.folder.mkdir(parents=True)
        self.payload = b'x'*200000
        self.file = self.folder/'model.bin'
        self.part = self.folder/'model.bin.part'
        self.cancel = threading.Event()
        files = {'model.bin':(len(self.payload), hashlib.sha256(self.payload).hexdigest())}
        stub = patch.multiple(self.model, ROOT=Path(t.name), SPEECH_FILES=files)
        stub.start()
        self.addCleanup(stub.stop)

    def test_cancel_resume(self):
        with patch.object(self.model, 'urlopen', return_value=Reply(self.payload)):
            self.model.install_speech(lambda *_:self.cancel.set(), self.cancel)
        self.assertFalse(self.file.exists())
        offset = self.part.stat().st_size
        self.assertTrue(0 < offset < len(self.payload))
        self.cancel.clear()
        with patch.object(self.model, 'urlopen', return_value=Reply(self.payload,offset)) as request:
            self.model.install_speech(lambda *_:None,self.cancel)
            self.assertEqual(request.call_args.args[0].get_header('Range'), f'bytes={offset}-')
        self.assertEqual(self.file.read_bytes(), self.payload)
        self.assertFalse(self.part.exists())

    def test_range_ignored(self):
        self.part.write_bytes(b'old')
        with patch.object(self.model,'urlopen',return_value=Reply(self.payload)):
            self.model.install_speech(lambda *_:None,self.cancel)
        self.assertEqual(self.file.read_bytes(),self.payload)

    def test_bad_archive_preserves_existing(self):
        self.file.write_bytes(self.payload)
        archive = self.folder/'bad.zip'
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr('base.en/model.bin',b'y'*len(self.payload))
        with self.assertRaises(ValueError):
            self.model.import_speech(archive,lambda *_:None,self.cancel,lambda *_:None)
        self.assertEqual(self.file.read_bytes(),self.payload)
