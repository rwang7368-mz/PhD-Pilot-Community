"""Build one Universal 2 app from pinned, previously tested macOS 1.3.0 bundles."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

DIGESTS = {
    'arm64': 'b8c43b4847a818860be6420ea717cdfb70b26997dfda09c9bf8b51bc6fe13ff3',
    'x86_64': '722da987151d523399c938e5cf9349e94d39fd12f3ba73c0bdd8896ed67bbb9f',
}
NAME = 'PhD-Pilot-Community-1.3.0-macOS-'
APP = 'PhD Pilot.app'
MACH = {bytes.fromhex(x) for x in ('cffaedfe','cafebabe','cafebabf')}

def run(*args):
    subprocess.run(args, check=True)

def checksum(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def macho(p):
    with p.open('rb') as f:
        return f.read(4) in MACH

def merge(arm, intel, tmp):
    linked = 0
    for p in sorted(intel.rglob('*')):
        rel = p.relative_to(intel)
        q = arm / rel
        if p.is_symlink():
            if q.is_symlink():
                assert p.readlink() == q.readlink(),rel
            else:
                q.symlink_to(p.readlink())
        elif p.is_dir():
            q.mkdir(exist_ok=True)
        elif not q.exists():
            shutil.copy2(p,q)
        elif macho(p):
            assert macho(q),rel
            pieces=[]
            for src,arch in [(q,'arm64'),(p,'x86_64')]:
                archs=subprocess.check_output(['lipo','-archs',src],text=True).split()
                assert arch in archs,(src,archs)
                if len(archs)>1:
                    dest=tmp/('thin-'+arch)
                    run('lipo',src,'-thin',arch,'-output',dest)
                    src=dest
                pieces.append(src)
            fat=tmp/'fat'
            run('lipo','-create',*pieces,'-output',fat)
            shutil.copymode(q,fat)
            fat.replace(q)
            linked+=1
        elif str(rel) not in ('Resources/base_library.zip','Resources/numpy-2.5.5.dist-info/RECORD',
                               'Resources/numpy-2.5.5.dist-info/WHEEL','_CodeSignature/CodeResources'):
            assert checksum(p)==checksum(q),rel
    assert linked>100
    print('Merged native libraries:',linked,flush=True)

def main():
    out = Path('dist/universal')
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir='dist') as temp:
        root=Path(temp)
        for arch,sha in DIGESTS.items():
            archive=Path('inputs')/(NAME+arch+'.zip')
            assert checksum(archive)==sha,arch
            run('ditto','-x','-k',archive,root/arch)
            binary=root/arch/APP/'Contents/MacOS/PhDPilot'
            binary.rename(binary.with_name('PhDPilot-'+arch))
        app=root/'arm64'/APP
        contents=app/'Contents'
        merge(contents,root/'x86_64'/APP/'Contents',root)
        binary=contents/'MacOS/PhDPilot'
        run('xcrun','clang','-Os','-arch','x86_64','-arch','arm64','-mmacosx-version-min=11.0',
            'portable/universal.c','-o',binary)
        run('lipo',binary,'-verify_arch','arm64','x86_64')
        run('codesign','--force','--deep','--sign','-','--timestamp=none',app)
        run('codesign','--verify','--deep','--strict','--verbose=2',app)
        dest=out/(NAME+'universal2.zip')
        run('ditto','-c','-k','--sequesterRsrc','--keepParent',app,dest)
        digest=checksum(dest)
        dest.with_suffix('.zip.sha256').write_text(digest+'  '+dest.name+'\n')
        print(dest,digest)

if __name__=='__main__':
    main()
