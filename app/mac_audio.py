"""Core Audio capture through a dedicated BlackHole 2ch virtual input."""
def loopback(device):
    return device['name'].strip().casefold()=='blackhole 2ch' and device['maxInputChannels']==2

def devices(pa):
    audio=pa.PyAudio()
    try:
        outputs,inputs=[],[]
        for i in range(audio.get_device_count()):
            d=audio.get_device_info_by_index(i)
            if not d['maxInputChannels']:
                continue
            if loopback(d):
                outputs.append((d['name'],i,False))
            elif 'blackhole' not in d['name'].casefold():
                inputs.append((d['name'],i,False))
        return outputs,inputs
    finally:
        audio.terminate()

def playback(audio):
    dest=audio.get_default_output_device_info()
    if not dest['maxOutputChannels'] or 'blackhole' in dest['name'].casefold():
        raise ValueError('请先将系统输出设为耳机和 BlackHole 组成的多输出设备。')
    return dest
