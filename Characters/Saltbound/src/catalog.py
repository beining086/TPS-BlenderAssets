"""UE clip guide, in the order used by both the movie and the player."""
from pathlib import Path
import json,csv
from sequence import shots,keys,cutlist
folder=Path('UE5/Docs')
data={k.removeprefix('AS_Saltbound_'):v for k,v in json.loads((folder/'Animations.json').read_text()).items()}
assert set(data)==set(keys)
cuts=cutlist(data)
out=['# 盐壳 02 · 动作与事件','','按演示片和离线查看器的顺序排列。文件名共用前缀 `AS_Saltbound_`。这里的帧号从 1 起算，F1 对应 UE 的 0 秒。帧 n 的时间是 `(n − 1) / 30` 秒。','',
     '橙色区间为建议判定窗口。下表列出起止采样帧，包含末帧。若按半开时间区间编写逻辑，允许 `(开始帧 − 1) / 30 ≤ t < 结束帧 / 30`。按帧检测时，也要覆盖两次采样之间扫过的空间。FBX 内没有绑到特定蓝图的伤害或脚步通知。','']
rows=[]
def clock(f):return '%02d:%02d.%02d'%(f//1800,(f//30)%60,round((f%30)*100/30))
prev=''
for shot in shots:
    name=shot.key
    key='AS_Saltbound_'+name;d=data[name];n=d['frames']
    if shot.group!=prev:
        if prev:out.append('')
        out.extend(['## '+shot.group,'','| 演示片起点 | 动作与 FBX | 帧数 | 时长（秒） | 循环 | 驱动与事件 |','|---|---|---:|---:|:---:|---|'])
        prev=shot.group
    info=[];a=b=0
    if d['speed_cm_s']:info.append(str(d['speed_cm_s'])+' cm/s')
    if d['yaw_deg']:info.append('Actor 偏航 '+('%+d°'%d['yaw_deg']))
    if d['hits']:
        a,b=d['hits'][0]
        info.append(f'判定 F{a}–{b}（采样点 {(a-1)/30:.3f}–{(b-1)/30:.3f} 秒）')
    if d['steps']:
        info.append('、'.join(('左' if side=='l' else '右')+' F'+str(frame) for frame,side in d['steps']))
    if not info:info.append(d['notes'])
    label=d['label'];loop='是' if d['loop'] else '否'
    out.append(f"| {clock(cuts[name]['start'])} | [{label} · {name}](../Animations/{key}.fbx) | {n} | {(n-1)/30:.3f} | {loop} | "+ ' · '.join(info)+' |')
    rows.append([key,n,round((n-1)/30,6),str(d['loop']).lower(),d['speed_cm_s'],d['yaw_deg'],a,b])
out+=['','## 试播要点','',
'- 先关掉 Root Motion。步行、奔跑和横移由角色移动组件推进，转向时按表中的偏航角驱动 Actor。循环片段首尾姿态相同，建议先在平地按原速调试。',
'- 全动作演示片中的 Walk 和 Run 各播放两轮，第二轮切换观察方向。帧号会回到 F1。死亡末端多显示 20 帧，导入的 DeathFront 共 78 个采样帧，进入死亡状态后请保持末帧。',
'- 横扫、砸击检测三根长爪的末端。扑咬用下颌检测，左手先行抓取时无需判伤。可参考[三招轨迹图](AttackPaths.png)。',
'- [衔接建议](Transitions_zh.md)列出起步相位、转向、跑动制动与攻击收招的样例。移动速度和脚步标记需与首版分开设置。[脚锁曲线](FootIK_zh.md)提供每帧的左右支撑参考。',
'','## 参数表','',
'[Animations.json](Animations.json) 保存每条动作的脚步、判定窗口与表演备注。`steps` 包含帧号和落脚侧，l 表示左，r 表示右。`hits` 的每组两个数字都是从 1 起算的帧号。',
'','[ClipData.csv](ClipData.csv) 使用第一列为行名。建立自定义 Data Table 时，将 FrameCount、HitStartFrame、HitEndFrame 设为整数，Looping 设为布尔，其余字段设为浮点数。命中起止均为 0 表示无判定窗口。','']
(folder/'Clips_zh.md').write_text('\n'.join(out))
with (folder/'ClipData.csv').open('w',newline='') as f:
    writer=csv.writer(f);writer.writerow(['Name','FrameCount','DurationSeconds','Looping','SpeedCmPerSec','YawDegrees','HitStartFrame','HitEndFrame']);writer.writerows(rows)
