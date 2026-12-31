"""Build Saltbound V2 upgrade and all-in-one archives with per-file checksums."""
from pathlib import Path
import argparse,ast,json,os,posixpath,re,hashlib,zipfile

sha=lambda b:hashlib.sha256(b).hexdigest()
EXTRAS={'RootMotion':'Docs/SHA256.json','StartsStops':'Docs/SHA256.json','Cinematic':'SHA256.json'}
VIDEOS=('Gait','Motion','Attacks','StartsStops')
ACTIONS=('IdleToWalk','WalkToIdle','IdleToRun','RunToIdle')
DEST='Saltbound_V2'

def module(root,inventory,files):
    source=Path(root)
    manifest=json.loads((source/inventory).read_text())
    actual={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    assert actual==set(manifest)|{inventory},(root,actual^set(manifest))
    assert not any(p.startswith(('/', '.')) or '..' in p.split('/') for p in actual)
    for p in actual:
        path=source/p
        assert not path.is_symlink()
        if p!=inventory:assert manifest[p]==sha(path.read_bytes()),p
        files[path.as_posix()]=path

def upgrade_base(files):
    if not Path(DEST+'_Animations.zip').exists():
        from package import checked
        checked(True)
    with zipfile.ZipFile(DEST+'_Animations.zip') as archive:
        assert archive.testzip() is None
        sub={i.split('/',1)[1]:archive.read(i) for i in archive.namelist() if not i.endswith('/')}
    manifest=json.loads(sub['Docs/SHA256.json'])
    assert len(sub)==28 and set(manifest)==set(sub)-{'Docs/SHA256.json'}
    for p,h in manifest.items():
        assert sha(sub[p])==h,p
        if p!='README_zh.md':assert sha((Path('UE5')/p).read_bytes())==h,p
    for p,v in sub.items():files['UE5/'+p]=v
    files['README.md']=Path('README_Update_zh.md')

def payload(entry):
    return entry if isinstance(entry,bytes) else entry.read_bytes()

def verify_paths(files):
    assert len(set(k.casefold() for k in files))==len(files)
    for n,x in files.items():
        assert not any(q in ('','..','.') for q in n.split('/')) and '\\' not in n and ':' not in n
        if n.endswith('.py'):ast.parse(payload(x).decode('utf8'),n)
        if n.endswith('.md'):
            for url in re.findall(r'\]\(([^)]+)\)',payload(x).decode()):
                if '://' in url:continue
                link=posixpath.normpath(posixpath.join(posixpath.dirname(n),url.split('#')[0]))
                assert link in files,(n,url,link)

def source(files):
    def add(name):
        p=Path(name)
        assert p.is_file() and not p.is_symlink(),p
        files[p.as_posix()]=p
    for k in ('README.md','README_Update_zh.md','BUILD_zh.md','requirements.txt',DEST+'.blend',DEST+'_Viewer.html'):
        add(k)
    for p in sorted(Path('src').rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts:
            assert p.suffix in ('.py','.css','.js','.html','.sh'),p
            add(p)
    for name in ('sculpt.npz','inputs/SK_Saltbound_V1.fbx','inputs/gaits_v1.npz','inputs/gaits_v1.json',
                 'poses.npz','poses.json','fall/demo/scene.npz','fall/demo/scene.json',
                 'attack/poses.json','attack/poses.npz','attack/poses60.npz',
                 'qa/Contents.json','fall/check60/summary.json','player/verified.json'):
        add('work/'+name)
    for k in ACTIONS:
        for ext in ('.npz','.json'):add('work/bridges/'+k+ext)
    checker=json.loads(Path('work/qa/Contents.json').read_text())
    assert len(checker['files'])==32
    for k,r in checker['files'].items():
        assert r['sha256']==sha(payload(files[k]))
    test=json.loads(Path('work/player/verified.json').read_text())
    assert test['samples']==4749 and not test['errors'] and not test['requests']
    assert sha(payload(files[DEST+'_Viewer.html']))==test['sha256']
    assert set(test['clips'])=={k.removeprefix('AS_Saltbound_') for k in json.loads(Path('UE5/Docs/Animations.json').read_text())}|{'Encounter','RouteWalk','RouteRun'}
    for k in VIDEOS:
        data=Path('work/qa')/(k+'_movie.json')
        add(data)
        video=DEST+'_'+k+'.mp4'
        add(video)
        assert json.loads(data.read_text())['sha256']==sha(payload(files[video]))

def build(only=False):
    name=DEST+'_Upgrade' if only else DEST
    filename=DEST+('_Upgrade.zip' if only else '_Complete.zip')
    entries={"Import_RootMotion.py":Path("Import_RootMotion.py")}
    for target,manifest in EXTRAS.items():module(target,manifest,entries)
    if only:upgrade_base(entries)
    else:
        module('UE5','Docs/SHA256.json',entries)
        source(entries)
    verify_paths(entries)
    assert not any(k.endswith('.zip') or '__pycache__' in k or k.startswith(('work/film','src/yard/')) for k in entries)
    models=[k for k in entries if k.endswith('.fbx') and not k.startswith('work/')]
    assert len(models)==(29 if only else 32)
    assert not any('HitReact' in k or 'DeathBack' in k or 'Stagger' in k for k in models)
    assert sum('Death' in n for n in models)==1
    checks={n:sha(payload(x)) for n,x in sorted(entries.items())}
    entries['SHA256.json']=(json.dumps(checks,indent=2,ensure_ascii=False)+'\n').encode()
    staging=Path('work')/filename
    with zipfile.ZipFile(staging,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for k,x in sorted(entries.items()):
            flag=zipfile.ZIP_STORED if k.endswith(('.mp4','.png','.blend')) else zipfile.ZIP_DEFLATED
            z.writestr(name+'/'+k,payload(x),compress_type=flag)
    with zipfile.ZipFile(staging) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(entries)
        assert json.loads(z.read(name+'/SHA256.json'))==checks
        for k,h in checks.items():assert sha(z.read(name+'/'+k))==h,k
    staging.replace(filename)
    print(filename,len(entries),'files,',len(models),'FBX,',Path(filename).stat().st_size,'bytes',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upgrade',action='store_true')
    parser.add_argument('--check',action='store_true',help='verify the unpacked files in the current folder')
    args=parser.parse_args()
    if args.check:
        checks=json.loads(Path('SHA256.json').read_text())
        for k,h in checks.items():
            assert not k.startswith('/') and '..' not in k.split('/') and ':' not in k and '\\' not in k
            assert sha(Path(k).read_bytes())==h,k
        print(len(checks),'files verified.')
    else:
        build(True)
        if not args.upgrade:build()
