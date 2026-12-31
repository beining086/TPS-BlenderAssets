"""Verify the optional, separate continuous performance before delivery."""
from pathlib import Path
import json,os,hashlib,zipfile
root=Path('Cinematic')
report=json.loads((root/'Readback.json').read_text())
data=json.loads((root/'Take.json').read_text())
assert report['all_frames_checked'] and report['compared_with_source']
assert report['frame_count']==data['count']==654 and report['fps']==30
assert report['animation_count']==1 and report['bones']==40
assert report['distance_cm']==data['forward_cm']==1139.2 and report['root_bone']=='root'
assert len(data['transitions'])==10 and [x['key'] for x in data['hits']]==['Swipe','Slam','Bite']
for key in ('blender','ufbx'):
    rec=report[key]
    assert rec['max_armature_object_matrix_change']<.000001
    assert rec['max_root_error_cm']<.001 and rec['max_root_error_deg']<.001
    assert rec['max_head_error_cm']<.002 and rec['max_tail_error_cm']<.002
    assert rec['max_bone_rotation_error_deg']<.002 and rec['start_error_cm']<.001
names=[data['fbx'],'Encounter_Action.blend','Take.json','Readback.json','README_zh.md']
checks={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}
(root/'SHA256.json').write_text(json.dumps(checks,indent=2)+'\n')
dest='Saltbound_V2_Encounter'
p=Path('work')/(dest+'.zip')
with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for k in [*names,'SHA256.json']:z.write(root/k,dest+'/'+k)
with zipfile.ZipFile(p) as z:
    assert z.testzip() is None
    assert len(z.namelist())==6
    for k in names:assert hashlib.sha256(z.read(dest+'/'+k)).hexdigest()==checks[k]
print(dest,len(names)+1,'files, bytes',p.stat().st_size)
os.replace(p,p.name)
