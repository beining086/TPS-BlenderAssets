"""UE Editor Python. Read layout.json next to this file or call place(path).
Imports references only. Creates actors in one transaction. Does not save.
"""
import json
import math
from pathlib import Path
import unreal as u


def parse(path):
    allowed = {r.get('ue_asset') for r in json.loads((Path(__file__).resolve().parent.parent/'catalog.json').read_text(encoding='utf8'))}
    data = json.loads(Path(path).read_text(encoding='utf8'))
    if data.get('format') != 'TPS-layout-v1' or not data.get('instances'):
        raise ValueError('Not a TPS layout')
    meshes = {}
    staged = []
    for row in data['instances']:
        key = row['asset']
        if not key or key not in allowed:
            raise ValueError('Unknown TPS mesh '+str(key))
        if key not in meshes:
            meshes[key] = u.load_asset(key)
            if not isinstance(meshes[key],u.StaticMesh):
                raise ValueError('Missing static mesh '+key)
        p,q,s = row['cm'],row['xyzw'],row['scale']
        if ([len(p),len(q),len(s)] != [3,4,3] or not all(math.isfinite(x) for x in p+q+s)
                or abs(sum(x*x for x in q)-1.)>.0001 or min(s)<=0):
            raise ValueError('Invalid transform '+key)
        staged.append((meshes[key],str(row['name']),u.Vector(*p),u.Quat(*q).rotator(),u.Vector(*s)))
    return staged


def place(path):
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('Stop PIE first')
    src = Path(path)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    staged = parse(src)
    folder = 'Blender/'+src.stem
    if any(str(a.get_folder_path())==folder for a in actors.get_all_level_actors()):
        raise ValueError('Folder already present. Undo the previous import or rename the layout.')
    made = []
    with u.ScopedEditorTransaction('Place TPS Blender layout') as txn:
        try:
            for mesh,name,p,r,s in staged:
                a = actors.spawn_actor_from_class(u.StaticMeshActor,p,r)
                if not a:
                    raise RuntimeError('Could not spawn '+name)
                made.append(a)
                if not a.static_mesh_component.set_static_mesh(mesh):
                    raise RuntimeError('Could not set mesh '+name)
                a.set_actor_scale3d(s)
                a.set_actor_label(name)
                a.set_folder_path(folder)
        except Exception:
            if made:
                actors.destroy_actors(made)
            txn.cancel()
            raise
    actors.set_selected_level_actors(made)
    u.log(f"Placed {len(made)} meshes in {folder}. Review collision and save manually.")


if __name__ == '__main__':
    place(Path(__file__).with_name('layout.json'))
