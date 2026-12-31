import json,re
from pathlib import Path
qa=Path('work/qa')
docs=Path('UE5/Docs')
info=json.loads((docs/'Animations.json').read_text())
v=json.loads((qa/'final_Readback.json').read_text())
u=json.loads((qa/'final_ufbx.json').read_text())
a=json.loads((qa/'final_actions.json').read_text())
assert set(v['clips'])==set(info)=={'AS_Saltbound_'+k for k in a}
assert set(u['files'])==set(info)|{'SK_Saltbound','SK_Saltbound_LOD1','SK_Saltbound_LOD2'}
assert v["all_frames_checked"] and v["compared_with_pose_cache"] and v["compared_with_v1"]
assert v['animation_count']==u['animation_count']==len(info)==16
assert v['frame_count']==sum(t['frames']for t in info.values())==sum(t['samples']for t in v['clips'].values())
assert all(v['clips'][k]['frames']==t['frames'] and v['clips'][k]['samples']==t['frames'] for k,t in info.items())
assert sum(t['loop'] for t in info.values())==9
u={'reader_name':'Godot FBXDocument (ufbx)','height_unit':'m','time_unit':'s',
   'animation_fields':['track_count','duration_sec','track_0_first_key_sec','track_0_last_key_sec'],**u}
u['files']=dict(sorted(u['files'].items()))
for name,report in [('Readback',v),('Ufbx',u)]:
    text=json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    assert not re.search(r'(/workspace|/home/|/tmp/|/root/|[a-zA-Z]:[/\\]|file://)',text)
    assert '/' not in text and '\\' not in text
    f=docs/(name+'.json')
    f.write_text(text,encoding='utf-8')
    assert json.loads(f.read_text())==report
    print(f.name,len(text))
print('FBX',v['frame_count'],'frames, max joint position',max(c['max_joint_position_error_cm'] for c in v['clips'].values()),'cm, rotation',max(c['max_joint_rotation_error_deg'] for c in v['clips'].values()),'deg, V1',max(c['v1_max_vertex_delta_cm'] for c in v['clips'].values()),'cm')
print('Loop endpoints max difference',max(c['loop_max_bone_gap_cm']for c in v['clips'].values() if c['loop']))
print('Lowest',min((c['lowest_vertex_cm'],name,c['lowest_frame']) for name,c in v['clips'].items()))
print('UFBX',u['reader'],'files',len(u['files']),'max key span difference',u['max_key_span_error_sec'])
print('Action markers',sum(len(c['actual_markers'])for c in a.values()))
