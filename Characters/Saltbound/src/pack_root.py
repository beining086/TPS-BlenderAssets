"""Pack only the 8 optional root-driven locomotion variants."""
from pathlib import Path
import os,hashlib,json,zipfile,re,io
root=Path('RootMotion')
docs=root/'Docs'
motion=json.loads((docs/'RootMotion.json').read_text())
report=json.loads((docs/'Readback.json').read_text())
catalog=json.loads(Path('UE5/Docs/Animations.json').read_text())
required={'AS_Saltbound_RM_'+k for k in 'Walk Limp Run Backpedal StrafeL StrafeR TurnL TurnR'.split()}
assert set(motion['clips'])==set(report['clips'])==required=={p.stem for p in root.glob('Animations/*.fbx')}
assert report['all_frames_checked'] and report['compared_with_in_place']
assert report['frame_count']==538 and report['animation_count']==8 and report['bones']==40
assert report['root_bone']=='root' and report['fps']==30
for name,clip in motion['clips'].items():
    row=report['clips'][name]
    original=catalog[clip['source']]
    assert clip['source']==row['source'] and clip['frames']==row['frames']
    for k in ('frames','steps','speed_cm_s','yaw_deg','loop'):assert original[k]==clip[k]
    for read in ('blender','ufbx'):
        q=row[read]
        assert q['max_armature_object_matrix_change']<1e-5
        assert q['max_root_error_cm']<.001 and q['max_root_error_deg']<.001
        assert q['max_unrooted_bone_error_cm']<.0002 and q['max_unrooted_bone_error_deg']<.0002
        assert q['unrooted_loop_error_cm']<.001 and q['unrooted_loop_error_deg']<.001
assert sum(x['qa']['flat_stance_count'] for x in motion['clips'].values())==28
assert max(x['qa']['flat_stance_max_excursion_cm'] for x in motion['clips'].values())<.11
files={p.relative_to(root).as_posix():p.read_bytes() for p in root.glob('Animations/*.fbx')}
for k in ('README_zh.md','Docs/RootMotion.json','Docs/Readback.json'):
    files[k]=(root/k).read_bytes()
for k in ['FootIK_zh.md','FootIK.csv']:
    content=(Path('UE5/Docs')/k).read_bytes()
    (docs/k).write_bytes(content)
    files['Docs/'+k]=content
for k,b in files.items():
    if not k.endswith('.md'):continue
    for url in re.findall(r'\]\(([^)]+)\)',b.decode()):
        if '://' not in url:assert (Path(k).parent/url).as_posix() in files,url
checks={k:hashlib.sha256(v).hexdigest() for k,v in sorted(files.items())}
files['Docs/SHA256.json']=(json.dumps(checks,indent=2)+'\n').encode()
(docs/'SHA256.json').write_bytes(files['Docs/SHA256.json'])
dest='Saltbound_V2_RootMotion'
out=Path('work')/(dest+'.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for k,b in sorted(files.items()):z.writestr(dest+'/'+k,b)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None and len(z.namelist())==len(files)
    for k,v in files.items():assert z.read(dest+'/'+k)==v
print(dest,len(files),'entries, bytes',out.stat().st_size)
os.replace(out,out.name)
