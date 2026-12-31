"""Ship both a full UE import and an animation-only update. Read, validate and
hash each entry inside each archive including links to the exact deliverables.
"""
from pathlib import Path,PurePosixPath
import csv,json,hashlib,io,zipfile,re,ast,os
from PIL import Image
from sequence import keys
root=Path('UE5');docs=root/'Docs'
short=Path('work/qa/final_actions.json')
an=json.loads((docs/'Animations.json').read_text())
read=json.loads((docs/'Readback.json').read_text())
ufbx=json.loads((docs/'Ufbx.json').read_text())
data=json.loads(Path('work/poses.json').read_text())
assert data=={k.removeprefix('AS_Saltbound_'):v for k,v in an.items()}
assert read['all_frames_checked'] and read['compared_with_v1'] and read['compared_with_pose_cache']
assert len(read['clips'])==len(an)==len(data)==ufbx['animation_count']==16
assert len(ufbx['files'])==19 and ufbx['max_key_span_error_sec']<1.e-4
assert read['frame_count']==1359==sum(v['frames'] for v in data.values())
assert set(data)==set(keys)
assert all(report['samples']==an[n]['frames'] for n,report in read['clips'].items())
assert {k for k,v in data.items() if v['hits']}=={'Swipe','Slam','Bite'}
assert sum(d['loop'] for d in data.values())==9
assert not any(k.startswith(('Hit','Rise','Stagger','DeathBack')) for k in data)
assert {p.stem for p in (root/'Animations').glob('*.fbx')}==set(an)
assert len(list(root.rglob('*.fbx')))==19
assert len(list((root/'Textures').glob('*.png')))==3
assert {r['Name'] for r in csv.DictReader((docs/'ClipData.csv').open())}==set(an)
with (docs/'FootIK.csv').open(newline='') as f:
    times,*table=list(csv.reader(f))
assert times[0]=='Name' and len(table)==64 and len(times)==166
assert all(abs(i/30-float(t))<5.1e-8 for i,t in enumerate(times[1:]))
assert len(set(row[0] for row in table))==64
feet={r[0]:list(map(float,r[1:])) for r in table}
for key,meta in data.items():
    n=meta['frames']
    for kind,low in [('Lock',0),('Pivot',-1)]:
        for side in ['L','R']:
            values=feet[f'{key}_{kind}_{side}']
            assert len(values)==165 and all(low<=value<=1 for value in values)
            assert all(v==values[n-1] for v in values[n:])
            if meta['loop']:assert values[0]==values[n-1]
            if key=='DeathFront':assert not any(values)
scripts=['Import_Saltbound.py','Import_Animations_Only.py']
for s in scripts:ast.parse((root/s).read_text(),feature_version=(3,9))
for p in root.rglob('*.png'):
    with Image.open(p) as img:img.verify()
if short.is_file():
    log=json.loads(short.read_text())
    assert set(log)==set(data)
    assert sum(len(d['actual_markers']) for d in log.values())==48
    assert all(d['frames']==data[k]['frames'] and d['max_joint_error_cm']<.001 for k,d in log.items())
    (docs/'BlenderActions.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
patch_intro="""# 盐壳 · V2 动画升级包

适用于保留首版盐壳原始 Skeleton 的 UE5 项目。内含 16 条独立动画，包含 3 招攻击、8 种移动、4 种表演和 1 次死亡。网格和贴图继续使用原项目里的版本。

1. 解压整个文件夹，保留原有目录结构。
2. 按[升级指南](Docs/Upgrade_zh.md)操作。可先手工导入 Walk 测试，或在内容浏览器选择角色原来的 Skeleton 后，按说明运行[批量导入脚本](Import_Animations_Only.py)。这两条路径择一。
3. 在蓝图和蒙太奇里切换到需要的新版动作。关闭 Root Motion，更新移动速度、脚步通知和命中窗口。使用原来的播放时间或落脚点会出现错拍。

[动作清单和时长](Docs/Clips_zh.md)　·　[三招轨迹](Docs/AttackPaths.png)　·　[移动与衔接](Docs/Transitions_zh.md)　·　[脚锁曲线](Docs/FootIK_zh.md)　·　[校验值](Docs/SHA256.json)

本包不删除或覆盖首版资产。未导入过角色时，请先使用 Saltbound_V2_UE5.zip 完整包。FBX 已在 Blender 和 Godot ufbx 回读，脚本尚未在 UE 编辑器内运行。
"""
why={'Docs/Upgrade_zh.md','Docs/Clips_zh.md','Docs/Transitions_zh.md','Docs/TransitionSamples.json','Docs/Animations.json','Docs/ClipData.csv','Docs/FootIK_zh.md','Docs/FootIK.csv','Docs/AttackPaths.png','Import_Animations_Only.py'}
known=['Animations','Mesh','Optional_LODs','Textures','Docs']
def source():
    for k in ('README_zh.md',*scripts):yield k,(root/k).read_bytes()
    for d in known:
        for p in sorted((root/d).glob('*')):
            if p.is_file() and p.name!='SHA256.json':
                assert p.suffix in ('.fbx','.png','.csv','.json','.md')
                yield p.relative_to(root).as_posix(),p.read_bytes()
sha=lambda blob:hashlib.sha256(blob).hexdigest()
def checked(patch=False):
    files=dict(source())
    if patch:
        files={k:v for k,v in files.items() if k.startswith('Animations/') or k in why}
        assert why.issubset(files)
        files['README_zh.md']=patch_intro.encode()
    inventory={k:sha(v) for k,v in sorted(files.items())}
    hashes=(json.dumps(inventory,indent=2)+'\n').encode()
    files['Docs/SHA256.json']=hashes
    if not patch:(docs/'SHA256.json').write_bytes(hashes)
    dest='Saltbound_V2_'+('Animations' if patch else 'UE5')
    tmp=Path('work')/(dest+'.zip')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for k,v in sorted(files.items()):
            name=dest+'/'+k
            z.writestr(name,v,compress_type=zipfile.ZIP_STORED if k.endswith('.png') else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None
        paths=set(z.namelist());assert len(paths)==len(files)
        for k in files:
            path=dest+'/'+k;binary=z.read(path)
            if k in inventory:assert sha(binary)==inventory[k]
            if k.endswith('.md'):
                for url in re.findall(r'\]\(([^)]+)\)',binary.decode('utf-8')):
                    if '://' in url:continue
                    target=os.path.normpath(str(PurePosixPath(path).parent/url.split('#')[0]))
                    assert target in paths,(k,url)
        print(dest,'entries',len(paths),'FBX',sum(k.endswith('.fbx') for k in paths),'bytes',tmp.stat().st_size,flush=True)
    os.replace(tmp,Path(tmp.name))
if __name__=='__main__':
    checked();checked(True)
