"""Join the four short takeoff/braking actions to their exact cyclic neighbours.

Every segment keeps its original key spacing. Shared endpoints only appear once.
The conservative entry and exit handles are for preview, not part of each FBX.
The camera follows the character; actor displacement stays in a separate array.
"""
from pathlib import Path
import json
import numpy as np

KEYS = ('IdleToWalk', 'WalkToIdle', 'IdleToRun', 'RunToIdle')
BRIDGE = Path('work/bridges')
FPS = 30


def bridge(key, root=BRIDGE):
    info = json.loads((root / (key + '.json')).read_text(encoding='utf8'))
    data = np.load(root / (key + '.npz'), allow_pickle=False)
    poses = data['skin']
    offset = data['offset']
    assert len(poses) == len(offset) == info['frames']
    assert poses.shape[1:] == (40, 3, 4) and offset.shape[1:] == (3,)
    assert np.max(abs(offset[:, [0, 2]])) < .001 and np.max(abs(offset[0])) < .001
    assert abs(float(offset[-1, 1]) + info['distance_cm']) < .002
    assert info['fps'] == FPS and key == info['key']
    for k in ('source_frame', 'target_frame'):
        assert info[k] == int(info[k]) and info[k] >= 1
    return info, poses, -offset[:, 1].astype(float)


def make_route(gait, root=BRIDGE):
    assert gait in ('Walk', 'Run')
    bank = np.load('work/poses.npz', allow_pickle=False)
    desc = json.loads(Path('work/poses.json').read_text())
    m0, p0, d0 = bridge('IdleTo'+gait, root)
    m1, p1, d1 = bridge(gait+'ToIdle', root)
    assert m0['source'] == m1['target'] == 'Idle'
    assert m1['source'] == m0['target'] == gait
    length = len(bank[gait]) - 1
    f, g = int(m0['target_frame']), int(m1['source_frame'])
    # Let the viewer see at least two ground contacts at the intended speed.
    middle = (g - f) % length
    while middle < (55 if gait == 'Run' else 50):
        middle += length
    title = '步行' if gait == 'Walk' else '追击'
    stages, samples, points, positions, speeds = [], [], [], [], []
    distance = 0.
    peak = 0.

    def segment(key, label, short, phase, poses, dist, velocity):
        nonlocal distance, peak
        assert len(phase) == len(poses) == len(dist) == len(velocity)
        if points:
            gap = float(np.max(np.abs(poses[0] - points[-1][-1])))
            peak = max(peak, gap)
            assert gap < .005, (key, gap)
            # The shared pose is identified by the incoming clip.
            samples.pop()
            for array in (points, positions, speeds):
                array[-1] = array[-1][:-1]
        start = len(samples) + 1
        stages.append(dict(key=key, label=label, short=short, start=start,
                           end=start+len(poses)-1, first=int(phase[0]), last=int(phase[-1]),
                           origin_cm=round(distance, 5), forward_cm=round(float(dist[-1]), 5)))
        points.append(poses)
        positions.append(distance + np.asarray(dist))
        speeds.append(np.asarray(velocity))
        samples.extend((int(a), len(stages)-1) for a in phase)
        distance += float(dist[-1])

    def cycle(key, phase, n):
        src = bank[key]
        frame = (int(phase) - 1 + np.arange(n+1)) % (len(src)-1)
        vel = desc[key]['speed_cm_s']
        name = '待机' if key == 'Idle' else title
        segment(key, desc[key]['label'], name, frame+1, src[frame],
                np.arange(n+1) * float(vel) / FPS, np.full(n+1, vel))

    def add(m, p, d, enter):
        segment(m['key'], ('起步' if enter else '刹停') + ' · ' + title,
                '起步' if enter else '刹停', np.arange(len(p))+1,
                p, d, m['speed_cm_s'])

    cycle('Idle', m0['source_frame']-15, 15)
    add(m0, p0, d0, True)
    cycle(gait, f, middle)
    add(m1, p1, d1, False)
    cycle('Idle', m1['target_frame'], 26)
    meters = np.concatenate(positions)
    velocity = np.concatenate(speeds)
    poses = np.concatenate(points)
    assert len(samples) == len(meters) == len(poses) == len(velocity)
    assert np.isfinite(poses).all() and np.max(np.abs(np.diff(meters))) < 11.
    delta = np.zeros((len(samples), 3))
    delta[:, 1] = -meters
    info = dict(key='Route'+gait, label=title+'起停', group=title+'起停 · 根运动',
                frames=len(samples), loop=False, direction=[0,-1], speed_cm_s=0, yaw_deg=0,
                hits=[], steps=[], paths=[], view=[-65 if gait=='Walk' else -57, 8, 0, -21, 93, 238, 233],
                note='原速拼接 · 相邻动作共用端点', segments=stages,
                route=[[round(float(x), 5), round(float(v), 2), frame, stage]
                       for (frame,stage), x, v in zip(samples, meters, velocity)],
                endpoint_max_abs=round(peak, 7))
    return info, poses, delta


if __name__ == '__main__':
    for key in ('Walk','Run'):
        rec, poses, offset = make_route(key)
        print(key, rec['frames'], 'frames', round(-offset[-1,1],3), 'cm',
              'largest shared endpoint delta', rec['endpoint_max_abs'])
        for row in rec['segments']:
            print(row)
