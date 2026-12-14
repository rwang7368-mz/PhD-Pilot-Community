"""Assemble a clean Windows x64 runtime using only pinned, local build inputs."""
import hashlib
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import sys

source = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(Path('app').resolve()))
from get_model import SPEECH_FILES

def verify(data, expected):
    if hashlib.sha256(data).hexdigest() != expected.lower():
        raise ValueError(f'Bad checksum, expected {expected}')
    return data

seen = set()
def add(name, data, compress=True):
    if not name or '\\' in name or ':' in name or '..' in PurePosixPath(name).parts or name.startswith('/'):
        raise ValueError(name)
    if name.lower() in seen:
        raise ValueError('Duplicate path '+name)
    seen.add(name.lower())
    z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED if compress else 0, compresslevel=5 if compress else None)

def include(path, prefix):
    with ZipFile(path) as archive:
        for entry in archive.infolist():
            n = entry.filename
            if entry.is_dir() or n=='python313._pth':
                continue
            data=archive.read(entry)
            add(prefix+n,data)
            if n.startswith('pywin32_system32/') and n.endswith('.dll'):
                add(n.split('/')[-1],data)

output=Path('dist/offline.zip')
with ZipFile(output,'w') as z:
    runtime=source/'runtime.zip'
    verify(runtime.read_bytes(),'9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38')
    include(runtime,'')
    add('python313._pth',b'python313.zip\n.\npackages\npackages\\win32\npackages\\win32\\lib\npackages\\pywin32_system32\napp\n')
    lock=Path('portable/windows.lock').read_text().splitlines()
    wheels={hashlib.sha256(f.read_bytes()).hexdigest():f for f in (source/'wheels').glob('*.whl')}
    for line in lock:
        name,digest=line.split(' --hash=sha256:')
        include(wheels[digest],'packages/')
    with ZipFile(source/'release111/PhD-Pilot-English-base.en.zip') as pack:
        for name,(_,digest) in SPEECH_FILES.items():
            add('models/base.en/'+name,verify(pack.read('base.en/'+name),digest),False)
        add('notices/Whisper.txt',pack.read('LICENSE-Whisper.txt'))
    for name,digest in [('model_quantized.onnx','afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'),
                        ('tokenizer.json','da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0')]:
        add('models/minilm/'+name,verify((source/'PhDPilotCommunity/models/minilm'/name).read_bytes(),digest))
    for name in ['GPL-3.0-only.txt','LGPL-3.0-only.txt']:
        add('notices/'+name,(source/name).read_bytes())
    add('notices/MiniLM.txt',b'Xenova/all-MiniLM-L6-v2, Apache 2.0, unchanged ONNX and tokenizer files\nhttps://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9\nSee packages/packaging-26.4.dist-info/licenses/LICENSE.APACHE\n')
    add('offline.marker',b'1.2.0')
with ZipFile(output) as check:
    if check.testzip(): raise ValueError('ZIP check failed')
    print(len(seen),output.stat().st_size,sum(e.file_size for e in check.infolist()))
