"""Motion cut list, in source frame order. No retiming."""
import math
from collections import namedtuple
Shot=namedtuple('Shot','key group a b topic mark repeats hold',defaults=(1,0))
# (azimuth, elevation) of two cameras, in degrees. Lens and centre are
# fitted to every sample in a take before rendering, not readjusted per frame.
shots=[
 Shot('Swipe','攻击',(-29,9),(21,24),'重臂的弧线','右脚踏前，转胯带动重爪'),
 Shot('Slam','攻击',(-17,8),(-78,8),'侧面承重','举爪过顶，着地后屈肘缓冲'),
 Shot('Bite','攻击',(-6,7),(56,12),'攫取与撕扯','左手扣住目标，合颌拧身'),
 Shot('Walk','移动',(-12,7),(-80,7),'侧面步幅','右肩先沉，左腿接住重心',2),
 Shot('Limp','移动',(-17,7),(-85,6),'拖步细节','右脚拖过地面，左腿代偿'),
 Shot('Run','移动',(-8,6),(79,6),'蹬地与腾空','前倾加速，右爪滞后摆动',2),
 Shot('Backpedal','移动',(20,8),(-68,6),'试探落脚','先探脚，再把重量移向后方'),
 Shot('StrafeL','移动',(2,9),(56,12),'并步换重','左脚侧跨，右脚跟进'),
 Shot('StrafeR','移动',(-6,8),(-59,10),'右肩与支撑','重臂压向外侧，右脚接重'),
 Shot('TurnL','移动',(45,7),(83,36),'脚步与转向','头部先转，身体绕支点跟上'),
 Shot('TurnR','移动',(-45,8),(-81,34),'脚步与转向','左腿先承重，再带动重肩'),
 Shot('Idle','表演',(-34,6),(13,4),'眼神与呼吸','呼吸深浅交替，颈部短促抽动'),
 Shot('Search','表演',(-27,8),(32,12),'听声与试探','侧头寻声，手和脚随后试探'),
 Shot('Haul','表演',(14,8),(63,8),'抓握细节','空手收缆，先长拉再短拽'),
 Shot('Alert','表演',(-30,7),(30,6),'左手与喉部','缩身蓄力，喉部绷紧后嘶吼'),
 Shot('DeathFront','死亡',(-39,19),(78,15),'失去支撑','重爪先触地，左手滑开，侧脸落地',1,20)
]
keys=[a.key for a in shots]
def cutlist(meta):
    base=0
    order={}
    for i,shot in enumerate(shots):
        length=meta[shot.key]['frames']
        end=base+(length-1)*shot.repeats+1+shot.hold
        order[shot.key]=dict(start=base,stop=end,count=end-base,repeats=shot.repeats,hold=shot.hold)
        base=end
    return order
