# 现实感 · Visual Realism

[![技能检查](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**让 AI 帮你说清楚一张图哪里显假、先改什么、怎样确认改对了。** `$visual-realism` 适用于三维模型、渲染图、照片和视频，可配合 Sculta、Blender 和其他 PBR 工具使用。

比如，椅脚和地面之间有一道亮缝。先从侧面查椅脚是否真的落地。如果几何已经接触，再检查阴影。这样可以避免把椅脚埋进地板，或用一圈黑色遮住问题。

[技能指令](SKILL.md) · [诊断示例](examples/diagnosis.md) · [表面与工具对照](references/surfaces.md) · [参与贡献](CONTRIBUTING.md)

## 快速开始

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

**需要修改工程**时，请提供可编辑文件、允许修改的部分和交付要求。执行改动需要助手能访问对应工具。技能本身是 Markdown 指令和参考资料，使用时无需安装 Python，也不包含渲染器、模型、贴图或自动评分程序。

> 用 $visual-realism 检查从 Sculta 导出的 GLB。在 Blender 里核对材质槽和粗糙度，保留外形与装配尺寸。另存修改版，用同一机位和另一种光照分别复核。

如果还需要从图纸或文字开始建模，可搭配独立的 [Sculta 与 Blender 三维建模技能](https://github.com/Richard2091/sculta-blender-scene-skill)。模型交接、材质通道与跨工具验证方法见[表面与工具对照](references/surfaces.md)。

## 项目文件

| 文件 | 用途 |
| --- | --- |
| [SKILL.md](SKILL.md) | 触发条件、六项检查和交付要求 |
| [agents/openai.yaml](agents/openai.yaml) | 界面名称、简短说明和默认提示词 |
| [references/surfaces.md](references/surfaces.md) | PBR、Sculta、Blender 与 glTF 的检查方法 |
| [examples/diagnosis.md](examples/diagnosis.md) | 从用户请求到验证步骤的案例 |

遇到问题可以[提交 Issue](https://github.com/Richard2091/visual-realism/issues)。提交前请移除私人路径、客户资料和未经授权的素材。

## 许可证

本项目采用 [MIT 许可证](LICENSE)，版权归 Richard2091 所有。
