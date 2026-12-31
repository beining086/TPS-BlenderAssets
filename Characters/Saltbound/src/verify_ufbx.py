import subprocess,os,tempfile,json
from pathlib import Path
Path("work/qa").mkdir(parents=True,exist_ok=True)
info=json.loads(Path('UE5/Docs/Animations.json').read_text())
with tempfile.TemporaryDirectory(dir="work/qa") as temp:
    folder=Path(temp).resolve()
    (folder/"probe.gd").write_text(r"""extends SceneTree
func _init():
    call_deferred("inspect_assets")
func inspect_assets():
    var failed=false
    for path in OS.get_cmdline_user_args():
        var doc=FBXDocument.new()
        var state=FBXState.new()
        var err=doc.append_from_file(path,state)
        if err!=OK:
            print("ERROR ",path,err)
            failed=true
            continue
        var root=doc.generate_scene(state,30)
        get_root().add_child(root)
        var rigs=root.find_children("*","Skeleton3D",true,false)
        var meshes=root.find_children("*","MeshInstance3D",true,false)
        var players=root.find_children("*","AnimationPlayer",true,false)
        var result={"rigs":rigs.size(),"meshes":meshes.size(),"animations":{}}
        for rig in rigs:
            result["bones"]=rig.get_bone_count()
            result["root"]=rig.get_bone_name(0)
            result["pelvis_y"]=(rig.global_transform*rig.get_bone_global_rest(rig.find_bone("pelvis"))).origin.y
        for mesh in meshes:
            result["height"]=(mesh.global_transform*mesh.get_aabb()).size.y
        for player in players:
            for clip in player.get_animation_list():
                var anim=player.get_animation(clip)
                result["animations"][clip]=[anim.get_track_count(),anim.length,anim.track_get_key_time(0,0),anim.track_get_key_time(0,anim.track_get_key_count(0)-1)]
        print(path.get_file()," ",JSON.stringify(result))
        root.free()
    quit(int(failed))
""")
    (folder/"project.godot").write_text("config_version=5\n")
    import shutil
    for p in Path("UE5/Textures").glob("*.png"):
        shutil.copyfile(p,folder/p.name)
    homevars={k:str(folder/k) for k in ("XDG_CACHE_HOME","XDG_DATA_HOME","XDG_CONFIG_HOME")}
    for d in homevars.values():
        Path(d).mkdir()
        Path(d,".gdignore").touch()
    env=dict(os.environ,**homevars)
    resource=subprocess.run(["godot","--headless","--path",str(folder),"--import"],capture_output=True,env=env,timeout=600)
    print("resource status",resource.returncode,resource.stderr.decode()[:500])
    assert resource.returncode==0
    paths=[]
    for p in Path("UE5").glob("*/*.fbx"):
        shutil.copyfile(p,folder/p.name)
        paths.append("res://"+p.name)
    assert len(paths)==len(info)+3
    out=subprocess.run(["godot","--headless","--path",str(folder),"--script","probe.gd","--",*paths],capture_output=True,env=env)
    print(out.stderr.decode()[:900])
    assert out.returncode==0
    results={}
    for line in out.stdout.decode().splitlines():
        if ".fbx {" in line:
            stem,_,part=line.partition(".fbx ")
            results[stem]=json.loads(part)
    assert set(results)==set(info)|{"SK_Saltbound","SK_Saltbound_LOD1","SK_Saltbound_LOD2"}
    d=[]
    for stem,row in sorted(results.items()):
        assert row['rigs']==1 and row['bones']==40 and row['root']=='root' and abs(row['pelvis_y']-1.03)<.001,(stem,row)
        if stem.startswith('SK_Saltbound'):
            print(stem,row)
            assert row['meshes']==1 and abs(row['height']-2.0196)<.02 and not row['animations']
            continue
        assert row['meshes']==0 and len(row['animations'])==1
        tracks,length,start,stop=next(iter(row['animations'].values()))
        expected=(info[stem]['frames']-1)/30
        assert tracks>0 and abs(stop-start-expected)<0.0001 and abs(length-expected)<0.0001,(stem,row)
        d.append((tracks,abs(length-expected),abs(stop-start-expected)))
    print("Verified clips",len(d),"tracks min/max",min(r[0] for r in d),max(r[0] for r in d),"max difference length",max(r[1] for r in d),"max difference keyed span",max(r[2] for r in d))
    result={'reader':subprocess.run(['godot','--version'],capture_output=True).stdout.decode().strip(),'animation_count':len(info),'max_key_span_error_sec':max(r[2] for r in d),'max_duration_error_sec':max(r[1] for r in d),'files':results}
    import sys
    if len(sys.argv)>1: Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+'\n')
