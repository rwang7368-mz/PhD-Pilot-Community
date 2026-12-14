"""Download the English CTranslate2 model and check LFS SHA256."""
import hashlib
import json
from pathlib import Path
import shutil
import time
from http.client import IncompleteRead
from urllib.request import urlopen

from core import ROOT, MODELS, BUNDLED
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
    folder = (MODELS if BUNDLED else ROOT / 'models') / 'base.en'
    try:
        return all((folder / n).stat().st_size == size for n, (size, _) in SPEECH_FILES.items())
    except OSError:
        return False


def valid_file(path, size, expected):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == expected


def import_speech(archive, report, cancel, status):
    """Read only the four expected files. Check the entire set before replacing any file."""
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile
    folder = (MODELS if BUNDLED else ROOT / 'models') / 'base.en'
    folder.mkdir(parents=True, exist_ok=True)
    total = sum(size for size, _ in SPEECH_FILES.values())
    done = 0
    with ZipFile(archive) as z, TemporaryDirectory(dir=folder) as staging:
        for name, (size, digest) in SPEECH_FILES.items():
            status('离线校验 · ' + name)
            info = z.getinfo('base.en/' + name)
            if info.file_size != size:
                raise ValueError(name)
            tmp = Path(staging) / name
            with z.open(info) as src, tmp.open('wb') as out:
                while chunk := src.read(512 * 1024):
                    if cancel.is_set():
                        return
                    out.write(chunk)
                    done += len(chunk)
                    report(done, total)
            if not valid_file(tmp, size, digest):
                raise ValueError(name)
        if cancel.is_set():
            return
        for name, (size, digest) in SPEECH_FILES.items():
            dest = folder / name
            if not valid_file(dest, size, digest):
                (Path(staging) / name).replace(dest)


def install_speech(report, cancel, status=lambda text: None):
    from urllib.request import Request
    from urllib.error import HTTPError
    from http.client import HTTPException
    folder = (MODELS if BUNDLED else ROOT / 'models') / 'base.en'
    folder.mkdir(parents=True, exist_ok=True)
    total = sum(size for size, _ in SPEECH_FILES.values())
    done = 0
    for index, (name, (size, expected)) in enumerate(SPEECH_FILES.items(), 1):
        if cancel.is_set():
            return
        dest = folder / name
        stage = f'{index}/{len(SPEECH_FILES)} · {name}'
        status(stage + ' · 检查本地文件')
        if valid_file(dest, size, expected):
            done += size
            report(done, total)
            continue
        url = f'https://huggingface.co/{REPO}/resolve/{REVISION}/{name}'
        tmp = folder / (name + '.part')
        for attempt in range(3):
            if cancel.is_set():
                return
            count = tmp.stat().st_size if tmp.is_file() else 0
            if count >= size:
                if valid_file(tmp, size, expected):
                    tmp.replace(dest)
                    break
                tmp.unlink()
                count = 0
            status(f'{stage} · 正在连接 Hugging Face（{attempt+1}/3）')
            headers = {'Range': f'bytes={count}-'} if count else {}
            request = Request(url + ('?download=true' if attempt == 1 else ''), headers=headers)
            try:
                with urlopen(request, timeout=15) as src:
                    if src.status == 206:
                        span = src.headers.get('Content-Range', '')
                        if not span.startswith(f'bytes {count}-') or not span.endswith(f'/{size}'):
                            raise OSError('Invalid range')
                    elif src.status == 200:
                        count = 0
                    else:
                        raise OSError('Invalid response')
                    status(stage + (' · 断点续传' if count else ' · 下载中'))
                    if cancel.is_set():
                        return
                    with tmp.open('ab' if count else 'wb') as out:
                        last = 0
                        while not cancel.is_set():
                            chunk = src.read1(64 * 1024)
                            if not chunk:
                                break
                            count += len(chunk)
                            if count > size:
                                raise OSError('Unexpected model size')
                            out.write(chunk)
                            now = time.monotonic()
                            if now-last >= 0.25 or count == size:
                                report(done + count, total)
                                last = now
                if cancel.is_set():
                    return
                if count != size:
                    raise OSError('Incomplete download')
                status(stage + ' · 正在核对 SHA-256')
                if not valid_file(tmp, size, expected):
                    tmp.unlink()
                    raise OSError('Model checksum mismatch')
                tmp.replace(dest)
                break
            except (OSError, HTTPException) as exc:
                if cancel.is_set():
                    return
                if isinstance(exc, HTTPError) and exc.code == 416:
                    tmp.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                status(f'{stage} · 连接或校验失败，正在重试（{attempt+2}/3）')
                cancel.wait(1)
        done += size
        report(done, total)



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
