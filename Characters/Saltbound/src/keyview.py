"""Render purpose-built contact sheets to inspect real skin deformation."""
from studio import *
from PIL import ImageDraw,ImageFont
import argparse
p=argparse.ArgumentParser()
p.add_argument('name')
p.add_argument('frames',nargs='*',type=int)
p.add_argument('-a',type=float,default=-36)
p.add_argument('-e',type=float,default=6)
p.add_argument('-z',type=float,default=90)
p.add_argument('-x',type=float,default=0)
p.add_argument('-y',type=float,default=-21)
p.add_argument('-H',type=float,default=212)
p.add_argument('-W',type=int,default=395)
p.add_argument('-T',type=int,default=376)
p.add_argument('-C',type=int,default=4)
p.add_argument('-o',default=None)
opt=p.parse_args()
os.environ.setdefault('SALT_POSES','work/hero/poses.npz')
r=Studio((opt.W,opt.T),1024)
key=opt.name
slots=opt.frames or np.linspace(0,len(r.poses[key])-1,16,dtype=int)
sheet=Image.new('RGB',(opt.W*opt.C,opt.T*((len(slots)+opt.C-1)//opt.C)))
for slot,t in enumerate(slots):
    a=r.render(key,t+1,opt.a,opt.e,(opt.x,opt.y,opt.z),opt.H)
    d=ImageDraw.Draw(a)
    d.text((6,9),str(t),font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',14))
    sheet.paste(a,((slot%opt.C)*opt.W,(slot//opt.C)*opt.T))
sheet.save(opt.o or 'work/hero/'+key+'.jpg',quality=93)
