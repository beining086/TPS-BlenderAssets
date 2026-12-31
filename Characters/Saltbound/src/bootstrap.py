"""Create missing output folders and populate empty input slots from the V1 tree.
An unpacked V2 source archive already contains its own mesh and texture inputs.
"""
from pathlib import Path
import json,shutil
import numpy as np
from rig import joints
for name in ('work','work/inputs','work/hero','work/attack','work/qa','work/player','work/fall/demo',
             'UE5/Textures','UE5/Mesh','UE5/Animations','UE5/Docs','UE5/Optional_LODs','RootMotion/Docs','Cinematic','StartsStops/Docs','work/bridges'):
    Path(name).mkdir(parents=True,exist_ok=True)
def provision(source,dest):
    if dest.is_file():return
    if not source.is_file():raise FileNotFoundError(f'Required input {dest} not found. Use the V2 source archive or generate {source} first.')
    shutil.copyfile(source,dest)
provision(Path('../work/sculpt.npz'),Path('work/sculpt.npz'))
provision(Path('../UE5/Mesh/SK_Saltbound.fbx'),Path('work/inputs/SK_Saltbound_V1.fbx'))
for k in ['BaseColor','Normal','ORM']:
    dest=Path('UE5/Textures/T_Saltbound_'+k+'.png')
    provision(Path('..')/dest,dest)
mesh=np.load('work/sculpt.npz')
assert list(mesh['names'])==list(joints())
assert mesh['F'].shape==(100406,3) and len(mesh['P'])==51628
assert mesh['G'].shape==(51628,40) and np.max(abs(mesh['G'].sum(1)-1))<.001
assert np.count_nonzero(mesh['G'],axis=1).max()<=4
gait=Path('work/inputs/gaits_v1.npz')
if not gait.is_file() and Path('../work/poses.npz').is_file():
    originals=np.load('../work/poses.npz')
    meta=json.loads(Path('../work/poses.json').read_text())
    names=['Walk','Limp','Run']
    np.savez(gait,**{k:originals[k] for k in names})
    gait.with_suffix('.json').write_text(json.dumps({k:meta[k] for k in names},indent=2,ensure_ascii=False))
print('Inputs ready. Mesh, weights and rig match the original Saltbound Skeleton.')
