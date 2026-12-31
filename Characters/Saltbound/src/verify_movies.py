"""Decode each review and check its frame clock, dimensions and chapter map."""
from pathlib import Path
import sys,json,hashlib,subprocess
import numpy as np
from sequence import keys,cutlist
expected={
    'Attacks':(1920,1080,30,408),'Gait':(1600,900,30,275),
    'Motion':(1920,1080,30,1502),'StartsStops':(1600,900,30,371)
}
out=Path('work/qa')
out.mkdir(parents=True,exist_ok=True)
def check(name):
    w,h,fps,count=expected[name]
    p=Path(f'Saltbound_V2_{name}.mp4')
    ffprobe=['ffprobe','-v','error','-select_streams','v:0','-show_entries',
             'stream=codec_name,pix_fmt,width,height,nb_frames,r_frame_rate,duration:chapter=start_time,end_time:chapter_tags=title:packet=pts_time',
             '-of','json',str(p)]
    report=json.loads(subprocess.check_output(ffprobe))
    st=report['streams'][0]
    assert st['codec_name']=='h264' and st['pix_fmt']=='yuv420p'
    assert (st['width'],st['height'],st['r_frame_rate'],int(st['nb_frames']))==(w,h,str(fps)+'/1',count),st
    assert abs(float(st['duration'])-count/fps)<.005
    times=np.sort([float(r['pts_time']) for r in report['packets']])
    assert len(times)==count
    max_err=float(np.max(abs(times-np.arange(count)/fps)))
    assert max_err<.003 and min(np.diff(times))>1/fps-.002
    if name=='Motion':
        chapters=report['chapters']
        assert len(chapters)==16
        meta=json.loads(Path('work/poses.json').read_text())
        cuts=cutlist(meta)
        for k,ch in zip(keys,chapters):
            assert ch['tags']['title'].endswith(' /  '+k)
            assert abs(float(ch['start_time'])-cuts[k]['start']/30)<.001
            assert abs(float(ch['end_time'])-cuts[k]['stop']/30)<.001
    cmd=['ffmpeg','-v','error','-xerror','-threads','1','-i',str(p),'-map','0:v:0','-filter_threads','1','-vf','scale=64:36:flags=area,format=gray','-f','rawvideo','-fps_mode','passthrough','-']
    capture=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    assert not capture.stderr,capture.stderr
    frames=np.frombuffer(capture.stdout,dtype='u1').reshape(-1,36,64).astype('f')
    assert len(frames)==count
    std=frames.std((1,2))
    mean=frames.mean((1,2))
    dif=np.abs(np.diff(frames,axis=0)).mean((1,2))
    assert std.min()>6 and mean.min()>8 and mean.max()<190,(std.min(),mean.min(),mean.max())
    assert np.median(dif)>.02,'Unexpected static sequence'
    boundaries={}
    if name=='StartsStops':
        data=json.loads(Path('StartsStops/Docs/Playback.json').read_text())['preview']['routes']
        seen=0
        for rec in data.values():
            for pair in rec['segments'][1:]:
                j=seen+pair['start']-1
                context=dif[j-4:j+4]
                gain=float(np.max(dif[j-1:j+1]))/max(.04,float(np.mean(context)))
                boundaries[j+1]=round(gain,2)
                assert gain<2.7,(pair['key'],j,context)
            seen+=rec['frames']
        assert seen==count and len(boundaries)==8
    data=dict(stream=st,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),decoded=len(frames),
              max_timing_error_s=max_err,chapters=len(report.get('chapters',[])),mean_luma=[round(float(v),2) for v in (mean.min(),mean.max())],
              median_change=round(float(np.median(dif)),3),join_interval_change_ratio=boundaries)
    (out/(name+'_movie.json')).write_text(json.dumps(data,indent=2)+'\n')
    print(name,count,'frames',st['duration'],'s, peak time error',round(max_err,6),'joins',boundaries or '-',flush=True)
if __name__=='__main__':
    for movie in (sys.argv[1:] or list(expected)):check(movie)
