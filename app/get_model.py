"""Download the English CTranslate2 model and check LFS SHA256."""
import hashlib
import json
from pathlib import Path
import shutil
import time
from http.client import IncompleteRead
from urllib.request import urlopen

from core import ROOT
REPO = 'Systran/faster-whisper-base.en'


# File sizes and SHA-256 of the verified English checkpoint. No metadata or
# retrieval-model request is needed when installing speech from the desktop.
REVISION = '3d3d5dee26484f91867d81cb899cfcf72b96be6c'
SPEECH_FILES = {
    'config.json': (2227, 'f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb'),
    'tokenizer.json': (2128466, '929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df'),
    'vocabulary.txt': (422309, 'ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf'),
    'model.bin': (145216508, '2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef'),
}


def speech_present():
    folder = ROOT / 'models' / 'base.en'
    try:
        return all((folder / n).stat().st_size == size for n, (size, _) in SPEECH_FILES.items())
    except OSError:
        return False


def install_speech(report, cancel):
    from tempfile import NamedTemporaryFile
    folder = ROOT / 'models' / 'base.en'
    folder.mkdir(parents=True, exist_ok=True)
    total = sum(size for size, _ in SPEECH_FILES.values())
    done = 0
    for name, (size, expected) in SPEECH_FILES.items():
        if cancel.is_set():
            return
        dest = folder / name
        if dest.is_file() and dest.stat().st_size == size:
            with dest.open('rb') as current:
                if hashlib.file_digest(current, 'sha256').hexdigest() == expected:
                    done += size
                    report(done, total)
                    continue
        url = f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}'
        for attempt in range(3):
            if cancel.is_set():
                return
            tmp = None
            try:
                digest = hashlib.sha256()
                count = 0
                with urlopen(url + ('?download=true' if attempt == 1 else ''), timeout=45) as src:
                    with NamedTemporaryFile(dir=folder, delete=False, suffix='.part') as out:
                        tmp = Path(out.name)
                        while chunk := src.read(512 * 1024):
                            if cancel.is_set():
                                return
                            count += len(chunk)
                            if count > size:
                                raise OSError('Unexpected model size')
                            digest.update(chunk)
                            out.write(chunk)
                            report(done + count, total)
                if count != size or digest.hexdigest() != expected:
                    raise OSError('Model checksum mismatch')
                tmp.replace(dest)
                done += size
                break
            except (OSError, IncompleteRead):
                if attempt == 2:
                    raise
                cancel.wait(1)
            finally:
                if tmp:
                    tmp.unlink(missing_ok=True)


def download(repo=REPO, folder='base.en', names=('config.json','tokenizer.json','vocabulary.txt','model.bin')):
    target = ROOT / 'models' / folder
    target.mkdir(parents=True, exist_ok=True)
    with urlopen('https://huggingface.co/api/models/'+repo+'?blobs=true', timeout=30) as response:
        info = json.load(response)
    files = {x['rfilename']: x for x in info['siblings']}
    for name in names:
        entry = files[name]
        dest = target / Path(name).name
        def valid(p):
            if not p.exists() or p.stat().st_size != entry['size']:
                return False
            if 'lfs' in entry:
                return hashlib.sha256(p.read_bytes()).hexdigest() == entry['lfs']['sha256']
            return hashlib.sha1(b'blob %d\0' % p.stat().st_size + p.read_bytes()).hexdigest() == entry['blobId']
        if valid(dest):
            continue
        print('Downloading', name, entry['size'], flush=True)
        tmp = dest.with_suffix('.part')
        url='https://huggingface.co/'+repo+'/resolve/'+info['sha']+'/'+name
        for attempt in range(3):
            try:
                with urlopen(url+('?download=true' if attempt==1 else ''),timeout=60) as stream, tmp.open('wb') as handle:
                    shutil.copyfileobj(stream, handle)
                if valid(tmp):
                    break
            except (OSError,IncompleteRead):
                pass
            if attempt==2:
                raise SystemExit(f'{name} 下载或校验失败。请检查网络与磁盘空间后重试，已校验文件会保留。')
            time.sleep(2)
        tmp.replace(dest)
    print('verified', info['sha'])


if __name__ == '__main__':
    import threading
    install_speech(lambda done, total: print(f"Speech {done}/{total}", flush=True), threading.Event())
    download('Xenova/all-MiniLM-L6-v2','minilm',['tokenizer.json','onnx/model_quantized.onnx'])
