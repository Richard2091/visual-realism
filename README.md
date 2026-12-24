# 现实感 · Visual Realism

[![技能检查](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Richard2091/visual-realism/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**给一句描述或一张参考图，让助手按你的题材建模，自己试做、看图、改进，并留下可编辑的文件。** 也能把已有工程做得更可信，或只分析一张画面哪里显假。

> 用 $visual-realism 做一个【你想要的主体或场景】，用于【用途】。请直接建模，自行预览并修正，给我可编辑工程和效果图。

把括号换成你的想法即可。只写主体也能开始。没有固定模型、必选软件或统一的棚拍风格。

## 第一次使用

1. 解压分享包或 GitHub 下载的 ZIP。若目录名为 `visual-realism-main`，将它改成 `visual-realism`。确认得到 `visual-realism/SKILL.md`，旁边有 `agents`、`references`、`scripts`。保留整个目录。
2. **项目使用**　把整个 `visual-realism` 文件夹放到项目根目录的 `.agents/skills/` 下。**个人使用**　放到用户目录下的 `.agents/skills/`。选一个位置即可。已有同名技能时先备份并更新原位置，避免两份同时生效。
3. 在能读取本地技能的助手中打开项目，新开会话并输入 `$visual-realism`。如果无法识别，先查目录有没有解压出两层同名文件夹，再检查助手支持的技能目录。也可直接把解压后的文件夹交给能读文件的助手，要求先读 `SKILL.md` 再按任务引用其余文件。

技能给助手提供建模方法和可选工具。看图分析只需要助手能读图。要实际产出三维工程，助手还需要能调用建模软件并保存文件。附带的五个工具在 Blender 内运行，不用另装系统 Python、Sculta 或其他技能。使用已有工具链时可跳过这些脚本。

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

## 想要什么，直接说

| 目的 | 可以复制后改写 |
|---|---|
| 试方向 | 用 $visual-realism 按我的描述建模。先解决比例和结构，交可编辑的初版和两张能看出差异的预览，暂时不要花时间渲大图。 |
| 按参考制作 | 用 $visual-realism 根据附图建模。保留最有辨识度的轮廓和材质，图里看不见的部分请合理补足并注明。给我可编辑工程和主视图。 |
| 做完整环境 | 用 $visual-realism 做一个可以从近处走到远处的场景。统一前中后景的尺度、光向和遮挡，从两个位置检查，交付工程和预览。 |
| 优化已有作品 | 用 $visual-realism 在副本上优化这个工程。保持外形、尺寸和机位，改善材质和受光。给我同机位对比，并换个角度检查。 |
| 只看问题 | 用 $visual-realism 看这张图为什么显假。先讲最影响观感的一点，给一个能验证原因的方法，不修改文件。 |

有确切尺寸、要保留的标志、使用平台或能否运动等硬条件，直接加在同一句里。无须预先选择建模技术或填写参数表。

## 按需查看示例

完整仓库的 [examples 目录](https://github.com/Richard2091/visual-realism/tree/main/examples) 保留了三组可运行的建模示例、旧版中文命令和[诊断案例](https://github.com/Richard2091/visual-realism/blob/main/examples/diagnosis.md)。只有明确选择示例时才会生成对应模型。通用分享包可独立使用，无需下载示例。

## 如何判断交付质量

- 从轮廓和比例看得出目标，换个角度也能解释关键结构。形态应符合材料、受力或生长方式。
- 该接触的地方确实接触，悬挂、腾空、开放曲面等按原本用途判断。能动的部分在运动中保持约束。
- 反光随观察条件变化，纹理跟随表面，阴影与光源和遮挡相符。最后在目标画幅或软件里复核。
- 模型能重新打开和编辑，关键比例、材质和依赖明确。知道哪些是推断，哪些经过实际验证。外观模型需要另做工艺验证才能用于生产。

## 按需深入

[技能入口](SKILL.md) · [建模决策](references/modeling.md) · [材质](references/surfaces.md) · [投影与反射](references/lighting.md) · [连续镜头](references/motion.md) · [实拍合成](references/integration.md) · [平面接触](references/contact.md) · [工具用法](references/tools.md)

可选脚本支持几何与材质构造、静态模型预览、保存后网格检查、逐帧平面接触测量和光影对照。脚本在 Windows、Blender 4.5.18 LTS 上验证。其他版本和系统需先试小样。效果取决于任务、参考资料、执行工具和复核过程。没有固定出图时间或自动质量评分。

按 [MIT 许可证](LICENSE) 分发。转发或改编时请保留许可和版权声明。
