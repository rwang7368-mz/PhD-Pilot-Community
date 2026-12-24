"""Short WASAPI checks. No model, network, disk recording or default-device changes."""
from contextlib import ExitStack
import math
import sys
import speech
import mac_audio
import queue
import time

import numpy as np


def output_for(audio, selected):
    if sys.platform=='darwin':
        return mac_audio.playback(audio)
    # PortAudio exposes separate indices for a render endpoint and its loopback.
    name = selected['name'].removesuffix(' [Loopback]')
    choices = [d for d in audio.get_device_info_generator()
               if d['hostApi']==selected['hostApi'] and d['maxOutputChannels']
               and not d['isLoopbackDevice'] and d['name']==name]
    if len(choices)!=1:
        raise ValueError('无法唯一定位播放设备。请用「检测回环」测试正在播放的声音。')
    return choices[0]


def tones(rate, channels):
    # Two short, quiet notes with smooth edges. Keep the system volume untouched.
    data = np.zeros((int(1.55*rate),channels),np.float32)
    for start,freq in ((.18,550),(.86,825)):
        t = np.arange(round(.44*rate))/rate
        env = np.clip(np.minimum(t,.44-t)/.03,0,1)
        i = round(start*rate)
        data[i:i+len(t),:2] = (.055*np.sin(2*np.pi*freq*t)*env)[:,None]
    return data


def measure(raw, channels, rate, detect=False):
    x = np.frombuffer(raw,np.float32).reshape(-1,channels)
    power = np.mean(x*x,axis=0)
    channel = int(power.argmax())
    db = 10*math.log10(max(1e-10,float(power[channel])))
    note = None
    if detect and db>-65 and len(x)>1:
        wave = x[:,channel]
        spectrum = abs(np.fft.rfft(wave*np.hanning(len(wave))))**2
        peak = int(spectrum.argmax())
        if spectrum[peak]>.20*spectrum.sum():
            for hz in (550,825):
                if abs(peak*rate/len(wave)-hz)<32:
                    note = hz
    return db,note


def mic_output(audio, selected):
    pa=speech.backend()
    index,name = selected
    endpoint = audio.get_device_info_by_index(index)
    if sys.platform=='darwin':
        if not speech.valid_device(endpoint,name,True):
            raise ValueError('请刷新 BlackHole 设备。')
        return mac_audio.playback(audio)
    if (not endpoint['isLoopbackDevice'] or endpoint['name'].removesuffix(' [Loopback]')!=name
            or endpoint['hostApi']!=audio.get_host_api_info_by_type(pa.paWASAPI)['index']):
        raise ValueError('输出设备已变化，请刷新后重新选择耳机。')
    return output_for(audio,endpoint)


def speaker_bytes(samples, channels, gain):
    # Keep speech centered even when the microphone and headset have different layouts.
    output = np.zeros((len(samples),channels),np.float32)
    output[:,:2] = np.clip(samples*gain,-.55,.55)[:,None]
    return output.tobytes()


def run(kind, choice, stop, update, monitor=None):
    pa=speech.backend()
    index,name = choice
    playback = kind=='tone'
    mode, selected = monitor if kind=='mic' and monitor else ('meter',None)
    seconds = 2.6 if playback else (4 if mode=='replay' else 6)
    frames = queue.Queue(maxsize=30)

    def read(raw, count, stamp, flags):
        if not stop.is_set():
            try:
                frames.put_nowait(raw)
            except queue.Full:
                pass
        return None,pa.paComplete if stop.is_set() else pa.paContinue

    with ExitStack() as cleanup:
        audio = pa.PyAudio()
        cleanup.callback(audio.terminate)
        d = audio.get_device_info_by_index(index)
        if (not speech.valid_device(d,name,kind!='mic') or
                (sys.platform!='darwin' and d['hostApi']!=audio.get_host_api_info_by_type(pa.paWASAPI)['index'])):
            raise ValueError('设备已变化，请刷新后重新选择。')
        rate,ch = int(d['defaultSampleRate']),int(d['maxInputChannels'])
        block = rate//50 if mode=='live' else rate//25
        if mode in ('live','replay'):
            import soxr
            dest = mic_output(audio,selected)
            hz,n = int(dest['defaultSampleRate']),int(dest['maxOutputChannels'])
            recorded = []
            channel = None

            def open_output():
                stream = audio.open(format=pa.paFloat32,channels=n,rate=hz,output=True,
                                    output_device_index=dest['index'],frames_per_buffer=hz//50,
                                    start=False)
                cleanup.callback(stream.close)
                stream.start_stream()
                return stream

            if mode=='live':
                resampler = soxr.ResampleStream(rate,hz,1,dtype='float32',quality='LQ')
                out = open_output()
        src = audio.open(format=pa.paFloat32,channels=ch,rate=rate,input=True,
                         input_device_index=index,frames_per_buffer=block,
                         stream_callback=read,start=False)
        cleanup.callback(src.close)
        if playback:
            dest = output_for(audio,d)
            hz,n = int(dest['defaultSampleRate']),int(dest['maxOutputChannels'])
            signal = tones(hz,n)
            pos = 0

            def play(raw,count,stamp,flags):
                nonlocal pos
                if stop.is_set():
                    return b'',pa.paComplete
                chunk = signal[pos:pos+count]
                pos += len(chunk)
                return chunk.tobytes(),pa.paComplete if pos>=len(signal) else pa.paContinue

            out = audio.open(format=pa.paFloat32,channels=n,rate=hz,output=True,
                             output_device_index=dest['index'],frames_per_buffer=hz//25,
                             stream_callback=play,start=False)
            cleanup.callback(out.close)
        if stop.is_set():
            return '已停止测试'
        src.start_stream()
        if playback and not stop.is_set():
            out.start_stream()
        end = time.monotonic()+seconds
        hits = {550:0,825:0}
        peak = -100.
        active = 0
        while not stop.is_set() and time.monotonic()<end:
            try:
                raw = frames.get(timeout=.10)
                db,note = measure(raw,ch,rate,playback)
                if mode in ('live','replay') and not stop.is_set():
                    x = np.frombuffer(raw,np.float32).reshape(-1,ch)
                    if channel is None and db>-55:
                        channel = int(np.mean(x*x,axis=0).argmax())
                    mono = np.ascontiguousarray(x[:,channel or 0])
                    if mode=='replay':
                        recorded.append(mono)
                    else:
                        chunk = resampler.resample_chunk(mono) if rate!=hz else mono
                        if len(chunk):
                            out.write(speaker_bytes(chunk,n,.65),exception_on_underflow=False)
            except queue.Empty:
                if not src.is_active() and not stop.is_set():
                    raise ValueError('设备已中断，请刷新后重试。')
                db,note = -100,None
            peak = max(db,peak)
            active += int(db>-55)
            if note==550 or (note==825 and hits[550]>=2):
                hits[note]+=1
            update(db,max(0,math.ceil(end-time.monotonic())))
        if stop.is_set():
            return '已停止测试'
        if playback:
            if min(hits.values())>=2:
                return '已从回环检测到两声测试音。请确认声音来自所选耳机或扬声器。'
            return '回环未完整识别两声测试音。请检查静音和设备，或播放音频后点「检测回环」。'
        if active<3:
            return ('未检测到明显输入，请检查麦克风权限、静音和音量。' if kind=='mic'
                    else '未检测到明显声音。请确认播放器正在使用所选输出设备。')
        if mode=='replay':
            src.stop_stream()
            voice = np.concatenate(recorded)
            if rate!=hz:
                voice = soxr.resample(voice,rate,hz)
            if stop.is_set():
                return '已停止测试'
            out = open_output()
            gain = min(3.,.45/max(.001,float(np.max(np.abs(voice)))))
            for i in range(0,len(voice),hz//50):
                if stop.is_set():
                    return '已停止测试'
                chunk = voice[i:i+hz//50]
                out.write(speaker_bytes(chunk,n,gain),exception_on_underflow=False)
                # Negative countdown distinguishes playback from microphone input.
                update(10*math.log10(max(1e-10,float(np.mean(chunk*chunk)))),-math.ceil((len(voice)-i)/hz))
            out.stop_stream()
        result = {'live':'实时耳返结束','replay':'麦克风录音已回放'}.get(mode,'麦克风有输入')
        return (result if kind=='mic' else '回环有声音')+f' · 最高电平 {peak:.0f} dBFS'
