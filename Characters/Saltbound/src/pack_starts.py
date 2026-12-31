"""Validate the four optional starts/stops and their actual UE playback recipe."""
from pathlib import Path
import os,json,csv,hashlib,re,zipfile
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from routes import KEYS,bridge,make_route
from support import Motion,Skin,curve

base=Path('StartsStops')
docs=base/'Docs'
read=json.loads((docs/'Readback.json').read_text())
check=json.loads((docs/'MotionCheck.json').read_text())
meta=json.loads(Path('work/poses.json').read_text())
assert read['all_frames_checked'] and read['library_checked'] and read['compared_with_source']
assert read['compared_with_in_place_endpoints'] and read['fps']==30 and read['animation_count']==4
assert read['bones']==40 and read['root_bone']=='root' and 'ufbx' in read['second_reader']
prefix='AS_Saltbound_RM_'
assert set(prefix+k for k in KEYS)==set(read['clips'])==set(p.stem for p in (base/'Animations').glob('*.fbx'))
assert set(KEYS)==set(check['transitions'])
soles=Skin('work/sculpt.npz')
limit=max(m['frames'] for m in read['clips'].values())
rows=[['Name']+[f'{t/30:.7f}'.rstrip('0').rstrip('.') for t in range(limit)]]
records={}
for k in KEYS:
    info,pose,d=bridge(k)
    data=check['transitions'][k]
    actual=read['clips'][prefix+k]
    n=info['frames']
    for f in ('frames','source','target','source_frame','target_frame'):
        assert info[f]==data[f]==actual[f],(k,f)
    assert actual['steps']==info['steps'] and abs(actual['distance_cm']-d[-1])<.001
    for phase in ('entry','exit'):
        assert data[phase]['max_head_or_tip_gap_cm']<.002
        assert data[phase]['max_pose_gap_deg']<.002
    for reader in ('blender','ufbx','library'):
        z=actual[reader]
        assert z['max_armature_object_matrix_change']<.00001
        for key in ('max_root_error_cm','max_root_error_deg','max_head_error_cm','max_tail_error_cm',
                    'max_unrooted_bone_error_deg','source_phase_error_cm','source_phase_error_deg',
                    'target_phase_error_cm','target_phase_error_deg'):
            assert z[key]<.002,(reader,k,key,z[key])
    speed=np.asarray(info['speed_cm_s'])
    assert len(speed)==n and min(speed)>=-.0001 and min(np.diff(d))>-.001
    assert abs(speed[0]-meta[info['source']]['speed_cm_s'])<.001
    assert abs(speed[-1]-meta[info['target']]['speed_cm_s'])<.001
    # Speed is reported at the keys. Position is the actual, exported root path.
    assert np.max(abs(np.diff(d)-(speed[1:]+speed[:-1])/60.))<.001
    rec={k:v for k,v in info.items() if k not in ('qa','speed_cm_s','key','fps','frame_origin')}
    rec.update(fbx=prefix+k+'.fbx',duration_sec=round((n-1)/30,7),
               source_sec=round((rec['source_frame']-1)/30,7),target_sec=round((rec['target_frame']-1)/30,7))
    records[k]=rec
    signals={'Travel':d,'Remaining':d[-1]-d,'Speed':speed}
    m=Motion(k,pose,dict(frames=n,loop=False),soles)
    m.delta[:,1]=-d
    for side in ('l','r'):
        lock,pivot,_,_=curve(m,side)
        signals['Lock_'+side.upper()]=lock
        signals['Pivot_'+side.upper()]=pivot
    for signal,v in signals.items():
        assert np.isfinite(v).all()
        y=np.pad(v,(0,limit-len(v)),mode='edge')
        rows.append([k+'_'+signal]+[f'{x:.6f}'.rstrip('0').rstrip('.') if abs(x)>5.e-7 else '0' for x in y])
    print(k,'speed',speed[0],speed[-1],'cm/s ; duration',rec['duration_sec'],'s ; travel',rec['distance_cm'],'cm')
assert sum(record['frames'] for record in records.values())==read['frame_count']
assert len(rows)==29 and all(len(row)==limit+1 for row in rows)
assert len({r[0] for r in rows})==len(rows)
with (docs/'Movement.csv').open('w',encoding='utf8',newline='') as f:
    csv.writer(f,lineterminator='\n').writerows(rows)
play={}
for name in ('Walk','Run'):
    r,p,o=make_route(name)
    play[name]=dict(frames=r['frames'],forward_cm=round(float(-o[-1,1]),4),segments=r['segments'])
layout=dict(frame_origin=1,fps=30,bones=40,root_motion=True,clips=records,
    preview=dict(shared_endpoint='Sample shared endpoint once, then advance by 1/30 sec.',routes=play))
(docs/'Playback.json').write_text(json.dumps(layout,indent=2,ensure_ascii=False)+'\n')
files=['Animations/'+prefix+k+'.fbx' for k in KEYS]
files+=['README_zh.md',read['library_name'],'Docs/Readback.json','Docs/MotionCheck.json','Docs/Playback.json','Docs/Movement.csv']
contents={f:(base/f).read_bytes() for f in files}
guide=contents['README_zh.md'].decode()
for url in re.findall(r'\]\(([^)]+)\)',guide):
    if '://' not in url:
        assert url in contents or url=='Docs/SHA256.json',url
for k,m in records.items():
    for pattern in (m['source']+' F'+str(m['source_frame']),m['target']+' F'+str(m['target_frame']),m['fbx'],f"{m['distance_cm']:.2f}"):
        assert pattern in guide,(k,pattern)
sums={f:hashlib.sha256(v).hexdigest() for f,v in sorted(contents.items())}
contents['Docs/SHA256.json']=(json.dumps(sums,indent=2)+'\n').encode()
(docs/'SHA256.json').write_bytes(contents['Docs/SHA256.json'])
name='Saltbound_V2_StartsStops'
tmp=Path('work')/(name+'.zip')
with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p,content in sorted(contents.items()):z.writestr(name+'/'+p,content)
with zipfile.ZipFile(tmp) as z:
    assert z.testzip() is None and len(z.namelist())==len(contents)
    for p,content in contents.items():assert z.read(name+'/'+p)==content
print(tmp.name,len(contents),'entries',tmp.stat().st_size,'bytes')
os.replace(tmp,tmp.name)
