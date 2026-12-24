# 可选工具与复现步骤

核心方法不依赖软件。下面的五个辅助脚本按需选用。它们使用 Blender 自带的 Python、bpy 和 NumPy，在 Windows 的 Blender 4.5.18 LTS 上实测。其他版本先做小样。Sculta 或其他建模器的交接见[表面与工具对照](surfaces.md)。

## 先选最短路径

| 当前工作 | 选用方式 |
|---|---|
| 已有完整环境、视角、绑定、模拟或体积效果 | 优先在原工程副本里工作。单件预览会改变布光，不宜用来替代原环境。 |
| 需要新的几何或程序材质 | 在项目里编写自己的构造逻辑。可按需复用 [forms.py](../scripts/forms.py) 的局部函数，也可使用原生建模、曲线、节点、雕刻或模拟。 |
| 静态模型需要快速看形体、背面或材质 | 用 [studio.py](../scripts/studio.py) 读取 GLB 或调用项目自定义构造函数。输入中不带背景。 |
| 要验证保存后的网格、部件或尺寸 | 用 [inspect_model.py](../scripts/inspect_model.py) 复开检查，再实际测试关键动作。 |
| 需要逐帧量化与有限平面或斜面的间隙 | 参照[平面接触测量](contact.md)使用 [contact_probe.py](../scripts/contact_probe.py)。核对法向、边界、单位和动画帧。 |
| 要区分投影、反射和灯光影响 | 对 Cycles 工程运行 [light_probe.py](../scripts/light_probe.py) 或做[人工对照](lighting.md)。 |

下面假设从**项目工作目录**运行，已将需要的脚本复制到其 `scripts/` 中。也可以直接传入已安装技能中脚本的绝对路径。命令中的输入文件、集合、对象和灯名均按实际工程替换。`blender` 不在 PATH 时先找本机可执行文件，PowerShell 用 `& "完整路径"`。仅在独立后台进程中处理可信素材。输出使用新的目录或报告文件，不覆盖原件。

渲染脚本默认关闭工程文件名和主机名的图像标记。报告仍会列出工程名、场景或对象名。转交前检查元数据和引用资源，避免直接分享原工作目录。

## 构造新几何

把以下代码用作项目中的导入段，按需要选择函数。没有默认模型。`group` 只创建集合，`assembly` 可将独立集合中的无父级成员挂到新总控下，保留已有内部层级。已经绑定、带约束或共享父级的资产沿用原有控制方式。

```python
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent / "scripts"
f = runpy.run_path(str(scripts / "forms.py"))
```

| 函数 | 输入约定 |
|---|---|
| `mesh`、`patch` | 输入局部顶点与面，或等长的三维点列 `rows[v][u]`。后者生成开放四边面，默认朝向为 u 方向叉乘 v 方向，可用 `flip=True` 翻转。边界、接缝和厚度按用途决定。 |
| `panel`、`disk`、`lathe` | 前两者取厚度中心。`lathe` 截面为 `(半径, 轴向高度)`，原点在轴上。`axis="-Y"` 时正高度朝 −Y，若原点 Y 为 −20 mm，高度 3 对应世界 Y = −23 mm。回转实体从底部向外、向上、向内描点，环形用 `loop=True` 且首尾不重复。 |
| `surface`、`grain` | 六位十六进制 sRGB 颜色转线性，粗糙度等系数按 0 到 1。纹理频率以米为基准，起伏距离用毫米。常量、遮罩和方向应从目标材质推导。 |
| `group`、`link`、`assembly` | 集合组织、放置和层级控制分开。绕轴转动时把原点留在轴心，偏移局部顶点，或创建位于转轴的父级。测试非原点的整体平移和局部转动。 |

函数的几何长度参数使用毫米，内部按 1 单位等于 1 米换算。直接编辑 Blender 顶点时只换算一次。大型环境可在项目中直接采用米制建模。函数用到的简单朝向和单位约定不限制整个工程。

## 静态预览

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/studio.py -- --out preview --asset input.glb --angle 35 --elevation 19 --check
```

从零制作静态几何时，也可在上述导入段后定义无参数的 `build` 函数，在里面创建本项目所需的几何和材料。在 `make.py` 末尾加上这两行。

```python
preview = runpy.run_path(str(scripts / "studio.py"))["main"]
preview(builder=build)
```

运行 `blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python make.py -- --out preview --check`。构造函数在新空场景中执行。直接运行 `studio.py` 则必须提供 `--asset`。

- `model.blend` 可继续编辑。`beauty.png` 是主视图。`--check` 另出同视点白模 `clay.png` 和另一角度的 `reverse.png`，均为草稿尺寸。白模覆盖透射、发光和透明，不能据此判断这些材料的最终外观。`--model-only` 跳过渲染，不与 `--check` 合用。
- `report.json` 含版本、估计尺寸、对象数和本次用时。`--quality draft|standard|final` 对应 720×480、1200×800、1800×1200，采样上限分别为 8、24、64。均使用 Cycles CPU。按需求调整工程，不将这些值当作通用画质标准。
- 预览器以 +Z 为上。`--angle 0` 从 −Y 看向目标，正值向 +X 绕行。`--elevation` 为相对水平面的高度角，范围 1 到 85 度。另一角度为水平角增加 145 度、高度角 7 度。真实盲区可另设视点。
- 使用贴图内嵌、无动画和骨骼的静态 GLB。沿用导入比例、原点与层级，忽略自带灯与相机。横向和上界按求值包围盒估计，地面取求值后网格的最低顶点。离群点、实例、仅渲染时生效的位移会影响结果。需要离地、复杂地形、既有环境或特殊照明时，请按原场景预览。

## 复开检查

```sh
blender --background --factory-startup --disable-autoexec preview/model.blend --python-exit-code 1 --python scripts/inspect_model.py -- --collection "Asset" --out inspection.json
```

把 `Asset` 换成实际集合名。省略 `--collection` 会包含整个场景中符合条件的网格及布景。默认只记录开放边界，不假定物体封闭、接地或有共同父级。按任务添加条件。

| 选项 | 如何解释 |
|---|---|
| `--frame 1`、`--root "Control"` | 在指定帧查看。若给出总控名，核对所有目标网格是否处于其层级。约束、驱动和真实跟随仍要试动。 |
| `--size-mm 200 120 80`、`--tolerance-mm 0.05` | 比较世界坐标轴对齐的长宽高。按场景单位换算，容差只用于数值比较。请按用途指定，不表示制造精度。 |
| `--solid "Part"` | 检查指定网格的边界、绕序、连通情况和总有向体积。可重复。不能证明没有自交、嵌套壳倒置或内部穿插。 |
| `--contact "Part" --plane-z-mm 0` | 只比较指定网格的最低顶点与无限水平面。多次传 `--contact` 可分别查每个支撑。有限凸平面或斜面可用[平面接触测量](contact.md)。曲面需改用实际表面测距。 |
| `--strict` | 有疑点时写完 JSON 再返回失败。默认记录 `issues`，不评定美术质量。 |

仅检查当前视图层中可取得且物体自身未禁用渲染的求值网格。核对 `skipped` 与实际集合可见性。实例、曲线、体积、视口与渲染细分差异、完整模拟缓存等需要另查。外部图像列表覆盖整个文件，序列和分块贴图需单独确认。用交付软件再开一次，试一个关键编辑或动作，确认保存结果可用。

## 已有 Cycles 工程的光影对照

只读打开可信的单视图层工程。`--disable-autoexec` 限制文件内自动执行的代码，需要脚本驱动的资产会与原工程表现不同。先核对基线，再决定对照是否有效。

```sh
blender --background --factory-startup --disable-autoexec scene.blend --python-exit-code 1 --python scripts/light_probe.py -- --list
blender --background --factory-startup --disable-autoexec scene.blend --python-exit-code 1 --python scripts/light_probe.py -- --collection "Target" --light Key --out light-check --frame 1 --scale 60 --samples 16
```

`--collection` 递归取子集合，或多次传 `--object "精确物体名"`。物体选项只包括显式指定的部件，附件需另列。不要把接收面选进目标。`--light` 使用场景对象名。`--scale 40` 是原始横纵像素各 40%，与工程当前渲染百分比无关。`--exr` 保留每组线性图，默认只保留 PNG 与 `probe.json`。输出目录已存在时终止，换一个新目录重跑。

脚本在后台统一关闭合成、序列器、渲染边框、运动模糊、透明背景、降噪和自适应采样，固定 CPU、帧和随机种子。只比较该诊断条件下的画面，不回存 `.blend`。仅适用于单视图层、非立体 Cycles。排除的集合、间接可见物、实例、材质透射、动画驱动、灯光链接和实验性渲染功能需要额外人工核对。场景有复杂依赖时读[手动对照](lighting.md)。

| 差图 | 场景线性亮度差 | 读法 |
|---|---|---|
| `diff_shadow.png` | `no_shadow − base` | 暖色区域在关闭目标投影后变亮 |
| `diff_glossy.png` | `no_glossy − base` | 蓝色区域在目标对光泽射线不可见后变暗，暖色相反 |
| `diff_light.png` | `base − no_light` | 指定灯启用后发生的变化，包含间接影响 |
| `diff_interaction.png` | `(no_shadow − base) − (no_light_no_shadow − no_light)` | 对比有、无该灯时目标遮挡的差异 |

后两项仅在指定灯时输出。差图用默认线性 Rec.709 亮度权重计算，暖橙代表正差，蓝色代表负差，按平方根提亮显示。`--range` 为各图共用的显示上限，默认 0.12，只调整可视化。纯色相变化可能不明显，自定义 OCIO 应直接比较相应空间中的 EXR。对照图不是成片，也不能当成材质参数或物理正确性的自动评分。
