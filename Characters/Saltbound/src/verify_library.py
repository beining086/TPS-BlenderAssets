"""Append the optional reference Action to Saltbound_V2.blend without saving."""
import sys,json
from pathlib import Path
import bpy,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from root_motion import samples,REST,BONES,BASE
from rig import joints
library=BASE/'Cinematic/Encounter_Action.blend'
name='AS_Saltbound_Encounter'
ref=np.load('work/fall/demo/scene.npz')
info=json.loads(Path('Cinematic/Take.json').read_text())
assert len(bpy.data.actions)==16
with bpy.data.libraries.load(str(library),link=False) as (src,dst):
    assert src.actions==[name] and not src.objects and not src.meshes
    dst.actions=[name]
take=bpy.data.actions[name]
assert take.library is None and len(take.pose_markers)==16
assert tuple(take.frame_range)==(1,654) and not take.use_cyclic
assert len(take.fcurves)==166
assert all(len(c.keyframe_points)==654 for c in take.fcurves)
ids=[list(joints()).index(b.name) for b in BONES]
T=ref['skin'][:,ids].astype(float); T[:,:,:,3]+=ref['offset'][:,None,:]
motion=samples(take,1,654)[:,:,:3]
delta=abs(motion-T@REST)
error=float(np.linalg.norm(delta[:,:,:,3],axis=-1).max())
assert error<.001 and delta[:,:,:,:3].max()<.00005
print('Append OK',len(take.pose_markers),'markers,',len(take.fcurves),'channels. Joint error',error,'cm')
