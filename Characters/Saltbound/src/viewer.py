"""Build a self-contained offline reviewer from final Blender action samples.
Handedness, skeletal order, frame indices and units stay identical to our
authoring rig. The viewer switches to local-quaternion interpolation between
baked frames, so elbow, finger and boot segment lengths never scale.
"""
from pathlib import Path
import base64,json,numpy as np,subprocess,gzip,sys,math
from scipy.spatial.transform import Rotation
from sequence import shots,keys
from framing import DIRECTIONS
from rig import joints
from stage import fragment
from support import curve,Motion,Skin
home=Path('src/player')
folder=Path('work/player')
folder.mkdir(exist_ok=True,parents=True)
subprocess.run(['bash',str(home/'convert.sh')],check=True)
def encode(d):return base64.b64encode(d).decode('ascii')
def make():
    g=np.load('work/sculpt.npz')
    P,F,G,U,N=[g[k] for k in ('P','F','G','U','names')]
    P=P.astype(float)
    normals=np.zeros_like(P)
    a,b,c=P[F[:,0]],P[F[:,1]],P[F[:,2]]
    n=np.cross(b-a,c-a)
    for i in range(3):np.add.at(normals,F[:,i],n)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1.e-12)
    # UV seams are preserved, with the same smooth normals at each side.
    data=np.column_stack((F.ravel(),np.round(U.reshape(-1,2)*65535))).astype('u4')
    vert,tris=np.unique(data,axis=0,return_inverse=True)
    ids=vert[:,0]
    ib=np.argsort(-G,axis=1,kind='stable')[:,:4]
    weights=np.take_along_axis(G,ib,axis=1)
    assert np.allclose(weights.sum(1),1,atol=1.e-6)
    quant=np.rint(weights*65535).astype('i4')
    quant[:,0]+=65535-quant.sum(axis=1,dtype='i4')
    assert quant.min()>=0 and quant.max()<=65535
    chunks=[]
    def put(arr,kind):
        binary=np.ascontiguousarray(arr,dtype=np.dtype(kind).newbyteorder('<')).tobytes()
        chunks.append(binary)
    put(P[ids],'f4');put(np.rint(normals[ids]*32767),'i2')
    put(vert[:,1:],'u2');put(ib[ids],'u1');put(quant[ids],'u2')
    if len(ids)%2:put([0],'u2')
    put(tris,'u4')
    bones=joints();names=list(bones)
    assert list(N)==names
    sk=[[k,names.index(par) if par else -1,*h,*t] for k,(h,t,par) in bones.items()]
    pose=np.load('work/poses.npz');meta=json.loads(Path('work/poses.json').read_text())
    info=dict(skeleton=sk,vc=len(ids),fc=len(F),animations=[],order=keys,app='Saltbound 02')
    assert set(pose.files)==set(meta)==set(keys)
    boots=Skin('work/sculpt.npz')
    def footing(record,baked,delta=None,finish=None):
        motion=Motion(record['key'],baked,record,boots)
        if delta is not None:motion.delta=delta
        signals=[]
        for side in ['l','r']:
            lock,pivot,_,_=curve(motion,side)
            if finish is not None:
                lock[finish:]=0
                pivot[finish:]=0
            signals.extend((lock,pivot))
        record['contact']=np.round(np.stack(signals,axis=1),3).tolist()
    maxdev=0.
    for shot in shots:
        name=shot.key
        rec=meta[name].copy()
        skin=pose[name].astype('f8')
        world=[];local=[];heads=[]
        for j,(k,par,*_) in enumerate(sk):
            h=np.array(bones[k][0],float)
            rot=Rotation.from_matrix(skin[:,j,:,:3])
            world.append(rot)
            rel=world[par].inv()*rot if par!=-1 else rot
            local.append(rel.as_quat(canonical=True))
            if j==1 or par==-1:
                point=skin[:,j]@np.r_[h,1.]
            else:
                point=heads[par]+world[par].apply(h-np.array(sk[par][2:5]))
            heads.append(point)
            target=skin[:,j]@np.r_[bones[k][1],1.]
            test=point+rot.apply(np.subtract(bones[k][1],h))
            maxdev=max(maxdev,np.linalg.norm(target-test,axis=1).max())
        put(np.concatenate((heads[1],np.stack(local,axis=1).reshape(len(skin),-1)),axis=1),'f4')
        special={
            'Swipe':(-19,9,-5,-32,92,245,235),
            'Bite':(35,9,0,-50,94,237,187),
            'Slam':(-53,8,0,-60,120,300,248),
            'DeathFront':(-53,18,0,-56,81,255,249),
            'TurnL':(39,10,0,-12,92,228,190),
            'TurnR':(-41,10,0,-12,92,228,190),
            'Run':(-51,7,0,-24,89,217,183),
            'Walk':(-35,7,0,-16,93,222,161),
            'Limp':(-29,9,0,-21,92,221,170),
            'StrafeL':(5,10,1,-20,92,225,174),
            'StrafeR':(-8,9,0,-18,92,224,179),
            'Idle':(-23,6,0,-18,95,217,156),
            'Alert':(-29,7,0,-18,97,236,198),
            'Haul':(34,8,0,-36,94,221,173),
            'Search':(-23,9,0,-24,93,219,185)}
        rec.update(key=name,group=shot.group,note=shot.mark,view=special.get(name,(-33,7,0,-18,93,224,171)),direction=DIRECTIONS.get(name,[0,0]))
        # Fixed framing covers all four camera presets in desktop and portrait.
        wh={'Swipe': (269, 225), 'Slam': (234, 307), 'Bite': (218, 241), 'Walk': (219, 226), 'Limp': (227, 223), 'Run': (203, 218), 'Backpedal': (180, 225), 'StrafeL': (169, 229), 'StrafeR': (200, 220), 'TurnL': (216, 218), 'TurnR': (189, 212), 'Idle': (133, 224), 'Search': (216, 223), 'Haul': (186, 232), 'Alert': (209, 228), 'DeathFront': (304, 267)}[name]
        a,e,x,y,z,h,w=rec['view']
        rec['view']=(a,e,x,y,z,max(h,wh[1]/1.03),max(w,wh[0]))
        paths=[]
        if rec['hits']:
            a,b=rec['hits'][0]
            for k in (['jaw'] if name=='Bite' else ['talon_1_r','talon_2_r','talon_3_r']):
                tip=skin[:,names.index(k)]@np.r_[bones[k][1],1.]
                paths.append(np.round(tip[a-1:b],3).tolist())
        rec['paths']=paths
        footing(rec,pose[name])
        info['animations'].append(rec)
    route=Path('work/fall/demo')
    sheet=json.loads((route/'scene.json').read_text())
    chain=np.load(route/'scene.npz')
    skin=chain['skin'].astype('f8')
    labels=sheet['frames']
    assert len(labels)==len(skin)==654
    local=[];world=[]
    for j,(k,par,*_) in enumerate(sk):
        rot=Rotation.from_matrix(skin[:,j,:,:3])
        world.append(rot)
        rel=world[par].inv()*rot if par!=-1 else rot
        local.append(rel.as_quat(canonical=True))
    centers=skin[:,1]@np.r_[bones['pelvis'][0],1.]
    put(np.concatenate((centers,np.stack(local,axis=1).reshape(len(skin),-1)),axis=1),'f4')
    stages=[[keys.index(row['key']),round(row['frame'],3),
             keys.index(row['to']) if row['to'] else -1,
             round(row['to_frame'] or 0,3),round(row['alpha'],4),
             round(float(-chain['offset'][i,1]),4),round(row['speed'],2)] for i,row in enumerate(labels)]
    rec=dict(key='Encounter',label='连续演示',note='连续衔接 · 含过渡锁脚',group='衔接演示',
       frames=len(skin),speed_cm_s=0,yaw_deg=0,loop=False,direction=[0,-1],
       view=[-32,8,0,0,0,252,251],demo=stages,steps=[],hits=[],paths=[])
    for hit in sheet['hits']:
        a,b=hit['start'],hit['end']
        rec['hits'].append([a,b])
        paths=[]
        for k in (['jaw'] if hit['key']=='Bite' else ['talon_1_r','talon_2_r','talon_3_r']):
            tip=skin[:,names.index(k)]@np.r_[bones[k][1],1.]
            paths.append(np.round(tip[a-1:b],3).tolist())
        rec['paths'].append(paths)
    finish=next(i for i,row in enumerate(labels) if row['key']=='DeathFront' or row['to']=='DeathFront')
    footing(rec,chain['skin'],chain['offset'],finish)
    info['demo']=rec
    # Optional takeoffs and braking are shown in context. The original
    # 16-item list stays identical to the standalone UE5 animation package.
    info['routes']=[]
    if '--base-only' not in sys.argv:
        from routes import make_route
        for style in ['Walk','Run']:
            extra,skin,offset=make_route(style)
            local=[];world=[]
            for j,(k,par,*_) in enumerate(sk):
                rot=Rotation.from_matrix(skin[:,j,:,:3].astype('f8'))
                world.append(rot)
                rel=world[par].inv()*rot if par!=-1 else rot
                local.append(rel.as_quat(canonical=True))
            centers=skin[:,1]@np.r_[bones['pelvis'][0],1.]
            put(np.concatenate((centers,np.stack(local,axis=1).reshape(len(skin),-1)),axis=1),'f4')
            footing(extra,skin,offset)
            info['routes'].append(extra)
            print(style,'takeoff and stop',len(skin),'samples',-offset[-1,1],'cm')
    assert maxdev<.002,maxdev
    content=gzip.compress(b''.join(chunks),compresslevel=6,mtime=0)
    print('Vertex count',len(ids),'Face count',len(F),'Raw size',sum(map(len,chunks)), 'Compressed',len(content),'Worst reconstruction error (cm)',float(maxdev))
    (folder/'scene.gz').write_bytes(content)
    (folder/'info.json').write_text(json.dumps(info,ensure_ascii=False,separators=(',',':')))
if '--shell' not in sys.argv:make()
s=(home/'template.html').read_text()
webfs=fragment.replace('#version 330','#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2DShadow;')
textures=['data:image/webp;base64,'+encode((folder/(k+'.webp')).read_bytes()) for k in ('BaseColor','Normal','ORM')]
for key,val in [
        ('CSS',(home/'player.css').read_text()),('JS',(home/'player.js').read_text()),
        ('DATA',(folder/'info.json').read_text()),('FRAGMENT',webfs),
        ('GEOM',encode((folder/'scene.gz').read_bytes())),('MAPS',json.dumps(textures))]:
    assert '%'+key+'%' in s,key
    s=s.replace('%'+key+'%',val)
assert 'http://' not in s and 'https://' not in s
dest=Path('Saltbound_V2_Viewer.html')
(folder/'latest.html').write_text(s)
if '--test' not in sys.argv:dest.write_text(s)
print(dest,len(s.encode()))
