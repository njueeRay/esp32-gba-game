# ESP32-S3 上的 mGBA 实验

[分区授权](LICENSE.md) · [第三方来源](docs/third-party.md) · [历史隐私与发布路径](docs/privacy.md)

在立创实战派 ESP32-S3 上，能否同时推进游戏、绘制画面并保持音乐连续？这里提供实验固件源码、独立补丁和可复算的测量记录。**当前为私有研究仓库，尚未发布可直接刷写的游戏机固件。** 不含游戏镜像、存档或原始录音。

[**工程技术版**](docs/technical-overview.md)　实板基准 · 架构与时序图 · 核心优化 · 复算与移植

**技术长文**　[在 ESP32-S3 上跑 GBA，为什么最先露馅的是声音？](docs/gba-on-s3.md) 从《红宝石》的一次断音讲起，理解模拟、绘图、播放怎样互相影响，以及什么情况下值得复用 S3。

## 第一次复算，无需开发板

在仓库根目录使用 Python 3.10 或更高版本。此例只用标准库，无需联网。Windows 也可将 `python` 换成 `py -3.10`。

```sh
python tools/first_result.py
```

预期输出

```text
av99 mode 2 | joint 15/15 | missing 0 | over 50 ms 133/3822 | worst last P95 60.669 ms
av99 mode 3 | joint 15/15 | missing 0 | over 50 ms 84/3822 | worst last P95 51.859 ms
```

[av99](experiments/av99/README.md) 在同一固件中比较两种声音处理策略。两档都提前保护可预告的存档重载，3 档还限制慢帧后的额外重复音频。四款游戏、七种场景，每档 15 段，每段 12 秒。两档均无原始缺样。3,822 个共同有声帧中，音画偏差超过 50 ms 的帧从 133 降至 84。**按末次重复播放计算，最差一轮的 P95 仍为 51.859 ms。** 联合通过只适用于指定窗口和验收口径。

[复算脚本](tools/first_result.py) 从[事件表](data/av99/events.csv)等记录重建[配对](data/av99/paired.csv)、[长尾](data/av99/tails.csv)和[场景](data/av99/scenes.csv)结果。它无法从原始声音重新估计回采延迟。遇到校验差异，先检查是否使用同一提交的完整数据，再按[贡献指南](CONTRIBUTING.md)报告。全量检查运行 `python tools/check.py`。

## 选择版本

| 想做什么 | 从这里开始 | 适用边界 |
|---|---|---|
| 看硬件与构建输入 | [av50 基线](firmware/README.md) | 依赖特定数据分区，空白板不能仅刷应用 |
| 研究稳定性 | [av68 回退验证](docs/soak68.md) | 历史长稳不能替代新版本实测 |
| 研究双核调度与音频 | [av96](experiments/av96/README.md) · [av98](experiments/av98/README.md) · [av99](experiments/av99/README.md) | 各版独立应用到指定基线，不能按编号连续叠加 |
| 查其他游戏 | [负载与优先级](docs/game-workloads.md) · [版本索引](docs/battle.md) | 菜单、教学、脚本实玩与通关分开判断 |

[整体复盘](docs/review.md) · [证据与局限](docs/paper.md) · [数据口径](data/README.md) · [授权与公开准备](docs/publication.md) · [贡献](CONTRIBUTING.md) · [安全报告](SECURITY.md)

<details>
<summary>历次实验、失败案例与原始数据入口</summary>

### 实验沿革

[av98 重载分解](experiments/av98/README.md)将可预告重载三轮缺样从 17 点降到 0。[av99 跨游戏复核](experiments/av99/README.md) 两档均通过 15/15 组，超过 50 ms 的共同有声帧从 133 降至 84。末次播放 P95 上界仍有 51.86 ms，保留实玩候选，实板已恢复 av68。

[双核绘制交接](experiments/av96/README.md)让 Apotris 在相同绘制预算下超过 80% 原速。[av97 的两套落块输入](experiments/av97/README.md)各跑三轮，候选平均约 96.67% 和 94.86%，六段录音合计原始缺样 2,087 → 0。当时《红宝石》重载仍有短缺，保留 av68 作为实板基线。

[此前的启动和转场复核](experiments/av91/README.md)新增 104 个回采窗口。av91 缺样下降 56.2%，但超 50 ms 的共同有声帧占比从 3.70% 增至 5.63%。保留实验候选，实板已恢复 av68。

[av61–99 版本 Index 与首战复盘](docs/battle.md)及[av68 独立复核](docs/soak68.md)记录三版半小时首战循环。av67 在预热后最低 61.21% 原速，LCD 平均更新 13.06 Hz。av68 首次运行中断，重测预热后独立完成 1,816.17 秒，最低 61.12%。仓库 firmware 仍提供 av50，后续版本均为独立实验补丁。

- [按版本查找实验](docs/history.md) · [博客取材路线](docs/story.md) · [数据口径与复核](data/README.md)
- av50 开启 MIC3，固定隔帧绘制达到原速的 59.76%。动态档达到 62.46%，屏幕更新频率却从 17.85 降到 16.17 Hz。详见[四次同镜像对照](data/history/flex50.csv)。
- av42 的 30 分钟脚本有 315 个源音频峰值为零的区间。该记录只能验证这个脚本的稳定性。详见[分段数据](data/history/soak42.csv)。

运行 `python tools/check.py` 可在没有板卡和游戏文件时复核已归档的数字。仓库中的实验结果不构成游戏兼容性或量产放行承诺。

[av70 固定与动态对照](experiments/av70/README.md) · [av71 增量与 MIC3 分窗](experiments/av71/README.md)

[av72 按键和中断](experiments/av72/README.md) · [av73 双核重叠](experiments/av73/README.md) · [av74 观测开销](experiments/av74/README.md)

[av74 独立长稳](docs/soak74.md) · [帧内音频](experiments/av75/README.md) · [送数周期](experiments/av76/README.md) · [慢帧保护](experiments/av77/README.md) · [跨场景](experiments/av78/README.md) · [按负载预留](experiments/av79/README.md)

## 固件

[av50 的构建输入与回退说明](firmware/README.md)给出 mGBA 固定提交、完整补丁、外部组件、配置和实测固件摘要。

## 持续有声验证

[av54 的 30 分钟记录](experiments/av54/README.md)覆盖 718 个有声区间，正式段无新增缺样。抽查画面不变，不能推断连续战斗也通过。

[av56 双核等待分解](experiments/av56/README.md)给出两轮扫描线、背景、队列与帧尾的耗时。诊断数值不能直接相加。

[av57 直放入口的音频储备](experiments/av57/README.md)对比增加一块储备后的队列余量与音画差。

[av58 队列回收与六款游戏试验](experiments/av58/README.md)中，红宝石无回采的单次读数达到 60.04%，开启回采却只有 59.84%。Apotris 该轮操作序列不匹配，单独标注。

[av60 修正后的 Apotris](experiments/av60/README.md)通过相同输入的八个画面与源音频检查点。比较结果应取 43.74 FPS，误用脚本的 49.55 FPS 只用于复盘。

</details>

## 分支与交付约定

main 保存已经合并的代码与证据。实验目录是可独立应用的变体，当前默认仍为 av50。每项改动从 main 切出独立分支，提交说明写清动机、依据、影响与恢复方法。PR 合并后用主分支回读结果，保留实验编号及原始摘要。仪器日志、设备数据和文章待审素材保存在本机。本仓库不自动构建、刷写或对外发布。

[资料分区与生命周期](docs/lifecycle.md)
