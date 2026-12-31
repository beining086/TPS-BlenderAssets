# 重建与检查

直接导入 UE5 或编辑 Blender 动作时可以跳过本页。以下脚本在完整压缩包的副本中运行，会写回副本里的 FBX、动作、预览和校验文件。若已手工修改关键帧，请保留单独的工程副本。

整包解压后，可先在目录里运行 `python src/bundle.py --check` 验证原始文件的 SHA-256 值。这个检查只使用 Python 标准库。

## 输入和环境

- 使用 Linux、Python 3.12.14、Blender 4.3.2。独立 Python 的包版本列在 [requirements.txt](requirements.txt)。本次 Blender 自身使用 Python 3.13.5、NumPy 2.2.4 与 SciPy 1.15.3。Blender 内部也必须能导入 NumPy 和 SciPy。
- 验证使用 Godot 4.7.2 的 FBXDocument。把 `blender`、`godot`、`python`、`ffmpeg` 和 `ffprobe` 放在 PATH 中。视频需要 libx264，查看器打包使用 libwebp。三维预览要求 EGL、OpenGL 3.3 以及 Noto Sans CJK 和 DejaVu 字体。脚本使用 Linux 系统字体目录。
- 查看器的自动测试另需 Python Playwright 1.62.0 和 Chromium，可用 `CHROMIUM` 指定浏览器可执行文件。日常打开 HTML 不依赖 Python。
- `work/sculpt.npz` 是定稿网格、UV、权重和骨名。材质源图在 `UE5/Textures`。`work/inputs` 中的首版参考网格只用于回归检查，三个首版步态缓存用于对照。完整包已经包含重建所需输入。重新生成动画不需要制作原始雕刻。
- `work/poses.npz`、`work/bridges` 和 `work/fall/demo` 保存主动作、起停衔接与连续动作的烘焙样本，坐标为厘米。后两者的根位移由 `offset` 单独记录。所有 `work` 内容都无需导入 UE。

## 命令

在完整包根目录运行。初次配置先使用适合本机的 Python 环境安装依赖。

~~~sh
python -m pip install -r requirements.txt
bash src/rebuild.sh assets
bash src/rebuild.sh verify
bash src/rebuild.sh viewer
python src/verify_player.py
bash src/rebuild.sh movies
python src/bundle.py
~~~

`assets` 从绑定后的角色数据重新烘焙动画，导出主网格与 LOD、16 条主片段、根运动版、连续动作和 4 条起停动作。`verify` 执行 Blender 与 Godot ufbx 回读、导入脚本模拟、接触检查和各分包打包。只调整起停时，可在已有主工程和动作缓存的前提下运行 `bash src/rebuild.sh starts`。更新起停后也需重建查看器与起停预览。

`viewer` 生成单文件查看器。自动测试通过实际 WebGL 播放器计算局部四元数插值，逐根比较骨骼首尾端点，并检查窄屏时间轴。视频仅用于观察动作，`movies` 可按需跳过。全部重建后，`bundle.py` 生成整包与仅更新动作的合包。单独运行 `python src/bundle.py --upgrade` 可以只生成更新合包。制作过程会写入时间戳，重新导出后的 FBX 与 ZIP 不一定具有相同的文件哈希。

## 动作源文件

| 文件 | 调整项 |
|---|---|
| [rig.py](src/rig.py)、[motion.py](src/motion.py)、[performance.py](src/performance.py) | 绑定、四肢求解、关键姿势与插值 |
| [locomotion.py](src/locomotion.py)、[bridge_motion.py](src/bridge_motion.py) | 步幅、身体换重、蹬地、起停制动和靴底接触 |
| [combat.py](src/combat.py)、[collapse.py](src/collapse.py) | 三招攻击时序、手臂和颌骨、唯一的死亡动作 |
| [acting.py](src/acting.py) | 呼吸、寻声、收缆、警觉与手指跟随 |
| [encounter_motion.py](src/encounter_motion.py)、[routes.py](src/routes.py) | 追击与攻击衔接，起停与匀速循环的端点匹配 |
| [export.py](src/export.py)、[root_motion.py](src/root_motion.py)、[build_bridges.py](src/build_bridges.py)、[take.py](src/take.py) | Blender 与 FBX 导出 |

## 可选复查

~~~sh
OPENBLAS_NUM_THREADS=1 python src/inspect_moves.py --work work --tag review
OPENBLAS_NUM_THREADS=1 python src/verify_ground.py
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 1 --python-exit-code 1 -P src/contact.py -- Swipe Slam Bite DeathFront
~~~

`inspect_moves.py` 用于比较关节速度和鞋底接触，刻意拖步、转轴或刹停也会留下位移。`verify_ground.py` 以 60 Hz 测量主动作和连续表演最低点。`contact.py` 对指定肢体组合进行三角形交叠检查，包含埋在表面下的相邻结构。交叠计数需要结合动作实际外观解读。各脚本的原始数据位于 `work`。游戏引擎的压缩、重定向、地形和运行时混合均不在这些离线测试内。
