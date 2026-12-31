"""Offline Chromium smoke test. Verify every whole and half-frame world matrix.

Only a test copy in the page gets the hook. No script is written back to the
standalone release. Requires Playwright and a Chromium executable.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
from playwright.sync_api import sync_playwright
import base64,json,shutil,sys,re,hashlib
import numpy as np
from interpolate import half_samples
from rig import joints
from sequence import keys
release=Path('work/player/latest.html' if '--test' in sys.argv else 'Saltbound_V2_Viewer.html')
viewer=release.read_text()
config=json.loads(re.search('id="config" type="application/json">(.+?)</script>',viewer,re.S)[1])
extra={}
if config.get('routes'):
    from routes import make_route
    for name in ('Walk','Run'):
        rec,skin,offset=make_route(name)
        extra[rec['key']]=skin
        saved=next(r for r in config['routes'] if r['key']==rec['key'])
        assert saved['route']==rec['route'] and saved['segments']==rec['segments']
        assert np.max(abs(np.asarray(saved['route'])[:,0]+offset[:,1]))<.00001
hook="""
window.boundsAndMatrices=(idx)=>{
    const take=[...clips,info.demo,...(info.routes||[])][idx];
    const result=new Float32Array(16*rig.length*(2*take.frames-1));
    for(let i=0;i<2*take.frames-1;i++){
        skeleton(take,i*.5);
        result.set(mats,i*mats.length);
    }
    const data=new Uint8Array(result.buffer);
    let s='';
    for(let off=0;off<data.length;off+=4096)s+=String.fromCharCode(...data.subarray(off,off+4096));
    return [take.key,take.frames,btoa(s)];
};
play(false);
"""
tag="$('busy').hidden=true;stamp="
assert viewer.count(tag)==1 and 'https://' not in viewer
code=viewer.replace(tag,hook+tag)
poses=np.load('work/poses.npz')
route=np.load('work/fall/demo/scene.npz')['skin']
points=np.array([[*head,1] for head,tail,par in joints().values()])
tips=np.array([[*tail,1] for head,tail,par in joints().values()])
qa=Path('work/player');qa.mkdir(exist_ok=True,parents=True)
with sync_playwright() as api:
    b=api.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'),headless=True,
        args=['--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
    p=b.new_page(viewport={'width':780,'height':460},offline=True)
    p.set_default_timeout(160000)
    errors=[];network=[]
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.on("request",lambda r:network.append(r.url[:70]) if r.url.startswith('http') else None)
    p.set_content(code,wait_until='load')
    p.wait_for_function("()=>document.querySelector('#busy').hidden||!document.querySelector('#busy p').textContent.includes('正在')")
    assert not p.is_visible('#busy'),p.text_content('#busy p')
    stats={}
    for i,k in enumerate([*keys,'Encounter',*extra]):
        name,frames,bin64=p.evaluate('i=>window.boundsAndMatrices(i)',i)
        assert k==name
        world=np.frombuffer(base64.b64decode(bin64),dtype='<f4').reshape(-1,40,4,4).transpose(0,1,3,2)
        expected=half_samples(extra[k] if k in extra else route if k=='Encounter' else poses[k])[:-1]
        assert len(expected)==len(world)==frames*2-1
        delta=world[:,:,:3,:].astype(float)-expected
        rot_error=float(abs(delta[:,:,:,:3]).max())
        distances=[np.linalg.norm((delta@pt[None,:,:,None])[...,0],axis=-1) for pt in (points,tips)]
        err=float(np.max(distances))
        assert np.isfinite(err) and err<.002 and rot_error<.00005,(name,err,rot_error)
        stats[name]={'frames':frames,'samples':len(expected),'joint_error_cm':round(err,8),'rotation_max_abs':round(rot_error,9)}
        print(name,stats[name],flush=True)
    total=sum(x['samples'] for x in stats.values())
    assert total==4009+sum(len(pos)*2-1 for pos in extra.values())
    def labels(w,h):
        p.set_viewport_size({'width':w,'height':h})
        result=p.evaluate("""()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
            const el=Array.from(document.querySelectorAll('#events .break')).filter(e=>e.innerText);
            const marks=el.map(e=>[e.innerText,e.getBoundingClientRect().left,e.getBoundingClientRect().right]);
            done(marks);
        })))""")
        assert len(result)>=6
        assert all(prev[2]<next_[1] for prev,next_ in zip(result,result[1:])),(w,result)
        print('Timeline OK',w,h,[row[0] for row in result],flush=True)
    p.evaluate("""()=>{document.getElementById('demo').click();document.getElementById('toggle').click()}""")
    for dims in [(405,810),(320,700),(900,380),(915,688),(1180,730)]:labels(*dims)
    for k,hotkey in zip(extra,['w','s']):
        p.keyboard.press(hotkey)
        p.evaluate("()=>document.getElementById('toggle').click()")
        assert p.locator('#routes button[aria-pressed=true]').get_attribute('data-key')==k
        assert p.locator('#demo').get_attribute('aria-pressed')=='false'
        stages=next(s for s in config['routes'] if s['key']==k)['segments']
        for item in stages:
            p.evaluate("""v=>{const t=document.getElementById('scrub'); t.value=v;t.dispatchEvent(new Event('input'));}""",item['start']-1)
            assert p.locator('#label').text_content()==item['label']
            assert p.locator('#clip').text_content().split()==[item['key'],'F%03d'%item['first']]
        for w,h in [(320,700),(414,865),(915,620),(1180,730)]:
            p.set_viewport_size({'width':w,'height':h})
            rects=p.evaluate("""()=>Array.from(document.querySelectorAll('#events .stop'),el=>{
                const r=el.getBoundingClientRect();return [r.left,r.right,r.bottom]})""")
            assert len(rects)==4 and all(a[1]<b[0] for a,b in zip(rects,rects[1:])),(k,w,h,rects)
            assert rects[-1][1]<w and rects[-1][2]<h+1,(k,w,h,rects)
        print(k,'all stages and timeline checked',flush=True)
    p.set_viewport_size({'width':410,'height':700})
    p.evaluate("""()=>document.getElementById('menu').click()""")
    assert p.locator('#list').is_visible()
    p.evaluate("""()=>document.querySelectorAll('.choice')[5].click()""")
    assert not p.locator('#list').is_visible() and p.locator('#label').text_content()=='抢步追击'
    assert not errors and not network,(errors,network)
    (qa/'verified.json').write_text(json.dumps(dict(browser=b.version,sha256=hashlib.sha256(release.read_bytes()).hexdigest(),
                        requests=network,errors=errors,samples=total,clips=stats),indent=2))
    print('All',total,'samples checked. Worst error cm',max(x['joint_error_cm'] for x in stats.values()),flush=True)
    b.close()
