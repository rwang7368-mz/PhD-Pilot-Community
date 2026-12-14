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
    download()
    download('Xenova/all-MiniLM-L6-v2','minilm',['tokenizer.json','onnx/model_quantized.onnx'])
