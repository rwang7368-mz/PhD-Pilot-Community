"""Offline self-test. Uses no credentials, microphone or personal databases."""
import sys
import os
import tempfile
from pathlib import Path

def block_network(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto'):
        raise RuntimeError('Network disabled for offline check')

sys.addaudithook(block_network)
os.environ['QT_QPA_PLATFORM']='offscreen'
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA']=tmp
    import desktop,core,speech,get_model
    import win32cred,pyaudiowpatch,soxr,onnxruntime,faster_whisper,docx,openpyxl,pypdf
    from unittest.mock import patch
    from faster_whisper.vad import get_vad_model
    import numpy as np
    assert core.BUNDLED and get_model.speech_present()
    for name,(size,digest) in get_model.SPEECH_FILES.items():
        assert get_model.valid_file(core.MODELS/'base.en'/name,size,digest)
    assert get_vad_model().session
    decoder=speech.load_decoder(True)
    assert not decoder.decode(np.zeros(32000,dtype=np.float32))
    idx=core.Index([(1,'What is a baseline?','Example')])
    idx.build()
    assert idx.matrix.shape==(1,384)
    app=desktop.QApplication([])
    with patch.object(core,'keyring',return_value=''),patch.object(speech,'devices',return_value=([],[])),patch.object(desktop.pilot,'async_run',lambda f:f()):
        w=desktop.DeepPilot(Path(tmp))
        assert list(w.technical.catalog.packs)==[desktop.technical.subjects.GENERAL]
        print('General library only',flush=True)
        w.show()
        w.show_startup_guide()
        app.processEvents()
        assert w.guide.isVisible()
        w.guide.skip.click()
        w.goto(2)
        w.cpu.setChecked(True)
        w.preheat.click()
        w.pump()
        assert w.decoder.device=='CPU' and not w.stop_event
        w.close()
    print('PASS offline runtime, English CPU decoder, VAD, MiniLM, UI, guide and warm-up')
