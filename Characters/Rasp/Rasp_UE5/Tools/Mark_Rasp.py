# -*- coding: utf-8 -*-
"""Optional marker pass for selected imported Rasp AnimSequences in UE 5.5.
Only missing items are created. Existing tracks and curves are never replaced.
There is deliberately no save or delete operation in this tool.
"""
import json
from pathlib import Path
import unreal as ue

CATALOG = Path(__file__).resolve().parent.parent / "Docs" / "Animations_30.json"
TRACK = "RaspContacts"
CONTACT = {"FootL", "FootR", "HandL", "HandR"}
EXPECTED_TRACKS = {"root", "pelvis", "bellows", "jaw", "hand_l", "hand_r", "ball_l", "ball_r"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def plan(entry):
    """Return marker and constant float-curve specifications in seconds."""
    markers = []
    curves = []
    length = entry["duration_s"]
    if entry["group"] == "Locomotion" and entry["loop"]:
        markers = [(e["event"], e["start_s"]) for e in entry["events"] if e["event"] in CONTACT]
        require(2 <= len(markers) <= 4 and len({m[0] for m in markers}) == len(markers),
                "接触标记数量异常")
        require(all(0 <= t < length for _, t in markers), "接触时刻越界")
    if entry["group"] == "Attack":
        for event in entry["events"]:
            if event["event"] == "Hit":
                on, off = event["start_s"], event["end_s_exclusive"]
                require(0 < on < off < length, "攻击窗口越界")
                curve = "RaspHit" + str(1 + len(curves))
                curves.append((curve, [(0., 0.), (on, 1.), (off, 0.), (length, 0.)]))
    return markers, curves


def read_markers(seq):
    return [(str(m.get_editor_property("marker_name")), m.get_editor_property("time"))
            for m in ue.AnimationLibrary.get_animation_sync_markers(seq)]


def new_markers(seq, markers):
    lib = ue.AnimationLibrary
    existing = read_markers(seq)
    missing = []
    for name, t in markers:
        matches = [sec for key, sec in existing if key.lower() == name.lower()]
        if not matches:
            missing.append((name, t))
        else:
            require(len(matches) == 1 and abs(matches[0] - t) < 1.e-4,
                    "已有同名同步标记且位置不同，保留原样 " + name)
    if not missing:
        return []
    tracks = {str(n).lower(): str(n) for n in lib.get_animation_notify_track_names(seq)}
    if TRACK.lower() not in tracks:
        lib.add_animation_notify_track(seq, TRACK)
        tracks = {str(n).lower(): str(n) for n in lib.get_animation_notify_track_names(seq)}
    require(TRACK.lower() in tracks, "未能建立同步标记轨道")
    for name, t in missing:
        lib.add_animation_sync_marker(seq, name, t, tracks[TRACK.lower()])
    got = read_markers(seq)
    for key, sec in missing:
        require(any(name.lower() == key.lower() and abs(t - sec) < 1.e-4 for name, t in got),
                "同步标记核对失败 " + key)
    return missing


def new_curves(seq, curves):
    lib = ue.AnimationLibrary
    ftype = ue.RawCurveTrackTypes.RCT_FLOAT
    ctrl = seq.get_editor_property("controller")
    require(ctrl is not None, "未读取到动画数据控制器")
    fresh = []
    for name, pairs in curves:
        if lib.does_curve_exist(seq, name, ftype):
            ue.log_warning("[Rasp] 保留已有曲线 " + seq.get_name() + " / " + name)
            continue
        ident = ue.AnimationCurveIdentifier()
        ident.set_curve_identifier(name, ftype)
        require(ident.is_valid(), "曲线标识符无效 " + name)
        keys = [ue.RichCurveKey(interp_mode=ue.RichCurveInterpMode.RCIM_CONSTANT,
                                time=t, value=v) for t, v in pairs]
        fresh.append((name, pairs, ident, keys))
    if not fresh:
        return []
    ctrl.open_bracket("Rasp hit windows")
    try:
        for name, _, ident, keys in fresh:
            require(ctrl.add_curve(ident), "无法新增曲线 " + name)
            require(ctrl.set_curve_keys(ident, keys), "无法写入关键帧 " + name)
    finally:
        ctrl.close_bracket()
    for name, pairs, _, _ in fresh:
        times, values = lib.get_float_keys(seq, name)
        require(len(times) == len(values) == len(pairs), "关键帧数不符 " + name)
        require(all(abs(t - sec) < 1.e-4 and abs(v - val) < 1.e-4
                    for (sec, val), t, v in zip(pairs, times, values)), "关键帧核对失败 " + name)
    return fresh


def apply(seq, entry, hz):
    markers, curves = plan(entry)
    if not (markers or curves):
        return 0, 0
    tracks = {str(t) for t in ue.AnimationLibrary.get_animation_track_names(seq)}
    require(EXPECTED_TRACKS.issubset(tracks), "缺少溺声骨骼轨道")
    require(abs(seq.get_play_length() - entry["duration_s"]) < .0001, "片段时长不匹配")
    keys = (entry["samples"] - 1) * (hz // 30) + 1
    require(seq.get_editor_property("number_of_sampled_keys") == keys, "采样数不匹配")
    with ue.ScopedEditorTransaction("Rasp / " + seq.get_name()):
        m = new_markers(seq, markers) if markers else []
        c = new_curves(seq, curves) if curves else []
    return len(m), len(c)


def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))["clips"]
    lookup = {item["asset"] + suffix: (item, hz) for item in catalog
              for suffix, hz in (("", 30), ("_120", 120))}
    clips = [a for a in ue.EditorUtilityLibrary.get_selected_assets()
             if isinstance(a, ue.AnimSequence) and a.get_name() in lookup]
    if not clips:
        ue.log_warning("[Rasp] 先在内容浏览器选中本包的移动循环或攻击 Anim Sequence。")
        return
    count, windows, fail = 0, 0, 0
    for seq in clips:
        try:
            m, c = apply(seq, *lookup[seq.get_name()])
            count += m
            windows += c
        except Exception as exc:
            fail += 1
            ue.log_warning(f"[Rasp] 请检查 {seq.get_path_name()}。{exc}。当前修改尚未保存。")
    ue.log(f"[Rasp] 所选动画 {len(clips)} | 新增同步标记 {count} | 新增命中曲线 {windows} | "
           f"待检查 {fail}。请先预览，确认无误后手动保存。")


if __name__ == "__main__":
    main()
