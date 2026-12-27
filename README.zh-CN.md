# 光谱采集程序开发 Skill

[English](README.md) · [Skill 入口](skills/spectroscopy-acquisition/SKILL.md) · [模拟程序](skills/spectroscopy-acquisition/assets/scan.py) · [MIT 许可](LICENSE)

这个 Skill 帮助实验组把采集软件分成扫描计划、仪器接口、帧校验、数据处理、存盘和界面六部分。你可以先在笔记本上检验扫描顺序和异常恢复，之后再为自己实验室的相机、快门、位移台和源表实现接口。示例全部使用合成光谱，不含真实接线、实验数据、厂商驱动或可操作硬件的入口。

## 在 Codex 中使用

向 Codex 发送下面一行，安装后可在下一轮对话调用。

```text
请用 $skill-installer 安装 https://github.com/k-telux/spectroscopy-acquisition-skill/tree/main/skills/spectroscopy-acquisition
```

也可以把仓库里的整个 `skills/spectroscopy-acquisition` 文件夹复制到自己的 Codex 技能目录（通常为 `~/.codex/skills/`）。已修改过同名 Skill 时先保留旧副本。

下面这段可以作为开工时的需求。

```text
请用 $spectroscopy-acquisition 帮我写双栅压光谱采集程序，第一版只连模拟仪器。
给出栅压二维路径预览，显示每点读回和光谱。模拟第 6 个点丢帧、Stop
与关门失败同时发生，验证旧数据能恢复，设备状态不明时不会自动重扫。
```

## 先跑一个能核对结果的例子

使用 Python 3.11 或更新版本。无需第三方库。下载或克隆仓库后，从仓库根目录运行。

```sh
cd skills/spectroscopy-acquisition/assets
python -B test_scan.py -v
python -B scan.py --mode cw --out sim-runs
python -B scan.py --mode paired --outer delay --out sim-runs
python -B demo.py
```

建议在临时副本中运行。失败记录可能包含电脑上的完整路径，对外分享前请检查并移除私人信息。

前两次扫描各用两个合成偏压。[三偏压演示](skills/spectroscopy-acquisition/assets/demo.py)展示了如何定义其他坐标。CW 模式中，724 nm 处的三次结果依次为 1030、1050、1070 counts。泵浦探测模式先固定延迟扫完三个偏压，再换下一个延迟，共 12 点、48 帧。

恢复示例需要支持硬链接的本地文件系统。只有完整写入后才会生成正式 CSV。写入失败可以重试，已有结果不会被覆盖。如果完成和中断标记同时存在，请先隔离该次扫描并核查数据。

演示还会在第 6 点丢失最后一帧 ON。复制终端打印的恢复命令，在新进程运行。程序会从已提交的前 5 个点重建部分表格。第 6 点的残缺数据不计入结果，也不会自动续扫。恢复示例只适用于这组固定模拟数据。

每次扫描独立建目录。`plan.json` 保存计划与来源，`point-N.json` 保存完整点的原始帧、坐标读回和计算结果，`spectra.csv` 供画图和分析。只有写出 `complete.json` 才能视为完整扫描。缺少它时，即使没有生成 `incomplete.json` 也应按中断处理。

CW 取计数平均，泵浦探测先对每一对计算 `(ON − OFF) / OFF` 再平均。某个波长有一对 OFF 非正，该点对应的比值在 CSV 里留空，在 JSON 中为 null。

## 从示例换到实验室设备

先按[控制流程](skills/spectroscopy-acquisition/references/controls.md)核准设备身份、量程、通道归属和输出恢复策略。再按[帧与文件校验](skills/spectroscopy-acquisition/references/data.md)确认帧号、曝光、相位及波长标定的真实来源。最后用[验收清单](skills/spectroscopy-acquisition/references/acceptance.md)逐项检查异常分支。

示例中的数值和精确相等判断只适合模拟。实际仪器的容差、允许范围、联锁和停止动作必须根据实验条件核定。代码只验证了离线行为。
