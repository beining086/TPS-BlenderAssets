"""Review stage. Tracking floor and contact shadows use the actual actor transform."""
import studio
from studio import *
from math import sin,cos,radians,tan,atan
import rig
fragment=studio.fs
fragment=fragment.replace('uniform vec2 screen;', '''uniform vec2 screen;
uniform vec2 offset;
uniform vec2 heading;
uniform vec4 occluder[13];
float rnd(vec2 p){
    vec3 p3=fract(p.xyx*vec3(.1031,.1030,.0973));
    p3+=dot(p3,p3.yzx+33.33);
    return fract((p3.x+p3.y)*p3.z);
}
float value(vec2 p){
 vec2 K=floor(p);
 vec2 v=fract(p);v=v*v*(3.-2.*v);
 return mix(mix(rnd(K),rnd(K+vec2(1,0)),v.x),mix(rnd(K+vec2(0,1)),rnd(K+vec2(1)),v.x),v.y);
}
float paint(float val,float width){
 float ed=max(fwidth(val),.14);
 return 1.-smoothstep(width-.55*ed,width+.55*ed,abs(val));
}
''')
a=fragment.index('    float radius=length(pos.xy);')
b=fragment.index(' vec3 c=pow(texture(albedo',a)
fragment=fragment[:a]+'''    vec2 W=mat2(heading.x,heading.y,-heading.y,heading.x)*pos.xy+offset;
    float radius=length(pos.xy*vec2(.9,.84));
    vec2 pixel=max(fwidth(W),vec2(.01));
    float grain=rnd(floor(W*3.));
    float blemish=.62*value(W*.037)+.27*value(W*.12)+.11*value(W*.67);
    float cloudy=value(W*.008);
    vec3 base=vec3(.184,.213,.221)*(.79+.23*blemish+.19*cloudy+.055*grain);
    vec2 cell=abs(mod(W+50.,100.)-50.);
    vec2 g=1.-smoothstep(vec2(.22)-pixel*.5,vec2(.22)+pixel*.5,cell);
    base*=1.-max(g.x,g.y)*.24;
    vec2 edge=abs(mod(W+50.55,100.)-50.);
    vec2 h=1.-smoothstep(vec2(.15)-pixel*.5,vec2(.15)+pixel*.5,edge);
    base*=1.+max(h.x,h.y)*.09;
    float worn=smoothstep(.16,.66,blemish+.1*(grain-.5));
    float sill=min(1.,paint(abs(W.x)-96.,1.2)+paint(abs(W.x)-99.6,.28));
    float central=paint(W.x,.46)*step(11.,mod(W.y,20.));
    vec2 tick=abs(mod(W+12.5,25.)-12.5);
    float markers=step(85.,abs(W.x))*step(abs(W.x),93.)*paint(tick.y,.58);
    float zones=max(sill,markers)*worn;
    base=mix(base,vec3(.55,.398,.22),.6*zones);
    base=mix(base,vec3(.30,.35,.36),.72*central*worn);
    float AO=0.;
    for(int i=0;i<13;i++){
       vec4 blob=occluder[i];
       float z=clamp(blob.z,0.,75.);
       vec2 delta=pos.xy-blob.xy;
       float r=blob.w+z*.48;
       AO+=exp2(-2.2*dot(delta,delta)/(r*r)-.114*z);
    }
    float falloff=exp(-radius*.0014);
    vec3 floorCol=base*(.46+.54*s)*exp2(-.36*AO)*(.92+.17*falloff);
    floorCol=mix(floorCol,vec3(.097,.131,.15),.28*(1.-falloff));
    vec3 env=vec3(.047,.066,.08)+vec3(.064,.092,.103)*exp(-3.1*dist*dist);
    vec3 c=mix(env,floorCol,exp(-pow(radius*.0032,2.)));
    fragColor=vec4(c+noise*.007,1);return;
 }
''' + fragment[b:]
fragment=fragment.replace('vec3(.118,.16,.168)*(.33+.74*exp(-3.*dist*dist))+vec3(.028,.034,.037)','vec3(.047,.066,.08)+vec3(.064,.092,.103)*exp(-3.1*dist*dist)')
fragment=fragment.replace('*.00065','*.00077').replace('vec3(1.,1.64,1.9)','vec3(.98,1.57,1.9)').replace('vec3(1.22,.43,.22)','vec3(1.52,.5,.23)')
fragment=fragment.replace(' if(tex.x<0.)',' if(tex.x<0.)')
class Stage(Studio):
    def __init__(self,res,sm=1920,samples=4):
        orig=studio.fs
        studio.fs=fragment
        super().__init__(res,sm)
        studio.fs=orig
        self.multisample=self.ctx.simple_framebuffer(res,components=3,samples=samples) if samples else None
        self.bones=rig.joints()
        sky=self.ctx.program(vertex_shader='''#version 330
        void main(){vec2 p=vec2((gl_VertexID << 1)&2,gl_VertexID & 2);
            gl_Position=vec4(p*2.-1.,.9999998,1);}''',fragment_shader='''#version 330
        uniform vec2 size;
        out vec4 color;
        void main(){
            vec2 p=(gl_FragCoord.xy-size*.5)/size.y;
            float h=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5;
            color=vec4(vec3(.047,.066,.08)+vec3(.064,.092,.103)*exp(-3.1*dot(p,p))+h*.007,1);
        }''')
        sky['size']=res
        self.sky=self.ctx.vertex_array(sky,[])
        self.names=list(self.bones)
        self.shadows=[('foot_r',.1,12,12),('ball_r',.4,3,10),('foot_l',.1,12,12),('ball_l',.4,3,10),
            ('thigh_r',1,8,13),('thigh_l',1,8,13),('spine_02',.6,14,27),('pelvis',.1,11,25),
            ('lowerarm_r',.7,8,14),('talon_3_r',.8,5,14),('lowerarm_l',.8,4,13),('head',.5,9,15),('spine_01',.25,30,48)]
    def draw(self,act,frame,angle=-24,elev=8,target=(0,-20,95),height=223,offset=(0,0),turn=0,dist=770):
        # Model remains in authored coordinates while actor travel moves floor
        # and viewing azimuth through the inverse of the actor's transform.
        xyz=self.position(act,frame)
        p=self.p;w,h=self.res
        p['heading']=(cos(radians(turn)),sin(radians(turn)))
        p['offset']=offset
        shadow=[]
        for k,t,r,sz in self.shadows:
            A,B,_=self.bones[k]
            v=[x+(y-x)*t for x,y in zip(A,B)]+[1]
            x,y,z=self.poses[act][frame-1,self.names.index(k)]@v
            shadow.append((x,y,z-r,sz))
        p['occluder'].write(np.asarray(shadow,dtype='f').tobytes())
        a,b=np.radians([angle-turn,elev])
        view=V(sin(a)*cos(b),-cos(a)*cos(b),sin(b))
        side=V(cos(a),sin(a),0)
        loc=V(*target)
        cam=view*dist+loc
        L=glm.normalize(-.52*side+view*.72+V(0,0,.77))
        sun=V(0,-30,103)
        light=glm.ortho(-175,175,-175,175,34,710)*glm.lookAt(sun+L*375,sun,V(0,0,1))
        self.dep['light'].write(light);self.sfbo.use();self.sfbo.clear(depth=1);self.sv.render()
        f=self.multisample or self.fbo;f.use();f.clear(.052,.067,.08)
        M=glm.perspective(2*atan(.5*height/dist),w/h,2,25000)*glm.lookAt(cam,loc,V(0,0,1))
        p['MVP'].write(M);p['light'].write(light);p['L']=tuple(L);p['cam']=tuple(cam);p['side']=tuple(side);p['look']=tuple(view)
        self.sky.render(vertices=3);self.quad.render();self.vao.render()
        if self.multisample:self.ctx.copy_framebuffer(self.fbo,f)
        return Image.frombytes('RGB',self.res,self.fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
if __name__=='__main__':
    import time
    os.environ.setdefault('SALT_POSES','work/attack/poses.npz')
    r=Stage((780,740),1728)
    st=time.perf_counter()
    for a,t,k in ((0,23,'Swipe'),(-64,25,'Swipe'),(0,42,'Slam'),(-73,42,'Slam'),(-11,25,'Bite'),(73,25,'Bite')):
        r.draw(k,t,a,10,(0,-40,95),219).save(f'work/attack/{k}{a}.jpg',quality=96)
    print('seconds',time.perf_counter()-st)
