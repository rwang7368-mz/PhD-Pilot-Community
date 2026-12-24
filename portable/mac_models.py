"""Prepare only the public, verified model assets for the macOS app."""
import hashlib
from pathlib import Path
import sys
import threading
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'app'))
import core
import get_model

def check(folder):
    for name,(size,digest) in get_model.SPEECH_FILES.items():
        if not get_model.valid_file(folder/'base.en'/name,size,digest):
            raise ValueError('Check failed: '+name)
    for name,digest in [('model_quantized.onnx','afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'),
                        ('tokenizer.json','da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0')]:
        if hashlib.sha256((folder/'minilm'/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Check failed: '+name)

if __name__=='__main__':
    try:
        check(core.MODELS)
    except (ValueError,OSError):
        if core.BUNDLED:
            raise
        get_model.install_speech(lambda n,total:None,threading.Event())
        get_model.download('Xenova/all-MiniLM-L6-v2','minilm',['tokenizer.json','onnx/model_quantized.onnx'])
    check(core.MODELS)
    print('English and MiniLM models verified')
