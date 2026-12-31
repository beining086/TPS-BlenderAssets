# TPS 场景素材库

面向 Blender 5.3 的独立场景素材库，包含 262 个静态模型、42 套平铺材质和 309 张贴图，约 960 MB。可以单独使用，不需要安装 Unreal Engine 或 Git LFS。

![中文检索页](Preview.png)

## 角色 · 溺声 RASP

[角色目录与预览](Characters/Rasp/README.md) 收录一个独立的变异敌人、三个网格层级、4K 贴图、39 个动作和 15 个根运动变体。下载本分支后，打开 `Characters/Rasp/Start_zh.html` 即可离线查看。上述静态素材统计单独计算。

- **Blender**　直接打开 [Rasp.blend](Characters/Rasp/Source/Rasp.blend)。角色使用独立的厘米制工程，动作面板和再导出方式见[编辑说明](Characters/Rasp/Source/Source_zh.md)。
- **UE5**　请走[骨骼网格导入流程](Characters/Rasp/Rasp_UE5/README_zh.md)。下文的静态模型工具和布局回传仅适用于场景库。
- **仅取角色**　在新目录中运行以下命令，可跳过场景库的大部分文件。

```sh
git clone --depth 1 --filter=blob:none --sparse --branch feat/rasp-ue5-enemy https://github.com/beining086/TPS-BlenderAssets.git
cd TPS-BlenderAssets
git sparse-checkout set Characters/Rasp
```

## 第一次使用场景库

[直接下载 ZIP](https://github.com/beining086/TPS-BlenderAssets/archive/refs/heads/main.zip) 后完整解压，或在独立目录运行下面的命令。

```sh
git clone --depth 1 https://github.com/beining086/TPS-BlenderAssets.git
```

1. 双击根目录的 **index.html**，可离线按中文、英文和 UE 路径搜索。点击缩略图查看尺寸、三角面数、来源或贴图路径。
2. 使用 **Blender 5.3**。打开「编辑 → 偏好设置 → 文件路径 → 资产库」，点击加号，把本文件夹内的 **Library** 添加为资产库，起名 TPS。将导入方式设为「追加（复用数据）」。
3. 在新工程中打开「资产浏览器」，选择 TPS，将物件拖入视口，或将材质拖到网格表面。1 个 Blender 单位等于 1 米，单位比例保持 1。源库不需要执行脚本。
4. 将个人工程另存到素材库以外。保留 Library 和 Textures 的相对位置。跨机带走新工程时可用「文件 → 外部数据 → 打包资源」，再保存 .blend。使用 Git 克隆的副本可通过 `git pull --ff-only` 更新。

| Blender 文件 | 数量 | 主要用途 |
|---|---:|---|
| Architecture | 38 | 窗墙、楼板、楼梯、屋顶、管线 |
| Furnishings | 32 | 商场、住宅、医院家具 |
| Station | 42 | 车站、工业设备、行李和杂物 |
| Collectibles | 69 | 日常小物、电器、玩具 |
| Vesper | 15 | 飞船检修口、舱门、机械部件 |
| Props | 38 | 带扫描贴图的道具和变体 |
| Field | 28 | 办公用品、灯具、箱包、石块 |
| Materials | 42 | 木材、布料、金属、砌体、路面、岩土 |

## 将场景带回 UE

普通 UE 项目可以按下方的 FBX 步骤导入任意模型。仅当目标项目中已有与清单路径匹配的 TPS 资产时，才使用 JSON 布局回传。这个仓库不含 UE 游戏工程。

### 已有模型只改摆放

检索页标有 **UE** 的 221 个模型可复用当前项目资产。保留原点、网格与对象自定义属性，只移动、旋转、正向缩放，复制用 Shift+D 或 Alt+D。不要应用变换或合并网格。仅回传静态网格的位置、旋转、缩放。UE 会使用原模型的材质、默认碰撞和构建配置，Blender 里的材质改动、动画、灯光、相机及关卡蓝图不会随布局传递。

1. 在 Blender 对象模式选择要回传的模型。在「脚本 → 文本编辑器」打开 [BlenderLayout.py](Tools/BlenderLayout.py)，点击运行脚本，选择保存 JSON 的位置。导出器会检查几何、UV、修改器、缩放和引用。建议每个区域导出一份。
2. 将 JSON 送回 UE 电脑。在该电脑保留整套素材库，将文件复制为 `Tools/layout.json`。打开 TPS 中的目标关卡，退出试玩，选择「Tools → Execute Python Script」并运行 [UnrealLayout.py](Tools/UnrealLayout.py)。
3. 检查大纲中的 **Blender/layout** 文件夹。脚本批量新建静态网格 Actor，执行前先核对引用。不会自动保存或覆盖已有 Actor，同名文件夹会阻止重复导入。可以撤销。确认地面高度、碰撞、交互和光照后再保存。
4. 也可在 UE 的 Python 控制台按自定义路径导入，文件名决定目标文件夹。下例路径按实际目录修改。

```python
import runpy
runpy.run_path(r"D:/Art/TPS-BlenderAssets/Tools/UnrealLayout.py")["place"](r"D:/Exchange/StationWest.json")
```

换算规则为 Blender 米制坐标 (X, Y, Z) 到 UE 厘米坐标 (100X, −100Y, 100Z)，旋转同步转换。坐标原点对齐，勿再次缩放。跨机使用同一版 TPS 内容，缺少资产时脚本会列出缺失路径并停止。

### 自制模型、修改过的网格及其余 41 个模型

1. 一个独立静态模型整理为一个网格对象。设置好轴心、正面、UV、材质槽和英文名。保留能继续编辑的 .blend。用新名字区分原有模型。
2. 选中要导出的网格，在 Blender 文本编辑器运行 [BlenderFBX.py](Tools/BlenderFBX.py)，选择空目录。每个对象单独写入一个 FBX，使用本地轴和原点，烘焙世界缩放与修改器，三角化导出，保留顶点色。场景位置和姿态不会写入模型。避免负缩放、剪切变换和同名文件。
3. 把 FBX、所需贴图和 .blend 一起带回。先在 UE 新建内容目录，例如 `/Game/Art/Incoming/StationWest`，按静态网格导入，缩放 1，开启场景单位转换。已有材质可关闭自动创建材质及贴图，按槽重新绑定。核对 1 米物件约为 100 厘米，再处理碰撞、Nanite、光照 UV。需要完整新场景布局时同时交付保留位置的 .blend。布局 JSON 只对应本库已登记的原模型。
4. 个人工程请通过自己的私有存储或私有仓库传输。本仓库及其分支公开可见。大体积 .blend 和 FBX 建议用 Git LFS，超过 GitHub 单文件限制的文件不要直接提交到普通 Git。

## 贴图与显示

- 309 个原始贴图文件以相对路径引用。平铺材质用 UV，部分带 `tile_m` 标定，可在 [catalog.json](catalog.json) 查到每个周期覆盖的米数。未标定项按实际场景设置 UV 比例。
- Base Color 用 sRGB，法线、ORM、单通道粗糙度、金属度和高度图用 Non-Color。ORM 红通道为 AO、绿为粗糙度、蓝为金属度。AO 和高度可按需要单独接入，未默认叠加到颜色或位移。
- 平铺材质使用 DirectX 法线，Blender 节点已翻转绿色通道，UE 直接使用原文件。源道具的 `nor_gl` 法线使用 OpenGL，直接导入 UE 时开启 Flip Green Channel。不要重复翻转。
- UE 导出的物件保留几何、UV、材质槽和顶点色，Blender 材质仅近似显示。程序磨损、世界坐标混合、透明效果和灯光以 UE 为准。FBX 工具不内嵌贴图。可从清单按原路径找回 UE 材质。
- [sources.json](sources.json) 记录每张贴图的来源、许可、尺寸及 SHA-256。扫描道具与纹理来自 [Poly Haven](https://polyhaven.com/license) 或 [ambientCG](https://docs.ambientcg.com/license/)，适用 CC0。CC0 仅适用于相应的扫描源素材和贴图。其他原创模型、脚本及文件未附开放许可，公开可见不代表授予额外使用或再分发权利。场景库不含植被、整张地图或未核实再分发权限的第三方资源包。角色资产的说明和验证范围见[角色目录](Characters/Rasp/README.md)。

## 验证范围

基于 Blender 5.3 和 UE 5.9。已重新打开八个库文件，核对预览和全部贴图引用。221 个带 UE 路径的模型已比对源网格尺寸和三角面数，并通过 UE 布局解析测试。FBX 工具用 1 × 2 × 3 米的测试块在 Blender 中完成导出和回读。没有在正式关卡中落地测试场景。

