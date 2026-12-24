"""WASAPI capture, frame-level Silero VAD and incremental Whisper decoding."""
import os
import sys
import mac_audio
import queue
import threading
from collections import deque
from pathlib import Path

import numpy as np

from core import MODELS, ROOT

_dlls = []


def cuda_paths():
    if _dlls:
        return
    for path in (ROOT/'models'/'cuda'/'nvidia').glob('*/bin'):
        _dlls.append(os.add_dll_directory(str(path)))
        os.environ['PATH'] = str(path)+os.pathsep+os.environ['PATH']


def backend():
    if sys.platform=='darwin':
        import pyaudio as pa
    else:
        import pyaudiowpatch as pa
    return pa

def valid_device(d,name,remote):
    if sys.platform=='darwin':
        return d['name']==name and d['maxInputChannels']>0 and mac_audio.loopback(d)==remote
    return d['name'].removesuffix(' [Loopback]')==name and d['isLoopbackDevice']==remote

def devices():
    pa=backend()
    if sys.platform=='darwin':
        return mac_audio.devices(pa)
    p = pa.PyAudio()
    try:
        api = p.get_host_api_info_by_type(pa.paWASAPI)['index']
        try:
            default = p.get_default_wasapi_loopback()['index']
        except Exception:
            default = -1
        outputs, inputs = [], []
        for d in p.get_device_info_generator():
            if d['hostApi'] != api or not d['maxInputChannels']:
                continue
            name = d['name'].replace(' [Loopback]', '')
            if d['isLoopbackDevice']:
                outputs.append((name, d['index'], d['index']==default))
            else:
                inputs.append((name, d['index'], False))
        return outputs, inputs
    finally:
        p.terminate()


class Decoder:
    def __init__(self, cpu=False):
        if not cpu:
            cuda_paths()
        from faster_whisper import WhisperModel
        self.device = 'CPU' if cpu else 'CUDA'
        self.model = WhisperModel(str(MODELS/'base.en'), device='cpu' if cpu else 'cuda',
                                  compute_type='int8' if cpu else 'float16', cpu_threads=4,
                                  local_files_only=True)
        self.decode(np.zeros(16000, dtype=np.float32))

    def decode(self, x):
        segments, _ = self.model.transcribe(x, language='en', beam_size=1, temperature=0,
            hotwords=getattr(self,'hotwords',None),
            without_timestamps=True, condition_on_previous_text=False, max_new_tokens=120)
        return ' '.join(s.text.strip() for s in segments if s.no_speech_prob < .86).strip()


def load_decoder(cpu=False):
    cpu=cpu or sys.platform=='darwin'
    if not cpu:
        try:
            return Decoder()
        except Exception:
            pass
    return Decoder(True)


class Splitter:
    """A new VAD state for each input. The session itself is shared."""
    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.vad = get_vad_model().session
        self.h = self.c = np.zeros((1,1,128),np.float32)
        self.ctx = np.zeros(64, np.float32)
        self.pre = deque(maxlen=7)
        self.frames = []
        self.quiet = self.active = 0

    def feed(self, x):
        out,self.h,self.c = self.vad.run(None,dict(input=np.r_[self.ctx,x][None,:],h=self.h,c=self.c))
        self.ctx = x[-64:].copy()
        speech = out.item()>.40
        if not self.frames and not speech:
            self.pre.append(x)
            return
        if not self.frames:
            self.frames = list(self.pre)
            self.pre.clear()
        self.frames.append(x)
        self.quiet = 0 if speech else self.quiet+1
        self.active += int(speech)
        n = len(self.frames)
        if self.quiet>=16 or n>=560:
            result = (np.concatenate(self.frames),True) if self.active>=5 else None
            self.frames = []
            self.active = self.quiet = 0
            return result
        if n>=24 and (n-24)%27==0 and self.active>=5 and self.quiet<9:
            return np.concatenate(self.frames),False


def capture(selected, decoder, stop, send):
    pa=backend()
    import soxr
    audio = pa.PyAudio()
    audio_q = queue.Queue(maxsize=220)
    jobs = queue.Queue(maxsize=12)
    streams, states = [], {}
    overflow = threading.Event()

    def callback(who):
        def push(raw, frames, t, status):
            try:
                audio_q.put_nowait((who,raw))
            except queue.Full:
                overflow.set()
            return None, pa.paComplete if stop.is_set() else pa.paContinue
        return push

    def decode():
        try:
            while not stop.is_set():
                try:
                    who,x,final = jobs.get(timeout=.15)
                except queue.Empty:
                    continue
                if not final and not jobs.empty():
                    continue
                text = decoder.decode(x)
                if text and not stop.is_set():
                    send('final' if final else 'partial',(who,text))
        except Exception as e:
            send('fault',f'转写中断 · {type(e).__name__}')
            stop.set()

    worker = threading.Thread(target=decode,daemon=True)
    try:
        for who, index, expected in selected:
            d = audio.get_device_info_by_index(index)
            if not valid_device(d,expected,who=='对方'):
                raise RuntimeError('设备已变化，请刷新')
            rate,n = int(d['defaultSampleRate']),int(d['maxInputChannels'])
            states[who] = [n,soxr.ResampleStream(rate,16000,1,dtype='float32',quality='LQ'),
                           Splitter(),np.array([],np.float32),0]
            streams.append(audio.open(format=pa.paFloat32,channels=n,rate=rate,input=True,
                                      input_device_index=index,frames_per_buffer=rate//25,
                                      stream_callback=callback(who),start=False))
        worker.start()
        for s in streams:
            s.start_stream()
        send('active',decoder.device)
        while not stop.is_set():
            if overflow.is_set() or not all(s.is_active() for s in streams):
                raise RuntimeError('设备中断或处理超时，请刷新并重新开始')
            try:
                who,raw = audio_q.get(timeout=.2)
            except queue.Empty:
                continue
            st = states[who]
            n,resampler,splitter,rest,tick = st
            samples = np.frombuffer(raw,np.float32).reshape(-1,n).mean(axis=1)
            if tick%5==0:
                send('level',(who,min(100,int(np.sqrt(np.mean(samples*samples))*650))))
            st[4] += 1
            x = np.r_[rest,resampler.resample_chunk(samples)]
            i = 0
            while i+512<=len(x):
                piece = splitter.feed(x[i:i+512].copy())
                i += 512
                if piece is not None:
                    waveform,final = piece
                    if final or jobs.empty():
                        jobs.put_nowait((who,waveform,final))
            st[3]=x[i:]
    finally:
        stop.set()
        for s in streams:
            s.close()
        audio.terminate()
        if worker.is_alive():
            worker.join(5)
