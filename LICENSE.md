# esp32-gba-game 分区授权

Copyright © 2026 njueeRay

本声明适用于本版本中由 njueeRay 独立创作并有权许可的部分。按下表分别授权。上游文件、派生修改、引用内容及第三方权利优先按其原有条款处理。历史提交用于追溯，不能据本声明推定已删除的材料也获得授权。

| 适用内容 | 授权与使用 |
|---|---|
| tools、experiments 中的自有 Python 工具，firmware/check_core.py，自有 C 源码与头文件，独立的工程配置、分区表和构建脚本 | 依 [Apache License 2.0](LICENSES/Apache-2.0.txt) 授权。使用须遵守许可条件，按原样提供，无明示或暗示担保。代码片段沿用所属代码条款 |
| 各目录 Markdown 的原创说明、分析文字和自绘图表 | 依 [CC BY 4.0](LICENSES/CC-BY-4.0.txt) 授权。署名 njueeRay，注明作品 esp32-gba-game、来源与[许可链接](https://creativecommons.org/licenses/by/4.0/)，说明所作更改 |
| data 下 CSV 中有权处分的自测数值 | njueeRay 对这些数据适用 [CC0 1.0](LICENSES/CC0-1.0.txt)。建议附实验版本、表名和复算方法。游戏名称、引用文字、外部数据及来源索引不在此范围 |
| firmware/mgba.patch、experiments 中各补丁 | 按修改目标逐段区分。上游 mGBA 文件及根 CMakeLists.txt 的修改按 [MPL-2.0](firmware/LICENSE.mGBA) 提供。独立板级 main/bench.c 和 main/capture.h 的自有修改按 Apache-2.0 提供。下列音频库例外优先 |
| blip_buf.c 的修改及 docs/blip-notice.patch | 依 [LGPL-2.1-or-later](firmware/LICENSE.blip_buf) 提供。保留原声明，使用[固定上游及补丁](firmware/README.md)核查源码和修改记录 |
| inih、其他第三方内容、许可原文 | 保留 [inih 三条款 BSD 声明](firmware/LICENSE.inih)和其他各自条款。许可文本、版权通知本身沿用原条件 |

[来源与例外](docs/third-party.md)列出逐文件依据。[上游清单](docs/upstream.csv)、校验摘要和版本标识用于核验来源，不向使用者授予所指向作品的权利。上述授权不涉及游戏、音乐、画面、商标、厂商固件或第三方二进制库。
