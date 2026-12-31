import os,sys
sys.path.insert(0,'work/deps')
os.environ['MESA_SHADER_CACHE_DIR']=os.path.abspath('work/')
import moderngl as gl
from pyglm import glm
from PIL import Image
import numpy as np
from scipy.sparse import csr_matrix
import cv2
V=glm.vec3
vs="""#version 330
in vec3 P;
in vec3 N;
in vec2 uv;
uniform mat4 MVP;
uniform mat4 light;
out vec3 normal;
out vec3 pos;
out vec2 tex;
out vec3 shad;
void main(){
gl_Position=MVP*vec4(P,1);
normal=N;pos=P;tex=uv;shad=(light*vec4(P,1)).xyz*.5+.5;
}"""
fs="""#version 330
in vec3 normal;
in vec3 pos;
in vec2 tex;
in vec3 shad;
out vec4 fragColor;
uniform vec3 cam;
uniform vec3 L;
uniform vec3 side;
uniform vec3 look;
uniform sampler2D albedo;
uniform sampler2D bump;
uniform sampler2D orm;
uniform sampler2DShadow shadow;
uniform vec2 screen;
float visibility(){
 float z=0.;
 float bias=.00045+.0003*(1.-dot(normal,L));
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
 z+=texture(shadow,vec3(shad.xy+vec2(i,j)*.00065,shad.z-bias));
 if(any(greaterThan(abs(shad.xy-.5),vec2(.496))))return 1.;
 return z/9.;
}
vec3 mapNormal(vec3 n,vec3 q){
 vec3 x=dFdx(pos),y=dFdy(pos);
 vec2 a=dFdx(tex),b=dFdy(tex);
 vec3 xx=cross(y,n),yy=cross(n,x);
 vec3 T=xx*a.x+yy*b.x;
 vec3 B=xx*a.y+yy*b.y;
 float z=inversesqrt(max(1.e-9,max(dot(T,T),dot(B,B))));
 return normalize(mat3(T*z,B*z,n)*q);
}
vec3 direct(vec3 C, vec3 N, vec3 V,vec3 l,vec3 r,float rough,float metal){
 float nl=clamp(dot(N,l),0.,1.);
 float nv=max(dot(N,V),.02);
 vec3 h=normalize(l+V);
 float nh=max(dot(N,h),0.);
 float vh=max(dot(h,V),0.);
 float a=pow(rough,4.);
 float k=pow(1.+rough,2.)/8.;
 float D=a/pow(nh*nh*(a-1.)+1.,2.);
 vec3 F=mix(vec3(.035),C,metal)+(1.-mix(vec3(.035),C,metal))*pow(1.-vh,5.);
 vec3 spec=(D*F)/max(.01,4.*mix(nv,1.,k)*mix(nl,1.,k));
 return ((1.-metal)*C+spec)*nl*r;
}
float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
void main(){
 vec3 V=normalize(cam-pos);
 float s=visibility();
 vec2 st=gl_FragCoord.xy/screen-.5;
 float dist=length(st*vec2(screen.x/screen.y,1.));
 vec3 bg=vec3(.118,.16,.168)*(.33+.74*exp(-3.*dist*dist))+vec3(.028,.034,.037);
 float noise=hash(gl_FragCoord.xy)-.5;
 if(tex.x<0.){
    float radius=length(pos.xy);
    vec3 floorCol=vec3(.175,.205,.21)*(.57+.37*s)*(.68+.32*smoothstep(5.,80.,radius))*(.88+.12*noise);
    vec3 c=mix(bg,floorCol,exp(-pow(.006*radius,2.)));
    fragColor=vec4(c+noise*.012,1);return;
 }
 vec3 c=pow(texture(albedo,tex).rgb,vec3(2.2));
 vec3 M=texture(orm,tex).xyz;
 vec3 B=(texture(bump,tex).rgb*2.-1.)*vec3(1.,-1.,1.);
 vec3 nf=normalize(normal);
 vec3 n=mapNormal(nf,B);
 float rough=clamp(M.y,.29,.97);
 vec3 color=(vec3(.155,.18,.204)+vec3(.108,.121,.127)*n.z)*c;
 color+=direct(c,n,V,L,vec3(1.86,1.66,1.45)*(.06+.94*s),rough,M.z);
 color+=direct(c,n,V,normalize(side*.86+look*.36+vec3(0,0,.23)),vec3(.39,.51,.66),rough,M.z);
 color+=direct(c,n,V,normalize(side*.6-look*.74+vec3(0,0,.5)),vec3(1.,1.64,1.9),rough,M.z);
 color+=direct(c,n,V,normalize(-side*.8-look*.7+vec3(0,0,.05)),vec3(1.22,.43,.22),rough,M.z);
 color*=M.x;
 color*=mix(.65,1.,smoothstep(.0,8.,pos.z));
 color=(color*(1.64*color+.25))/(color*(1.52*color+.61)+.185);
 color=pow(max(color,vec3(0.)),vec3(.4545));
 fragColor=vec4(color*.968+vec3(.017,.021,.025)+noise*.009,1.);
}"""
def norm(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-9)
class Studio:
 def __init__(self,res,sm=1536):
    self.res=res
    self.ctx=c=gl.create_standalone_context(backend='egl')
    c.enable(gl.DEPTH_TEST)
    self.p=p=c.program(vertex_shader=vs,fragment_shader=fs)
    self.poses=dict(np.load(os.getenv('SALT_POSES','work/poses.npz')))
    data=np.load('work/sculpt.npz')
    self.P=data['P'];self.G=csr_matrix(data['G']);self.F=f=data['F'];self.uv=uv=data['U']
    self.m=ms=sm
    self.fbo=c.simple_framebuffer(res,components=3)
    sh=c.depth_texture((ms,ms));sh.repeat_x=sh.repeat_y=False;sh.compare_func='<='
    self.sfbo=c.framebuffer(depth_attachment=sh)
    sh.use(3);p['shadow']=3
    dep=c.program(vertex_shader='#version 330\nin vec3 P; uniform mat4 light; void main(){gl_Position=light*vec4(P,1);}',fragment_shader='#version 330\nvoid main(){}')
    self.dep=dep
    self.geom=geom=c.buffer(reserve=len(f)*36,dynamic=True)
    nrm=c.buffer(reserve=len(f)*36,dynamic=True);self.nrm=nrm
    self.sv=c.vertex_array(dep,[(geom,'3f','P')])
    self.vao=c.vertex_array(p,[(geom,'3f','P'),(nrm,'3f','N'),(c.buffer(uv.tobytes()),'2f','uv')])
    self.textures=[sh]
    for i,x in enumerate(('BaseColor','Normal','ORM')):
        a=cv2.imread('UE5/Textures/T_Saltbound_'+x+'.png')
        tx=c.texture(a.shape[:2],3,a[::-1,:,::-1].tobytes());tx.build_mipmaps();tx.use(i);self.textures.append(tx)
        p[['albedo','bump','orm'][i]]=i
    if 'screen' in p:p['screen']=res
    quad=np.array([[x,y,-.11,0,0,1,-1,-1] for x,y in [(-50000,-50000),(50000,-50000),(50000,5000),(50000,5000),(-50000,5000),(-50000,-50000)]],dtype='f')
    self.quad=c.vertex_array(p,[(c.buffer(quad.tobytes()),'3f 3f 2f','P','N','uv')])
    self.last=None
 def position(self,act,frame=1):
    key=(act,frame)
    if key==self.last:return self.xyz
    if act:
        mat=self.poses[act][frame-1]
        transform=(self.G@mat.reshape(len(mat),12)).reshape(-1,3,4)
        xyz=np.einsum('ijk,ik->ij',transform[:,:,:3],self.P)+transform[:,:,3]
    else:xyz=self.P
    self.xyz=xyz;self.last=key
    F=self.F;A=xyz[F]
    N=np.cross(A[:,1]-A[:,0],A[:,2]-A[:,0])
    ns=np.stack([sum(np.bincount(F[:,j],N[:,k],minlength=len(xyz)) for j in range(3)) for k in range(3)],1)
    n=norm(ns).astype('f')
    self.geom.write(A.tobytes());self.nrm.write(n[F].tobytes())
    return xyz
 def render(self,act=None,frame=1,angle=-24,elev=6,target=(0,0,95),height=220):
    xyz=self.position(act,frame)
    w,h=self.res
    p=self.p
    a,b=np.radians([angle,elev])
    view=V(np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b))
    side=V(np.cos(a),np.sin(a),0)
    loc=V(*target)
    cam=view*600+loc
    L=glm.normalize(-.52*side+view*.72+V(0,0,.77))
    sun=V(0,-4,88)
    light=glm.ortho(-158,158,-158,158,50,660)*glm.lookAt(sun+L*355,sun,V(0,0,1))
    self.dep['light'].write(light);self.sfbo.use();self.sfbo.clear(depth=1);self.sv.render()
    self.fbo.use();self.fbo.clear(.07,.09,.1)
    D=height/2;X=D*w/h
    M=glm.ortho(-X,X,-D,D,10,8000)*glm.lookAt(cam,loc,V(0,0,1))
    p['MVP'].write(M);p['light'].write(light);p['L']=tuple(L);p['cam']=tuple(cam);p['side']=tuple(side);p['look']=tuple(view)
    self.quad.render();self.vao.render()
    return Image.frombytes('RGB',self.res,self.fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
if __name__=='__main__':
    r=Studio((678,1200))
    for i,(a,act) in enumerate([(0,None),(-45,'Idle'),(155,None),(85,'Idle')]):
        r.render(act,angle=a,elev=2).save('work/test%d.jpg'%i,quality=95)
    r.render(None,angle=-20,elev=3,target=(0,-7,181),height=65).save('work/face.jpg',quality=95)
