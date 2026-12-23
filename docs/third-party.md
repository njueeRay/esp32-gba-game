# 第三方来源与授权建议

**决策建议　保持私有，优先准备源码、统计表和研究文档。** 下列选型尚未生效，不是项目授权书。对照基线为 PR 50 的 `adcdc09`。历史输入与固件摘要保持不变。

## 许可证怎么选

| 资产 | 推荐方案 | 取舍及条件 |
|---|---|---|
| 有完整权利、独立编写的工具与板级适配 | [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) | 允许广泛复用，包含明确的贡献者专利授权条款。若希望公开分发时修改过的文件仍开放，可改选 MPL-2.0。先核实雇佣、合作及复制来源，不能把整个补丁目录统一改标 |
| 原创研究说明与图表 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 允许改编和商业使用，要求适当署名、链接及说明改动。不覆盖游戏画面、标志、音乐及引用素材 |
| 有权处置的纯数值表 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 降低合并与复算成本，保留建议引用格式。若强制署名是前提，选 CC BY 4.0。仅适用于可处分权利，不能据此公开私人信息或原始素材 |
| 外部代码、上游修改及第三方文本 | 逐文件保留原条件 | 属于上游文件的改动继续按相应许可提供。混合补丁按目标路径核对，不能用根级声明覆盖上游 |

先核清独立编写的范围。对照 `firmware/main`、实验头文件、生成脚本和板级初始化，确认是否移植了厂商样例或其他项目代码。Git 署名只能说明记录中的身份。确认后再增加分区许可、适用路径、排除项和署名方式。

## 已核实的源码范围

以 [mGBA 固定提交](https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2) 的 Git 树核验原件。[18 个路径清单](upstream.csv)包括 Git 对象号、原始 SHA-256、判断依据、版权头和 av50 补丁后摘要。基线补丁和 43 份实验补丁的目标都已检查。

| 范围 | 对照结果 | 分发前处理 |
|---|---|---|
| 16 个 mGBA C 文件 | 均有 Jeffrey Pfau 版权头及 MPL-2.0 声明。实验补丁的上游部分仅涉及这些文件中的 6 个 | 保留原声明和[许可原文](../firmware/LICENSE.mGBA)，为受覆盖的改动提供源码及获取说明，见 [MPL 第 3 节](https://www.mozilla.org/en-US/MPL/2.0/) |
| 根 CMakeLists.txt | 无独立文件头，位于上游项目根许可范围内，保守按 MPL 管理 | 保留来源与补丁，不能按独立原创脚本处理。首次公开前再确认路径例外 |
| [blip_buf.c](https://github.com/mgba-emu/mgba/blob/26b7884bc25a5933960f3cdcd98bac1ae14d42e2/src/third-party/blip_buf/blip_buf.c) | blip_buf 1.1.0，Shay Green，2003–2009。文件声明 LGPL-2.1-or-later。[基线补丁](../firmware/mgba.patch)修改三个函数的 IRAM 放置。av99 符号表确认三者存在 | 随附[上游 LGPL 文本](../firmware/LICENSE.blip_buf)。修改过的库文件需醒目标明变更和日期，提供对应源码。静态固件另审第 6 节 |
| [inih](https://github.com/mgba-emu/mgba/blob/26b7884bc25a5933960f3cdcd98bac1ae14d42e2/src/third-party/inih/LICENSE.txt) | Ben Hoyt，2009，三条款 BSD。av98 构建日志有编译记录，不据此断言最终链接 | 随附[原始声明](../firmware/LICENSE.inih)，保留版权、条件和免责声明，禁止未经许可借名背书 |
| ESP-IDF v6.1 | [根许可](https://github.com/espressif/esp-idf/blob/v6.1/LICENSE)为 Apache-2.0，工具链外置 | 逐个核对实际链接的组件、二进制库、通知文件和例外。根许可不能代替固件物料审查 |
| [esp_codec_dev 1.6.2](https://components.espressif.com/components/espressif/esp_codec_dev/versions/1.6.2) | 本机原包与[基线摘要](../firmware/README.md)一致，包内清单指向 [esp-adf 固定提交](https://github.com/espressif/esp-adf/tree/af7b72fb2b73d4f513d3cede01c13518ab216735/components/esp_codec_dev)。包根 Apache-2.0，device/zl38063/LICENSE.txt 为 Microsemi 2018 MIT | av99 配置启用 ES8311 和 ES7210，符号表可见两者。ZL38063 配置未启用。如另行转发完整组件包仍需保留该目录的 MIT 文本 |

## 复核与交付边界

在根目录运行 `python tools/check_sources.py` 核对提交内的许可摘要、路径和实验补丁。拥有未修改、LF 检出的固定上游源码时，将其目录作为唯一参数追加。工具会比较 18 个原件与三份许可。它不核实作者权利或完整链接清单。

**历史复现**沿用 [av50 步骤](../firmware/README.md)，不要改动原有补丁和哈希。已对隔离副本执行原始补丁及 `check_core.py`，18 项一致。

**拟公开副本**另留[附加说明补丁](blip-notice.patch)。完成历史摘要核对后，在独立的已打补丁的上游目录中用 `git apply --check` 校验该附加补丁的绝对路径，再用 `git apply` 应用。附加补丁只增加说明，已验证应用与反向检查，应用后源码摘要会变化。2026-12-21 是首次入库日，2026-12-24 是说明补录日，尚未证实三个函数修改的原始日期。先查原始变更记录，补齐日期，再对分发副本建立独立摘要。不要宣称这个副本已独立编译或与历史二进制一致。

**暂不发固件。** [LGPL 2.1 第 2、4、6 节](https://spdx.org/licenses/LGPL-2.1-or-later.html)需单独处理。建议选择可重新链接的交付方式，准备准确的修改库源码、应用对象或可用源码、链接脚本、工具及构建说明，实际替换库并重链验证。核对修改自用及为调试这些修改所需的逆向工程条款。还要核查其他链接库是否允许这种交付。只有应用镜像、补丁、符号表或哈希不能证明这一点。不发布游戏、密钥、整机备份、用户存档及回采。

**剩余决策**见[公开审查](publication.md)和[历史隐私](privacy.md)。
