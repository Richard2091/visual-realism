# 现实感 · Visual Realism

[![技能检查](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**说出你想做的物件，拿到能继续编辑的三维模型和多角度试渲染。** `$visual-realism` 也能根据已有图片、模型或视频找出影响真实感的原因。制作示例需要 Blender，已在 4.5.18 LTS 上实测。无需其他技能、外部贴图或会员服务。

![青瓷碗、胡桃木音箱和圆几的同机位灰模、成品及复核视角](examples/showcase.jpg)

从左到右为同机位灰模、成品主视角与复核视角。三组图片均由随附脚本在 Cycles 中渲染。

## 第一次使用

下载分享包后解压，将包含 `SKILL.md` 的整个 `visual-realism` 文件夹放进助手的技能目录。已安装同名版本时先备份，避免重复安装。若用 Codex，可放在用户目录下的 `.agents/skills/`。新开会话，输入下面任意一句。能运行 Blender 的助手可直接完成制作。

> 用 $visual-realism 做一只薄金边青瓷碗，给我可编辑工程、灰模和两张不同角度的成品图。

> 用 $visual-realism 做一个白橡木圆几，直径 46 厘米，高 49 厘米，三条深绿金属腿。先看一张小图，检查桌腿有没有被挡住，再出成品。

> 用 $visual-realism 按这张照片做一盏磨砂玻璃台灯。底座宽 18 厘米，其他尺寸按照片估算，保留灯罩的厚度，给我可编辑模型和开关灯对照。

只给物件名称也可以。推荐再补充大致尺寸、主要材料和一个希望看清的细节。碗和音箱有现成生成器，圆几提供自定义代码示例。其他对象由助手根据描述编写或操作建模工具。复杂生物、机械内部和制造图需要具体参照与专门验证。

没有助手也可以用 Blender 后台命令生成三个示例，或导入自己的静态 GLB 自动试拍。详见[快速建模与命令](references/modeling.md)。

[技能指令](SKILL.md) · [诊断示例](examples/diagnosis.md) · [表面与工具对照](references/surfaces.md) · [参与贡献](CONTRIBUTING.md)

## 通过 Git 安装

使用支持 Agent Skills 的助手。以 Codex 为例，在 PowerShell、macOS 或 Linux 终端中运行以下命令，安装到当前用户的技能目录。需要 Git。

```sh
git clone https://github.com/Richard2091/visual-realism.git "$HOME/.agents/skills/visual-realism"
```

在 Codex 中输入 `$visual-realism` 并附上一张图，试试下面的请求。如果技能没有出现，重启 Codex 后再试。

> 用 $visual-realism 检查这张室内渲染图。只分析，不改文件。保留新家具的干净外观，找出最影响真实感的两处细节，分别给出一次能验证原因的对照。

只想在单个项目中使用时，改在项目根目录执行下面的命令。两种安装方式选一种即可。已有同名技能时，先确认其位置和来源，避免重复安装。

```sh
git clone https://github.com/Richard2091/visual-realism.git .agents/skills/visual-realism
```

通过 Git 安装的用户可以执行 `git -C "$HOME/.agents/skills/visual-realism" pull --ff-only` 更新。项目安装时将路径换成 `.agents/skills/visual-realism`。也可以下载仓库 ZIP，解压后将目录改名为 `visual-realism`，确保 `SKILL.md` 直接位于该目录下。详见 [Codex 技能文档](https://developers.openai.com/codex/skills/)。

## 从一个症状开始

| 你看到的现象 | 建议提供的材料 | 技能优先核对的细节 |
| --- | --- | --- |
| 家具像飘着，边缘像纸片 | 正常机位和贴地侧视图 | 比例、厚度、承重点、接缝与阴影 |
| 拉丝金属看起来像塑料 | 参考照片、灯光布置或材质节点 | 光源大小、表面起伏、粗糙度与加工方向 |
| 磨损像贴上去的花纹 | 新旧程度、常被触碰的位置 | 使用路径、磨亮和磨穿的范围 |
| 房间里每件东西都像单独打了光 | 全景和主光方向 | 投影、遮挡、反弹光与亮源倒影 |
| 导出后颜色发灰 | 相同机位的原图和目标查看器截图 | 底色、曝光、色调映射与输出设置 |
| 静帧清楚，运镜时闪烁 | 原尺寸片段和最终压缩版 | 细小几何、贴图过滤、采样与编码 |

不必准备齐所有材料。只有一张成片也能开始诊断，但通常无法从中唯一确定粗糙度、灯光强度或实际尺寸。

## 一次诊断会得到什么

下面以拉丝金属水壶为例，假设你希望保留新品的光洁表面。

| 步骤 | 示例回答 |
| --- | --- |
| 观察证据 | 壶身和旁边的亮面瓷杯上都出现了宽白带，白带中心看不出亮度层次。 |
| 可能原因 | 大面积光源或高光过曝都能产生这种效果。仅凭白带宽度，暂时无法断定壶身粗糙度偏高。 |
| 最小改动 | 先保持机位、材质和灯光不变，只降低曝光，观察白带中心的层次。 |
| 验收方法 | 若层次恢复，先处理曝光。若白带仍然过宽，再固定曝光、单独改变光源大小，比较两个物体的反应。 |
| 应当保留 | 保留壶身干净的拉丝方向，无需添加划痕或污渍。 |

这是示例推演。实际回答会区分画面观察、已读取的参数和仍待验证的判断。[查看更多完整案例](examples/diagnosis.md)。

## 在工程里使用

**只做诊断**时，技能提供检查顺序和调整建议。看图或分析视频需要助手能读取相应素材。仅请求改尺寸、转格式或保留风格化外观时，技能会保留原有视觉设计。

**需要修改工程**时，请提供可编辑文件、允许修改的部分和交付要求。执行改动需要助手能访问对应工具。日常诊断直接使用文字指引。可选的平面接触测量使用 Blender 内置 Python，无需额外安装依赖。技能不包含渲染器、模型、贴图或自动评分程序。

> 用 $visual-realism 检查从 Sculta 导出的 GLB。在 Blender 里核对材质槽和粗糙度，保留外形与装配尺寸。另存修改版，用同一机位和另一种光照分别复核。

如需使用 Sculta 从图纸建立参数化结构，可搭配独立的 [Sculta 与 Blender 三维建模技能](https://github.com/Richard2091/sculta-blender-scene-skill)。模型交接、材质通道与跨工具验证方法见[表面与工具对照](references/surfaces.md)。

## 实拍与动态镜头

> 用 $visual-realism 检查这段桌面合成。保留光点汇聚和模型变色的设计。分别判断物体是否真的落地、是否在运镜时打滑。能测量的列出依据，仅能推测的给出下一步对照。

对于这个问题，先量工程中物体到桌面的距离，再用底片中的同平面参照检查合成后的支点。只有成片时可从遮挡、投影和相对运动开始，缺少工程就不推断毫米读数。见[实测案例](examples/diagnosis.md)。

## 项目文件

| 文件 | 用途 |
| --- | --- |
| [SKILL.md](SKILL.md) | 触发条件、六项检查和交付要求 |
| [agents/openai.yaml](agents/openai.yaml) | 界面名称、简短说明和默认提示词 |
| [references/modeling.md](references/modeling.md) | 从描述、参考图或已有模型开始制作 |
| [scripts/studio.py](scripts/studio.py) | 生成青瓷碗、音箱，或导入 GLB 并试拍 |
| [examples/side_table.py](examples/side_table.py) | 可独立修改尺寸、支架与材质的圆几示例 |
| [references/surfaces.md](references/surfaces.md) | PBR、Sculta、Blender 与 glTF 的检查方法 |
| [references/integration.md](references/integration.md) | 实拍相机、承影、边缘、色彩与高斯场景 |
| [references/motion.md](references/motion.md) | 运镜、动作、跨帧稳定性与成片验收 |
| [references/contact.md](references/contact.md) | 平面测量的用法、方向、单位与适用范围 |
| [scripts/contact_probe.py](scripts/contact_probe.py) | 在 Blender 后台测量求值网格与承托面之间的距离 |
| [tests/contact_probe_blender.py](tests/contact_probe_blender.py) | 无需外部工程的测量回归测试 |
| [examples/diagnosis.md](examples/diagnosis.md) | 从用户请求到验证步骤的案例 |

遇到问题可以[提交 Issue](https://github.com/Richard2091/visual-realism/issues)。提交前请移除私人路径、客户资料和未经授权的素材。

## 许可证

本项目采用 [MIT 许可证](LICENSE)，版权归 Richard2091 所有。
