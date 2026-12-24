# Run from repository root. Use isolated build inputs, never bundle user data.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files,copy_metadata
root=Path(SPECPATH).parent
data=[(str(root/'app'/name),'.') for name in ('10-rocket.ico','cfd_cards.json','checked.svg','down.svg')]
data+=[(str(root/'LICENSE'),'.'),(str(root/'licenses'),'licenses'),(str(root/'THIRD_PARTY_NOTICES.md'),'.')]
models=root/'build'/'mac-inputs'/'PhDPilotCommunity'/'models'
for name in ('base.en/config.json','base.en/tokenizer.json','base.en/vocabulary.txt','base.en/model.bin',
             'minilm/model_quantized.onnx','minilm/tokenizer.json'):
    data.append((str(models/name),'models/'+name.split('/')[0]))
data+=collect_data_files('faster_whisper')+copy_metadata('faster-whisper')
a=Analysis([str(root/'app'/'desktop.py')],pathex=[str(root/'app')],datas=data,
           hiddenimports=['keyring.backends.macOS','pyaudio','certifi','onnxruntime','tokenizers'],
           excludes=['win32cred','pyaudiowpatch','torch','tkinter'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='PhDPilot',console=False,strip=False,upx=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='PhDPilot')
app=BUNDLE(coll,name='PhD Pilot.app',bundle_identifier='io.github.rwang7368-mz.phdpilot.community',
           version='1.3.0',icon=str(root/'docs'/'rocket.png'),
           info_plist={'NSMicrophoneUsageDescription':'采集你选定的 BlackHole 系统音频和可选麦克风，用于本地英文转写或设备测试。',
                       'NSHighResolutionCapable':True,'CFBundleShortVersionString':'1.3.0'})
