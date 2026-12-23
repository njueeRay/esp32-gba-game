# ESP32-S3 上的 mGBA 实验

[游戏负载与扩展优先级](docs/game-workloads.md) · [整体优化复盘](docs/review.md) · [论文证据与局限](docs/paper.md) · [实板数据](docs/battle.md)

在立创实战派上，能否让《红宝石》按原速的 60% 推进，同时保持音乐连续？本仓库保存可复核的数据、改动理由和失效案例。所有数字都限定在具体设备、游戏脚本与采样窗口内。

## 先读结果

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

## 分支与交付约定

main 保存已经合并的代码与证据。实验目录是可独立应用的变体，当前默认仍为 av50。每项改动从 main 切出独立分支，提交说明写清动机、依据、影响与恢复方法。PR 合并后用主分支回读结果，保留实验编号及原始摘要。仪器日志、设备数据和文章待审素材保存在本机。本仓库不自动构建、刷写或对外发布。

[资料分区与生命周期](docs/lifecycle.md)
