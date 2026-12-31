# 溺声 · 在 UE 5.5 中添加同步标记与攻击曲线

这是导入后的可选步骤，供需要混合步态或在动画蓝图中预览攻击时机的项目使用。脚本按 Epic 的 UE 5.5 Python API 编写，已在模拟接口上核对时间、重复运行和同名冲突。尚未在 Unreal Editor 内运行，请先选一条移动和一条攻击验证。

## 使用

1. 按[主说明](../README_zh.md)导入动作，保留文件名。启用 **Python Editor Script Plugin** 和 **Editor Scripting Utilities**。脚本依赖主包的 `Docs/Animations_30.json`，解压时保留 `Tools` 和 `Docs` 的相对位置。
2. 在 Content Browser 中选择已导入的 **Anim Sequence** 资产。可先试 `AS_Rasp_Walk` 和 `AS_Rasp_DoubleRend`。选择直接导入的动画序列，不要选文件夹、蒙太奇或动画蓝图。
3. 通过 **File → Execute Python Script** 运行 [Mark_Rasp.py](Mark_Rasp.py)。脚本在所选资产上添加缺少的标记或曲线，检查骨骼轨道、片段时长和采样数。原有同名曲线保持不变，同名同步标记时间冲突时跳过该片段。已改名、已重定向或降采样的片段可能被跳过。
4. 在 Output Log 搜索 `[Rasp]`，打开动画检查结果，确认后手动保存。**脚本不会保存或删除资产。** 每段动画使用单独的编辑器事务。若有报错，检查这段动画是否留下部分新增内容，再选择撤销或保留。若在操作前已有未保存的修改，请先分清哪些改动来自脚本。

## 步态同步

在 16 段移动循环上，新建或使用 `RaspContacts` 轨道。双足步态记录 `FootL` 和 `FootR`。四足追行额外记录 `HandL` 和 `HandR`。主包整套首次运行共写入 36 个 Sync Marker。原地与根运动动作使用相同的周期时刻。

在动画蓝图中把双足循环播放器放入同一个 Sync Group，四足追行另分一组，避免跨姿态对齐支撑脚。以慢行为例，左脚 F0 着地、右脚 F22 着地，周期结束于 F44。移动起停、受击和死亡事件仍可查阅[事件表](../Docs/Events_30.csv)。Sync Marker 用于相位对齐，脚步声可另配 AnimNotify。

## 近战判定可视化

9 段攻击动画共有 10 个时间窗口。脚本为每个窗口写一条阶梯形 Float Curve。第一击使用 `RaspHit1`，高低连撕的第二击另用 `RaspHit2`。有效期内值为 1，其他时间为 0。两条曲线在动画蓝图中都可通过 **Get Curve Value** 读取。

| 连撕窗口 | 打开 | 关闭 | 动画预览 |
| --- | --- | --- | --- |
| RaspHit1 | F14 | F19 | F14–18 右臂高扫 |
| RaspHit2 | F31 | F36 | F31–35 左臂低掠 |

在动画预览里显示曲线，并比对手指和口部轨迹。状态机混合与压缩可能改变运行时曲线值。调试时可用大于 0.5 显示判定体。实际伤害应按[命中窗口与连续扫掠说明](../Docs/Combat_zh.md)检查跨帧区间与目标去重。曲线本身不会生成碰撞、扣血或执行 AI。

可选 120 Hz 扩展沿用相同事件秒数，脚本识别其 `_120` 文件名。不要再把时间乘以四。仅采样帧号需要换算，例如主包的 F14 到 F19 前对应扩展的 F56 到 F76 前。

[AnimationLibrary](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AnimationLibrary?application_version=5.5) · [AnimationDataController](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AnimationDataController?application_version=5.5) · [AnimationCurveIdentifier](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AnimationCurveIdentifier?application_version=5.5) · [RichCurveKey](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/RichCurveKey?application_version=5.5)
