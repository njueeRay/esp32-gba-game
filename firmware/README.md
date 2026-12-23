# av50 固件基线

[补丁许可及发布前核对](../docs/third-party.md)

这是一套立创实战派 ESP32-S3 实验台程序。使用 16 MiB Flash 的特定测试分区、八线 PSRAM、ST7789、ES8311 与 ES7210。入口为 [main/bench.c](main/bench.c)。程序依赖预置数据页、ROM 校验值和串口协议，空白开发板不能只刷应用镜像运行。先确认板型、布局和可读回的原厂备份。本仓库没有游戏、用户存档和完整 Flash 镜像。

## 怎样还原编译输入

1. 以 LF 检出 [mGBA](https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2) 提交 `26b7884bc25a5933960f3cdcd98bac1ae14d42e2` 到本目录的 upstream。仅在干净的独立检出中执行以下命令。补丁已包含前几轮的改动，不要再叠加 av34 或 av50 的增量文件。
2. 在本目录执行 `git -C upstream apply --check ../mgba.patch`，然后执行 `git -C upstream apply ../mgba.patch`。运行 `python check_core.py`，比较 18 个涉及的路径。服务端根 CMakeLists.txt 使用 CRLF，校验时按该格式比较。上游许可见 [MPL 2.0](LICENSE.mGBA)，第三方文件沿用各自声明。
3. 在 components/esp_codec_dev 放置版本 1.6.2。原组件包的 SHA-256 为 `f1484ce359b1161e5d320c0f184bb2ad9e8a7dc95294a0df7699bdcc81b43b83`。组件自述对应 [esp-adf 的组件目录](https://github.com/espressif/esp-adf/tree/af7b72fb2b73d4f513d3cede01c13518ab216735/components/esp_codec_dev)。
4. 受控编译环境使用 ESP-IDF 6.1、IDF_TARGET=esp32s3、IDF_COMPONENT_MANAGER=0，原镜像摘要为 `sha256:81893c71bb5e570088901f21def8684c25cd2a9020281bd01b843a7655edb18c`。在受控构建工作区用 config.av50 初始化 sdkconfig，先重新配置，再以 Ninja 双任务构建。使用平台提供的锁与隔离入口，不能把设备上的运行记录视为重新构建后的验收。

## 核对和恢复

- 从仓库根目录运行 `python tools/check.py`，核对本仓库的构建输入与统计表。SHA256SUMS 固定基础输入。对外部依赖另做校验。
- 实测应用 av50.bin 的 SHA-256 为 `bf25e7e0b0e91addda6bb9afdd3ee13213147f683fedadea9493f30b3a4bc908`。只有应用摘要匹配时才能直接沿用这次板测身份。不同构建时间、路径或配置均可能使镜像不同。
- 固定模式使用开关 3，动态模式使用开关 2，均启用 DMA 合并和 CPU1 绘制。只有测试装载和脚本按游戏区分。异步绘制只适配此软件后端；寄存器掩码不匹配或队列阻塞过久会中止。
- 回退使用本地核验过的 av42 应用及原有分区，不更改原始游戏和用户数据。本次历史补录验证了源码和补丁，不声称从新仓库生成了逐字节相同的镜像。
