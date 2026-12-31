'use strict';
(async function player(){
const $=id=>document.getElementById(id), $$=s=>Array.from(document.querySelectorAll(s));
const canvas=$('scene'), stage=$('stage'), ann=$('overlay'), painter=ann.getContext('2d');
const info=JSON.parse($('config').textContent), bones=info.skeleton, clips=info.animations;
const routes=info.routes||[];
const clamp=(a,b,c)=>Math.max(b,Math.min(c,a)), sin=Math.sin,cos=Math.cos,rad=Math.PI/180;
const mul=(a,b)=>[a[0]*b,a[1]*b,a[2]*b], add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]], sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], normal=a=>mul(a,1/Math.sqrt(Math.max(1e-16,dot(a,a)))), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const apply=(m,v)=>[m[0]*v[0]+m[4]*v[1]+m[8]*v[2]+m[12],m[1]*v[0]+m[5]*v[1]+m[9]*v[2]+m[13],m[2]*v[0]+m[6]*v[1]+m[10]*v[2]+m[14]];
const gl=canvas.getContext('webgl2',{alpha:false,depth:true,antialias:true,stencil:false,preserveDrawingBuffer:false,powerPreference:'high-performance'});
if(!gl)throw Error('当前浏览器未能开启 WebGL 2。请使用启用图形加速的新版 Chrome、Edge 或 Safari 在本机打开此 HTML，或播放同目录的动作视频。');
if(!window.DecompressionStream)throw Error('请用支持 DecompressionStream 的新版浏览器打开该文件。');
function program(vs,fs){
    const prog=gl.createProgram();
    for(const [t,source] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
        const sh=gl.createShader(t);gl.shaderSource(sh,source);gl.compileShader(sh);
        if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
        gl.attachShader(prog,sh);gl.deleteShader(sh);
    }
    gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));
    const uniforms=new Map();
    return {use:()=>gl.useProgram(prog),loc:(k)=>{
        if(!uniforms.has(k))uniforms.set(k,gl.getUniformLocation(prog,k));
        return uniforms.get(k);
    }};
}
const shaderHeader=`#version 300 es
precision highp float;
precision highp int;
`;
const attributes=`
layout(location=0) in vec3 aP;
layout(location=1) in vec3 aN;
layout(location=2) in vec2 aT;
layout(location=3) in vec4 bone;
layout(location=4) in vec4 weight;
uniform mat4 skin[40];
mat4 pose(){
    return skin[int(bone.x)]*weight.x+skin[int(bone.y)]*weight.y+
           skin[int(bone.z)]*weight.z+skin[int(bone.w)]*weight.w;
}`;
const visible=program(shaderHeader+attributes+`
uniform mat4 MVP;
uniform mat4 light;
uniform int ground;
out vec3 normal;
out vec3 pos;
out vec2 tex;
out vec3 shad;
void main(){
  if(ground>0){pos=aP;normal=vec3(0.,0.,1.);tex=vec2(-1.);}
  else {mat4 M=pose(); pos=(M*vec4(aP,1.)).xyz;normal=normalize(mat3(M)*aN);tex=aT;}
  gl_Position=MVP*vec4(pos,1.);
  shad=(light*vec4(pos,1.)).xyz*.5+.5;
}`,$('fragment').textContent);
const depthOnly=program(shaderHeader+attributes+`
uniform mat4 light;
void main(){gl_Position=light*pose()*vec4(aP,1.);}`,shaderHeader+'void main(){}');
const sky=program(shaderHeader+`
void main(){
  gl_Position=vec4(vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2))*2.-1.,.999999,1.);
}`,shaderHeader+`
uniform vec2 size;
out vec4 color;
void main(){
    vec2 p=(gl_FragCoord.xy-size*.5)/size.y;
    float h=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5;
    color=vec4(vec3(.047,.066,.08)+vec3(.064,.092,.103)*exp(-3.1*dot(p,p))+h*.007,1.);
}`);
function vBuf(slot,width,arr,type,normalized=false){
    const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);
    gl.bufferData(gl.ARRAY_BUFFER,arr,gl.STATIC_DRAW);
    gl.enableVertexAttribArray(slot);gl.vertexAttribPointer(slot,width,type,normalized,0,0);
}
const stream=Uint8Array.from(atob($('binary').textContent.trim()),c=>c.charCodeAt(0));
const buf=await new Response(new Blob([stream]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
$('binary').remove();
let byte=0;
function load(type,count){const v=new type(buf,byte,count);byte+=v.byteLength;return v;}
const n=info.vc, count=info.fc*3;
const model=gl.createVertexArray();gl.bindVertexArray(model);
vBuf(0,3,load(Float32Array,3*n),gl.FLOAT);
vBuf(1,3,load(Int16Array,3*n),gl.SHORT,true);
vBuf(2,2,load(Uint16Array,2*n),gl.UNSIGNED_SHORT,true);
vBuf(3,4,load(Uint8Array,4*n),gl.UNSIGNED_BYTE);
vBuf(4,4,load(Uint16Array,4*n),gl.UNSIGNED_SHORT,true);
byte=(byte+3)&~3;
gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());
gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,load(Uint32Array,count),gl.STATIC_DRAW);
const plane=gl.createVertexArray();gl.bindVertexArray(plane);
vBuf(0,3,new Float32Array([-9000,-9000,-.14,9000,-9000,-.14,9000,9000,-.14,-9000,-9000,-.14,9000,9000,-.14,-9000,9000,-.14]),gl.FLOAT);
gl.bindVertexArray(null);
const stride=3+4*bones.length;
for(const c of [...clips,info.demo,...routes])c.poses=load(Float32Array,stride*c.frames);
if(byte!==buf.byteLength)throw Error('动画数据长度不匹配。');
const sources=JSON.parse($('images').textContent);$('images').remove();
const textures=await Promise.all(sources.map(src=>new Promise((ok,fail)=>{
    const img=new Image();img.onload=()=>ok(img);img.onerror=()=>fail(Error('浏览器无法读取 WebP 材质。'));img.src=src;
})));
visible.use();
function sampler(i,name){
    const tex=gl.createTexture();gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex);
    gl.uniform1i(visible.loc(name),i);
    for(const wrap of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,wrap,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    return tex;
}
gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);
gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE);
const anis=gl.getExtension('EXT_texture_filter_anisotropic');
for(let i=0;i<3;i++){
    sampler(i,['albedo','bump','orm'][i]);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,textures[i]);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
    if(anis)gl.texParameterf(gl.TEXTURE_2D,anis.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(4,gl.getParameter(anis.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
}
const atlas=sampler(3,'shadow'), dim=matchMedia('(max-width:800px)').matches?1024:1536;
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL);
gl.texImage2D(gl.TEXTURE_2D,0,gl.DEPTH_COMPONENT24,dim,dim,0,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,null);
const fb=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,atlas,0);gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('无法创建阴影缓冲。');
gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.enable(gl.DEPTH_TEST);
const rig=bones.map(b=>({name:b[0],p:b[1],a:b.slice(2,5),b:b.slice(5),q:[0,0,0,1]}));
const mats=new Float32Array(rig.length*16);
for(let j=0;j<rig.length;j++)rig[j].m=mats.subarray(j*16,(j+1)*16);
function skeleton(clip,time){
    const d=clip.poses, ca=Math.floor(time),cb=Math.min(clip.frames-1,ca+1),t=time-ca;
    let a=ca*stride,b=cb*stride;
    const H=[0,1,2].map(i=>d[a+i]+t*(d[b+i]-d[a+i]));
    a+=3;b+=3;
    for(let j=0;j<rig.length;j++,a+=4,b+=4){
        const J=rig[j], parent=rig[J.p],M=J.m;
        let sinv=0;for(let k=0;k<4;k++)sinv+=d[a+k]*d[b+k];
        let s=1-t,u=t;
        if(Math.abs(sinv)<.9995){
            const w=Math.acos(Math.abs(sinv)), v=1/sin(w);
            s=sin((1-t)*w)*v;u=sin(t*w)*v;
        }
        if(sinv<0)u=-u;
        let x=d[a]*s+d[b]*u,y=d[a+1]*s+d[b+1]*u,z=d[a+2]*s+d[b+2]*u,w=d[a+3]*s+d[b+3]*u;
        if(parent){
            const [X,Y,Z,W]=parent.q;
            const A=W*x+X*w+Y*z-Z*y,B=W*y-X*z+Y*w+Z*x,C=W*z+X*y-Y*x+Z*w,D=W*w-X*x-Y*y-Z*z;
            x=A;y=B;z=C;w=D;
        }
        const r=1/Math.hypot(x,y,z,w);
        J.q[0]=x*=r;J.q[1]=y*=r;J.q[2]=z*=r;J.q[3]=w*=r;
        const [X,Y,Z]=J.a, h=j===1?H:(parent?apply(parent.m,J.a):J.a);
        M[0]=1-2*(y*y+z*z);M[4]=2*(x*y-z*w);M[8]=2*(x*z+y*w);
        M[1]=2*(x*y+z*w);M[5]=1-2*(x*x+z*z);M[9]=2*(y*z-x*w);
        M[2]=2*(x*z-y*w);M[6]=2*(y*z+x*w);M[10]=1-2*(x*x+y*y);
        for(let k=0;k<3;k++)M[12+k]=h[k]-M[k]*X-M[k+4]*Y-M[k+8]*Z;
        M[15]=1;
        J.start=h;J.end=apply(M,J.b);
    }
}
function camera(dir,target,dist,scale,ar,perspective){
    const right=normal(cross([0,0,1],dir)), up=cross(dir,right);
    const eye=add(target,mul(dir,dist)), near=perspective?2:34, far=perspective?18000:710;
    const X=mul(right,(perspective?2*dist:2)/(scale*ar)), Y=mul(up,(perspective?2*dist:2)/scale);
    const Z=mul(dir,perspective?-(far+near)/(far-near):-2/(far-near));
    const W=perspective?mul(dir,-1):[0,0,0];
    const m=new Float32Array(16);
    for(const [k,row] of [X,Y,Z,W].entries()){
        for(let i=0;i<3;i++)m[i*4+k]=row[i];
        m[k+12]=-dot(row,eye);
    }
    m[14]-=perspective?2*near*far/(far-near):(near+far)/(far-near);
    if(!perspective)m[15]=1;
    return {m,eye,right,up,dir};
}
const occ=[['foot_r',.1,12,12],['ball_r',.4,3,10],['foot_l',.1,12,12],['ball_l',.4,3,10],
 ['thigh_r',1,8,13],['thigh_l',1,8,13],['spine_02',.6,14,27],['pelvis',.1,11,25],
 ['lowerarm_r',.7,8,14],['talon_3_r',.8,5,14],['lowerarm_l',.8,4,13],['head',.5,9,15],['spine_01',.25,30,48]]
  .map(([name,t,z,size])=>[rig.find(r=>r.name===name),t,z,size]);
const occlusion=new Float32Array(occ.length*4);
let selected=0,clip=clips[0],pos=0,base=0,rate=1,running=true,loop=true,travel=true,boneMode=false,pathMode=false;
let phi=0,theta=0,target,zoom=1,vw=0,vh=0,orient,invalid=true,manual=false;
function resetCamera(){
    phi=clip.view[0];theta=clip.view[1];target=clip.view.slice(2,5);zoom=1;
    $$('#eyes button').forEach(b=>b.classList.remove('on'));
    invalid=true;
}
function resize(){
    const rect=stage.getBoundingClientRect();vw=Math.max(1,rect.width);vh=Math.max(1,rect.height);
    const d=Math.min(devicePixelRatio||1,2,Math.sqrt(2400000/(vw*vh)));
    canvas.width=ann.width=Math.max(1,Math.round(vw*d));canvas.height=ann.height=Math.max(1,Math.round(vh*d));
    painter.setTransform(canvas.width/vw,0,0,canvas.height/vh,0,0);invalid=true;
    if(clip.demo)layoutLabels();
}
function layoutLabels(){
    // Keep the short braking step as a tick when it would cover the strike label.
    const w=$('rail').clientWidth, items=$$('#events .break');
    const names=items.map(el=>clips[Number(el.dataset.id)]);
    items.forEach((el,i)=>{
        const name=names[i],x=Number(el.dataset.f),next=items[i+1];
        const gap=next?(Number(next.dataset.f)-x)*w/(clip.frames-1):w;
        el.textContent=w>=625?name.key:name.label.slice(2);
        if(name.key==='Walk'&&gap<(w>=625?39:26))el.textContent='';
    });
}
function pulse(t,a,b){
    const x=clamp((t-a)/(b-a),0,1);return x*x*(3-2*x);
}
function curveVal(k,series=clip.demo){
    const i=Math.floor(pos),j=Math.min(i+1,clip.frames-1),t=pos-i;
    return (1-t)*series[i][k]+t*series[j][k];
}
function tracking(){
    const rise=pulse(pos,324,373)-pulse(pos,410,455);
    const bite=pulse(pos,456,503)-pulse(pos,526,563);
    const sweep=pulse(pos,223,261)-pulse(pos,284,319);
    const end=pulse(pos,551,589);
    return {
       target:[0,-22-36*rise-29*bite-18*sweep-53*end,94+28*rise-2*bite-59*end],
       height:235+82*rise+16*sweep+6*bite-18*end,
       width:226+15*rise+4*bite+50*sweep+80*end
    };
}
function height(){
    if(clip.demo){
        const x=tracking();
        return Math.max(x.height*(vw/vh<.94?1.19:1.045),x.width*vh/vw)*zoom;
    }
    const [,,,,,h,w]=clip.view, aspect=vw/vh;
    return Math.max(h*(aspect<.94?1.16:1.03),w/aspect)*zoom;
}
function draw(){
    const frame=clamp(pos,0,clip.frames-1);
    skeleton(clip,frame);
    const W=canvas.width,H=canvas.height;
    const tt=(base*(clip.frames-1)+frame)/30;
    const heading=travel?-clip.yaw_deg*(base+frame/(clip.frames-1)):0;
    const a=(phi-heading)*rad,b=theta*rad;
    const view=[sin(a)*cos(b),-cos(a)*cos(b),sin(b)];
    const h=height(),dist=800;
    orient=camera(view,clip.demo?add(target,tracking().target):target,dist,h,W/H,true);
    const lightDir=normal(add(add(mul(orient.right,-.52),mul(view,.72)),[0,0,.77]));
    const sunlight=camera(lightDir,[0,-30,103],375,350,1,false);
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.viewport(0,0,dim,dim);gl.clear(gl.DEPTH_BUFFER_BIT);
    depthOnly.use();gl.bindVertexArray(model);
    gl.uniformMatrix4fv(depthOnly.loc('light'),false,sunlight.m);
    gl.uniformMatrix4fv(depthOnly.loc('skin[0]'),false,mats);
    gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_INT,0);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H);gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.bindVertexArray(null);sky.use();
    gl.uniform2f(sky.loc('size'),W,H);gl.disable(gl.DEPTH_TEST);gl.drawArrays(gl.TRIANGLES,0,3);gl.enable(gl.DEPTH_TEST);
    visible.use();
    for(const [k,v] of [['MVP',orient.m],['light',sunlight.m],['skin[0]',mats]])gl.uniformMatrix4fv(visible.loc(k),false,v);
    for(const [k,v] of [['cam',orient.eye],['side',orient.right],['look',view],['L',lightDir]])gl.uniform3fv(visible.loc(k),v);
    gl.uniform2f(visible.loc('screen'),W,H);
    gl.uniform2f(visible.loc('heading'),cos(heading*rad),sin(heading*rad));
    const distance=clip.route?curveVal(0,clip.route):clip.demo?curveVal(5):tt*clip.speed_cm_s;
    const path=mul([...clip.direction,0],travel?distance:0);
    gl.uniform2f(visible.loc('offset'),path[0],path[1]);
    for(let i=0;i<occ.length;i++){
        const [j,t,z,size]=occ[i];
        const point=add(j.start,mul(sub(j.end,j.start),t));
        occlusion.set([point[0],point[1],point[2]-z,size],4*i);
    }
    gl.uniform4fv(visible.loc('occluder[0]'),occlusion);
    gl.bindVertexArray(plane);gl.uniform1i(visible.loc('ground'),1);gl.drawArrays(gl.TRIANGLES,0,6);
    gl.bindVertexArray(model);gl.uniform1i(visible.loc('ground'),0);gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_INT,0);
    paintGuides();sync();invalid=false;
}
function screen(pt){
    const M=orient.m, p=apply(M,pt),w=pt[0]*M[3]+pt[1]*M[7]+pt[2]*M[11]+M[15];
    return [(1+p[0]/w)*vw*.5,(1-p[1]/w)*vh*.5];
}
function paintGuides(){
    const g=painter;
    g.clearRect(0,0,vw,vh);
    if(!(boneMode||pathMode))return;
    function line(points,col,width){
        const list=points.map(screen);g.beginPath();
        list.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));
        g.lineCap='round';g.lineJoin='round';
        for(const [w,c] of [[width+2,'#071014ac'],[width,col]]){
            g.strokeStyle=c;g.lineWidth=w;g.stroke();
        }
    }
    function point(pt,color,r){
        const [x,y]=screen(pt);g.beginPath();g.arc(x,y,r,0,Math.PI*2);
        g.strokeStyle='#0c151a';g.lineWidth=1.3;g.stroke();g.fillStyle=color;g.fill();
    }
    if(boneMode){
        // Ground contact is a guide, calculated from the skinned outsole.
        // It does not change the baked motion or turn it into an IK solver.
        const fi=Math.floor(pos),t=pos-fi;
        const support=clip.contact[fi].map((v,k)=>v*(1-t)+t*clip.contact[Math.min(fi+1,clip.frames-1)][k]);
        for(const [j,s] of ['l','r'].entries()){
            const lock=support[2*j], pivot=support[2*j+1];
            if(lock<.05)continue;
            const heel=rig.find(r=>r.name==='foot_'+s),toe=rig.find(r=>r.name==='ball_'+s);
            const side=j?-21.25:21.25;
            const A=apply(heel.m,[side,4.9,0]),B=apply(toe.m,[side,-17.7,0]);
            A[2]=B[2]=.04;
            const along=normal(sub(B,A)),across=[along[1],-along[0],0];
            const center=add(A,mul(sub(B,A),.5+.46*pivot));
            const tint=j?'#ffb06f':'#94e1ec',len=16-10*Math.abs(pivot);
            g.save();g.globalAlpha=lock;
            const rim=[];
            for(let u=0;u<=40;u++){
                const angle=u*Math.PI*.05;
                rim.push(add(center,add(mul(along,len*cos(angle)),mul(across,9.1*sin(angle)))));
            }
            line(rim,tint,1.6);point(center,tint,2.6);g.restore();
        }
        for(const j of rig.slice(1)){
            const hand=/talon|claw|thumb|pinky|middle|index|ring/.test(j.name);
            const color=j.name.endsWith('_r')?'#ffb06f':j.name.endsWith('_l')?'#94e1ec':'#f4efc8';
            line([j.start,j.end],color,hand?1.5:2);
            if(j.p>0){
                const par=rig[j.p];
                if(Math.hypot(...sub(j.start,par.end))>1){
                    g.setLineDash([2,3]);line([j.p===1?par.start:par.end,j.start],color,1);g.setLineDash([]);
                }
            }
            point(j.start,color,hand?2:3);point(j.end,color,hand?1.8:2.7);
        }
    }
    if(pathMode&&clip.hits.length){
        const frame=pos+1;
        const segment=clip.demo?clip.hits.findIndex(([a,b])=>frame>=a-21&&frame<=b+18):0;
        if(segment<0)return;
        const [a,b]=clip.hits[segment];
        const span=clip.demo?clip.paths[segment]:clip.paths;
        for(const [idx,points] of span.entries()){
            const k=span.length===1?'jaw':'talon_'+(idx+1)+'_r';
            line(points,idx===1||k==='jaw'?'#ffb259':'#f99156bf',idx===1||k==='jaw'?2.7:1.3);
            points.forEach(p=>point(p,'#ffe3b5',2.2));
            if(a<=frame&&frame<b+1)point(rig.find(r=>r.name===k).end,'#fff',4.2);
        }
    }
}
const pad=(n,d=2)=>String(n).padStart(d,'0');
const narrow=matchMedia('(max-width:900px),(max-height:550px)');
function sync(){
    const i=Math.min(clip.frames-1,Math.floor(pos+1e-6)), f=i+1, p=100*pos/(clip.frames-1);
    $('scrub').value=i;
    $('scrub').setAttribute('aria-valuetext','第 '+f+' 帧');
    $('done').style.width=p+'%';$('needle').style.left=p+'%';
    $('clock').firstElementChild.textContent='F'+pad(f,3);
    $('clock').querySelector('em').textContent=(pos/30).toFixed(2)+' s';
    const hit=clip.hits.some(([a,b])=>f>=a&&f<=b);
    $('strike').classList.toggle('lit',!!hit);$('legend').classList.toggle('lit',!!hit);
    const at=clip.steps.find(([a])=>f>=a&&f-a<=2);
    $$('#events span').forEach(el=>el.classList.toggle('lit',f>=Number(el.dataset.f)&&f-Number(el.dataset.f)<=2));
    $('cue').textContent=hit?'●　判定区间':at?((at[1]==='l'?'左':'右')+'脚落地'):'';
    $('cue').style.color=hit?'#ffab6e':'';
    if(clip.demo){
        const [a,fa,b,fb,w,dist,speed]=clip.demo[i], next=b>=0&&w>=.5, active=next?b:a;
        $('label').textContent=clips[active].label;
        $('clip').textContent=b<0?clips[a].key+'   F'+pad(Math.round(fa),3):clips[a].key+'  →  '+clips[b].key+'   '+Math.round(100*w)+'%';
        $('speed').textContent=travel?(speed>0?Math.round(speed)+' cm/s':''):'原地预览';
        $('legend').textContent=hit?'判定  /  '+clips[active].label:clip.note;
        $$('.choice').forEach((el,k)=>el.classList.toggle('follow',k===active));
        $$('#events > i').forEach((el,k)=>el.classList.toggle('lit',f>=clip.hits[k][0]&&f<=clip.hits[k][1]));
    }else if(clip.route){
        const [dist,speed,phase,section]=clip.route[i], current=clip.segments[section];
        $('label').textContent=current.label;
        $('clip').textContent=current.key+'   F'+pad(phase,3);
        $('speed').textContent=travel?Math.round(speed)+' cm/s　'+(dist/100).toFixed(2)+' m':'原地预览';
        $$('#events .stop').forEach((el,k)=>el.classList.toggle('now',k+1===section));
        $$('.choice').forEach((el,k)=>el.classList.toggle('follow',clips[k].key===current.key));
    }
}
function select(index,fromUser=true){
    const demo=index==='demo', route=routes.find(t=>t.key===index),extra=demo||!!route;
    if(!extra)selected=(index+clips.length)%clips.length;
    clip=demo?info.demo:route||clips[selected];pos=0;base=0;
    $('demo').setAttribute('aria-pressed',String(demo));
    $$('#routes button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.key===index)));
    if(narrow.matches)document.body.classList.remove('mobileMenu');
    $$('.choice').forEach((b,j)=>{b.setAttribute('aria-current',String(!extra&&j===selected));b.classList.remove('follow');});
    const chosen=$$('.choice')[selected];
    if(!extra&&chosen.offsetParent!==null)chosen.scrollIntoView({block:'nearest'});
    $('num').textContent=route?'RM':demo?'▶':pad(selected+1);$('cat').textContent=clip.group;
    $('label').textContent=clip.label;$('clip').textContent='AS_Saltbound_'+clip.key;
    const travelClip=!!(extra||clip.speed_cm_s||clip.yaw_deg);
    $('travel').disabled=!travelClip;
    $('trail').disabled=!clip.hits.length;
    $('clock').querySelector('span').textContent='/ '+pad(clip.frames,3);
    $('events').replaceChildren();
    const at=f=>100*(f-1)/(clip.frames-1)+'%';
    for(const [f,side] of clip.steps){
        const el=document.createElement('span');
        el.textContent=side.toUpperCase();el.style.left=at(f);el.dataset.f=f;
        $('events').append(el);
    }
    $('scrub').max=clip.frames-1;
    $('strike').hidden=demo||!clip.hits.length;
    if(demo){
        clip.hits.forEach(([a,b])=>{
            const el=document.createElement('i');el.style.left=at(a);el.style.width=at(b+2-a);$('events').append(el);
        });
        for(const [j,[a,,b,,w]] of clip.demo.entries()){
            if(b<0||w<.5||clip.demo[j-1][4]>=.5)continue;
            const el=document.createElement('span');el.className='break';el.style.left=at(j+1);el.dataset.f=j+1;
            el.dataset.id=b;
            $('events').append(el);
        }
        layoutLabels();
        $('legend').textContent=clip.note;
    }else if(route){
        for(const stage of route.segments.slice(1)){
            const el=document.createElement('span');el.className='stop';
            el.style.left=at(stage.start);el.textContent=stage.short;el.dataset.f=stage.start;
            $('events').append(el);
        }
        $('legend').textContent=clip.note;
    }else if(clip.hits.length){
        const [a,b]=clip.hits[0];$('strike').style.left=at(a);$('strike').style.width=at(b+2-a);
        $('legend').textContent='判定　F'+a+' – F'+b;
    }else $('legend').textContent=clip.note;
    refreshTools();resetCamera();
    if(fromUser)play(true);sync();
}
function refreshTools(){
    const set=(id,v)=>$(id).setAttribute('aria-pressed',String(v));
    set('travel',travel&&!$('travel').disabled);set('trail',pathMode&&!$('trail').disabled);
    set('bones',boneMode);set('loop',loop);
    const v=clip.speed_cm_s?clip.speed_cm_s+' cm/s':clip.yaw_deg?(clip.yaw_deg>0?'+':'')+clip.yaw_deg+'°':'';
    $('speed').textContent=v?(travel?v:'原地预览'):'';
    invalid=true;
}
let stamp=0,hold=0;
function play(on){
    if(on&&pos>=clip.frames-1-1e-6){pos=0;base=0;}
    running=on;stamp=performance.now();hold=0;
    $('toggle').querySelector('use').setAttribute('href',on?'#pause':'#play');
    $('toggle').setAttribute('aria-label',on?'暂停':'播放');
    invalid=true;
}
function step(delta){play(false);pos=clamp(Math.round(pos)+delta,0,clip.frames-1);invalid=true;}
function tick(t){
    const dt=clamp((t-stamp)*.001,0,.26);stamp=t;
    if(running&&!manual&&!document.hidden){
        const n=clip.frames-1;
        pos+=dt*rate*30;
        if(pos>=n){
            if(!loop){pos=n;play(false);}
            else if(clip.loop){base+=Math.floor(pos/n);pos%=n;}
            else{
                hold+=pos-n;
                if(hold>=(clip.key==='DeathFront'?18:3)){pos=0;hold=0;base=0;}
                else pos=n;
            }
        }
        invalid=true;
    }
    if(invalid)draw();
    requestAnimationFrame(tick);
}
let group='';
for(const [idx,c] of clips.entries()){
    if(c.group!==group){
        group=c.group;const title=document.createElement('div');title.className='part';
        title.textContent=group;
        const side=document.createElement('span');side.textContent=({攻击:'ATTACK',移动:'MOVEMENT',表演:'ACTING',死亡:'DEATH'})[group];
        title.append(side);$('list').append(title);
    }
    const entry=document.createElement('button');entry.className='choice';entry.title='AS_Saltbound_'+c.key;
    const num=document.createElement('small');num.textContent=pad(idx+1);
    const timing=document.createElement('span');timing.textContent=((c.frames-1)/30).toFixed(2)+' s';
    entry.append(num,c.label,timing);entry.onclick=()=>select(idx);$('list').append(entry);
}
$('scrub').oninput=e=>{play(false);pos=Number(e.target.value);sync();invalid=true;};
$('toggle').onclick=()=>play(!running);
$('demo').onclick=()=>select(clip.demo?selected:'demo');
$('routeInfo').hidden=!routes.length;
for(const [j,c] of routes.entries()){
    const button=document.createElement('button'), key=document.createElement('small');
    key.textContent=['W','S'][j];button.append(key,c.label);button.dataset.key=c.key;
    button.title=c.label+' · 试播起步、行进和刹停';button.setAttribute('aria-pressed','false');
    button.onclick=()=>select(clip===c?selected:c.key);$('routes').append(button);
}
$('prevFrame').onclick=()=>step(-1);$('nextFrame').onclick=()=>step(1);
$('loop').onclick=()=>{loop=!loop;refreshTools();};
$('bones').onclick=()=>{boneMode=!boneMode;refreshTools();};
$('trail').onclick=()=>{pathMode=!pathMode;refreshTools();};
$('travel').onclick=()=>{travel=!travel;base=0;refreshTools();};
$('menu').onclick=()=>{
    document.body.classList.toggle(narrow.matches?'mobileMenu':'hide');
    if(narrow.matches&&document.body.classList.contains('mobileMenu')){
        const current=document.querySelector('.choice[aria-current=true],.choice.follow');
        if(current)current.scrollIntoView({block:'nearest'});
    }
};
narrow.onchange=()=>{document.body.classList.remove('mobileMenu','hide');};
$('shade').onclick=()=>document.body.classList.remove('mobileMenu');
$('tip').onclick=()=>{manual=true;$('manual').showModal();};
$('dismiss').onclick=()=>$('manual').close();
$('manual').onclose=()=>{manual=false;stamp=performance.now();};
$('full').hidden=!document.fullscreenEnabled;
$('full').onclick=async()=>{
    if(!document.fullscreenEnabled)return;
    if(document.fullscreenElement)await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
};
$('resetView').onclick=resetCamera;
$$('#eyes [data-phi]').forEach(b=>b.onclick=()=>{
    resetCamera();phi=Number(b.dataset.phi);theta=8;
    if(travel&&clip.yaw_deg)phi-=clip.yaw_deg*(base+pos/(clip.frames-1));
    b.classList.add('on');invalid=true;
});
$$('#rate button').forEach(b=>b.onclick=()=>{
    rate=Number(b.dataset.speed);
    $$('#rate button').forEach(a=>a.classList.toggle('on',a===b));
});
const pointers=new Map();
function pan(x,y){if(orient)target=add(target,mul(add(mul(orient.right,-x),mul(orient.up,y)),height()/vh));}
function scale(q){zoom=clamp(zoom*q,.2,2.6);invalid=true;}
canvas.onpointerdown=e=>{
    e.preventDefault();canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY,e.button]);
};
canvas.onpointermove=e=>{
    const old=pointers.get(e.pointerId);if(!old)return;
    const nx=e.clientX,ny=e.clientY,dx=nx-old[0],dy=ny-old[1];
    if(pointers.size>=2){
        const other=Array.from(pointers.entries()).find(([id])=>id!==e.pointerId)[1];
        scale(Math.max(10,Math.hypot(old[0]-other[0],old[1]-other[1]))/Math.max(10,Math.hypot(nx-other[0],ny-other[1])));
        pan(dx/2,dy/2);
    }else if(old[2]!==0||e.shiftKey){pan(dx,dy);}
    else{
        phi-=dx*.4;theta=clamp(theta+dy*.28,-10,82);
        $$('#eyes button').forEach(b=>b.classList.remove('on'));
    }
    pointers.set(e.pointerId,[nx,ny,old[2]]);invalid=true;
};
canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=e=>pointers.delete(e.pointerId);
canvas.onwheel=e=>{e.preventDefault();scale(Math.exp(e.deltaY*(e.deltaMode===1?.028:.001)));};
canvas.oncontextmenu=e=>e.preventDefault();canvas.ondblclick=resetCamera;
window.addEventListener('keydown',e=>{
    if(manual||e.metaKey||e.ctrlKey||e.altKey)return;
    const act=({
        ' ':()=>play(!running),ArrowLeft:()=>step(-1),ArrowRight:()=>step(1),ArrowUp:()=>select(selected-1),ArrowDown:()=>select(selected+1),
        r:resetCamera,d:()=>$('demo').click(),w:()=>$('routes').children[0]?.click(),s:()=>$('routes').children[1]?.click(),
        l:()=>$('loop').click(),b:()=>$('bones').click(),f:()=>$('full').click(),Escape:()=>document.body.classList.remove('mobileMenu')
    })[e.key.length===1?e.key.toLowerCase():e.key];
    if(act){e.preventDefault();act();}
});
document.onvisibilitychange=()=>{stamp=performance.now();};
canvas.onwebglcontextlost=e=>{e.preventDefault();$('busy').hidden=false;$('busy').querySelector('p').textContent='图形设备暂停，请重新加载查看器。';};
new ResizeObserver(resize).observe(stage);
resize();select(0,false);draw();
if(gl.getError()!==gl.NO_ERROR)throw Error('无法在当前浏览器中显示骨骼网格。请检查图形加速或换用新版浏览器。');
$('busy').hidden=true;stamp=performance.now();requestAnimationFrame(tick);
})().catch(err=>{
    console.error(err);document.getElementById('busy').hidden=false;
    document.querySelector('#busy p').textContent=String(err.message||err);
});
