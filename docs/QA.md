# 验证记录与 Z7X 验收清单

<a id="fix-137-20261202"></a>
## 2026-12-02 · 1.3.7 / code 18：PARTIAL_WITH_RETAINED_FAILURES

本轮冻结保留了失败与范围限制，不是全量通过或稳定 Release。四窗口同屏已从产品范围移除；普通单窗、标签、用户触发的网页弹窗、共享偏好和分页保留。普通弹窗父子合计最多四页，不承诺四路同屏 / 同时播放。生产、独立 framework 及 native 的历史四路失败不改记 PASS。

| 本轮范围 | 正式结果 | 验收边界 |
| --- | --- | --- |
| 生产移除与保留功能 | 四窗入口 / Activity / Manifest / 交接状态 / 手机专用路由移除；普通标签、弹窗、分页及共享偏好保留 | 不清空用户收藏、标签、快捷入口或订阅；四路 FAIL 仍保留 |
| 候选与签名 | 1.3.7 / code 18；140270 bytes；原签名连续性和安装 pull 身份核对 | APK SHA-256 `2a1b15bad2661ccd5eeec878ec05b99841d7162e37dd9e0dd76af0397d8e620d`；原构建进程 exit=null / UNKNOWN，不能用成功日志 / 产物补成 0 |
| 最终宿主 r3 | 统一入口 8 个 Java 主类 / 6 组 Python 生命周期；native-entry 12；phone-only 14，三个进程 exit 0 / PASS | host-only，不代替设备渲染、真实网络或长期稳定；普通标签为 7 个生产方法 / 9 场景 / 50 检查 / 8 实际源码负对照，共享分页独立运行 |
| 全部正式设备尝试 | 19 次：13 PASS / 6 FAIL / 185 条检查 | 历史尝试完整保留；检查是记录条数，不是唯一覆盖率 |
| 最新环境 / 任务范围 | 14 个：13 PASS / 1 FAIL / 166 条检查 | 唯一仍为 FAIL 的最新范围是实机 full-controls r1；phone-only 单列，不替代它 |
| 模拟器 r5 最终队列 | widgets 24 / remote 22 / full-controls 13 条检查 PASS，计划项完成 | full-controls 另有 SKIP 1；无继承检查，13 = 12 条业务 + 1 条清理 |
| 实机已通过的限定范围 | navigation r2 5 / widgets r2 24 / phone-only r3 6 / remote r3 22 | 分组独立，不合成完整控制或全量稳定通过 |

### 失败与清理边界

- 模拟器 certificate r1 FAIL 保留；后续只在有界 fresh-read 的驱动恢复后独立 r2 PASS，不反写首轮。tabs r2 恢复原活动标签数 1 / selected 0，但最近关闭项有意变为 QA B，不是完整用户状态恢复。
- 模拟器 full-controls r2 预期首字符长度 1、观察 0，未执行 Save，根因未知；其初始地址标记只证明重开 / 调度，不是原 URL 精确恢复。
- 模拟器 widgets r3 为宿主 socket 10055，只有模式恢复；reverse / UI 清理未完成，完整清理 UNKNOWN。r4 为 daemon 握手阶段失败，属于环境阻塞，不据此认定产品缺陷。实机 remote r2 是 ADB input.keyevent 返回 1，不能唯一归于 10055 或产品；恢复模式不等于完整清理。
- ADB 数字主机实验 r2 自动启动返回 10061；r3 清除 socket 环境并显式以端口 5038 启动后成功，不证明泄漏或唯一根因修复。
- 实机 full-controls r1 FAIL 的 11 条记录为 10 业务 + 1 清理，失败点是 exec-out cat 读取，未证实为 stop-listener 断言失败。布局、标签和快捷基线仅部分恢复，原 URL / 主页精确恢复未证明。

### 最新模拟器完整控制 r5

full-controls 的 13 条 fresh 检查不继承旧轮；已有标签切换因仅一个标签或存在非 fixture 用户标签而 SKIP 1，页面予以保留。为保护最近关闭数据，本轮排除新建 / 关闭标签。最终清理记录确认生成快捷入口已删除、原标签及排序一致，原布局 / 选中标签恢复，所建手机服务 native-disabled、监听关闭及 session 停止均确认，新增崩溃记录为 0，cleanup_in_progress=false。

initial_address_reopened 只证明重新发出打开请求，没有初始原生地址两次精确回读，不能称完整页面状态恢复。该报告没有 cleanup_errors 字段；字段缺失不是空数组或所有清理成功的证明。full-controls 的监听失败探针接受较宽的 OSError / HTTPException，比下述 phone-only 的窄异常允许列表弱；不得为它继承 phone-only 七步清理或两次精确地址证明。

### 实机 phone-only、收尾与电源

phone-only r3 的 6 条是 5 条 fresh 手机控制业务 + 无新增崩溃，不继承 full-controls；明确排除标签、布局和快捷入口 CRUD。七个显式清理步骤全部 PASS，所建 session native-disabled 并按窄异常允许列表确认监听关闭，初始原生地址两次精确读回；未恢复原滚动 / 历史。运输为 ADB forward，不是实际手机 Wi-Fi。remote r3 的 22 条另列。

最终清理 / 电源审计在电源尝试前两次读回原生主页；两个 codec QA 探针实际卸载，另外两个 QA 包本已不存在，最后四个均不存在。五个定向 UI 路径原先就不存在，不称作五次删除；forward / reverse 列表为空，只涉及自有 QA 范围，不是清空设备用户数据。reboot -p 返回 129、svc power shutdown 返回 137，之后可读状态仍为 Awake / Display ON；显式 sleep keyevent 223 返回 0，但随后状态读取返回 1 / 空或连接关闭。因此最后成功的 Awake / ON 在 sleep 之前，sleep 后关屏、睡眠及完整断电均未验证。

### 媒体、历史证据与交付范围

独立 framework 长素材无循环先建立 1 / 2 / 3 路前提，四路一路错误 3 停帧，其余推进。native 是同次启动、framework fresh 后对照，一实例 render / stopFailed，其余三路真实输出与 GL 推进；最终 released 和 fresh 不覆盖异常。证据指向设备原生媒体 / codec 资源路径，具体原因未知；本次 AVC 枚举只暴露 vendor、未列 Google 名称，不证明所有软件 codec 不存在或固定三路上限。官方站原直接超时保留；后续 r3 网页成功说法因空工具结果、无可验证正文 / 来源 ID 已撤回，依据是此前保存的 AOSP 官方源码镜像；上游问题保存文本不构成本机已验证补丁。

历史恢复缺口原为 19 份，本轮从有界已扫描材料中精确恢复 2 份原始字节，经源切片、预期 SHA、JSON 及稳定性独立复核；当前剩余 17 份未找到，不等于物理不可恢复，不把原始哈希当可恢复凭证。旧时点 19 份结论及全部 FAIL / UNKNOWN 保持原样；恢复两份不能推导出全面删除许可。

真实账号 / Drive、真实手机 Wi-Fi、全部订阅 / 节点与自然更新周期、全部公共站点、DRM、高码率与长期稳定均未全面验收。本文仅记录本轮验收 / 冻结，上传与恢复另以实际收据确认。报告原文保持私有；完整文件名、哈希与计数见 [本版证据](TESTS.md#fix-137-20261202)。以下旧版本为冻结历史。

<a id="fix-136-20261201"></a>
## 2026-12-01 · 1.3.6 / code 17：IN_PROGRESS_WITH_KNOWN_FAILURE

本节为本轮开发候选的进度快照。生产代码补充全屏归属、旧回调隔离、异常路径资源释放，以及单窗口与四窗口之间的标签页交接。5 个生产宿主回归组与 9 项基础回归均 PASS，原签名构建及本地产物身份核对完成；生产候选已安装到实机并 pull 回核对哈希，完整生产实机验收待确认。独立 QA 对照不等于 1.3.6 生产候选实机已通过。以下 1.3.5 及更早冻结记录完整保留，其中“当前”均指各自时点。报告原文保持私有，仅公开范围、终态与 [路径 / SHA-256](TESTS.md#fix-136-20261201)。

| 范围 | 已确认结果 | 边界 |
| --- | --- | --- |
| 1.3.6 / code 17 生产宿主回归 | 5 个生产回归组和 9 项基础回归均 PASS | 分别记录各组场景 / 断言 / 负对照，不重复合计，不代替实机渲染 |
| 12-01 旧生产构建与安装 | 1.3.6 / code 17 原签名构建 PASS；144366 bytes；实机安装后 pull 回字节哈希一致 | APK SHA-256 `16117f65cbc90ca18b4128b78712e9f5fcfaaccdbe6c40b5686145f7103a9dd7`；确认旧候选身份，不代替完整生产实机验收 |
| framework WebView 短素材 r2 | 1 / 2 / 3 路阶段 PASS；四路阶段 FAIL | 流 2 错误 3、暂停且时间 / 解码帧停止；其余三路在该阶段推进 |
| 短素材 r2 后续恢复 | pause-all、single-after-pause、release-elements 阶段 PASS；随后驱动 ERROR | fresh 点击前 ADB 操作失败，原始总态 ERROR；不覆盖已观测的四路 FAIL，也不记整套 PASS |
| framework WebView 长素材 r3 | `driver_result=PASS`、`media_result=FAIL` | 120 秒无循环素材的初始单路已零帧、未就绪；未建立洁净单路前提，不作为独立四路重现 |
| 新启动后 framework 长素材 cold-r4 | 完整 10 阶段；driver PASS / media FAIL；1 / 2 / 3 路 PASS，四路 FAIL | 120 秒素材、无循环、seek / wrap 为 0；四路仅流 2 错误 3、暂停并停在 167 帧，其余三路推进 |
| framework cold-r4 后续恢复与清理 | 暂停、恢复单路、释放元素、同 WebView fresh、销毁 view、重建单 WebView fresh 均 PASS；清理错误 0 | 新启动后进行，启动预检 uptime 约 53 秒；恢复单路 / 同 view fresh 使用健康 view 0，重建 fresh 使用新 view，不证明故障 view 2 恢复 |
| 旧 native vendor-r1 | 单路 / 三路阶段 PASS，四路 FAIL；release-all 失败、fresh 跳过 | 首路 input PTS 为 8,000,000 微秒，触及短素材循环边界；旧报告缺少独立 GL 心跳，不能归为固定三路硬件上限 |
| 旧 native Google 名称 r1 | 所有阶段 create 时 `illegal_argument`、零输出 | 该次显式名称创建失败；当时没有运行时 codec 清单，不证明所有软件 AVC decoder 都不存在 |
| 新 native QA 工具 | 32 项离线自测 PASS；隔离 APK 构建、签名、对齐及 DEX 隔离 PASS | 新增长素材 / no-loop、EOF / seek、独立 GL 诊断及受限 codec 清单；工具构建不是设备结果 |
| 增强 native 长素材 vendor-long-cold-r2 | 单路 / 三路 PASS，四路 FAIL；其余三路真实输出与 GL 消费继续推进 | 旧 id 1 在 render 报 illegal_state，并记录 stopFailed；无循环、未到 EOF、seek 为 0 |
| 增强 native 释放与 fresh | 全部实例最终 released=true，fresh id 4 PASS；驱动清理错误 0 | 不覆盖 id 1 的 stopFailed；同一次启动、framework fresh 成功后运行，并非独立冷启动 |
| 增强 native 运行时清单 | 当前 video/avc 解码查询暴露 1 个 vendor decoder；未暴露 Google 名称 | 仅限该次查询，不外推其他格式或所有软件 codec；不改写旧 Google 创建失败 |
| 12-02 凌晨 onDestroy 宿主 / 编译 | Main / Popup 17 场景 / 259 检查、14 个负对照通过；五组宿主回归与独立 Java 编译 PASS | `host-on-destroy-r3` 为 host-only、ADB 0、apk_built=false；当时两文件未提交，未进入上列已安装 APK |
| 生产入口两份 r1 | 原始 FAIL 保留；`UNKNOWN_ORCHESTRATION_CONTAMINATED` | 调度区间可能重叠；不归因产品、入口或媒体，以独立串行结果另记 |
| 生产入口串行 r2 | 原始 FAIL；16 项检查，release_passed=true、清理错误 0 | 不把分项检查或释放成功合为整套 PASS；入口 / 媒体因果不能由总态反推 |
| 四路后的单路 / 新进程启动单路 | 两轮分别 FAIL、0 项检查通过；正式新进程单路 pending / error 0 / ready 1，时间与解码帧 0、缓冲 0–8 秒 | 不将正式新进程末态写成旧轮 error 4；尾部 PID 是 finally 再次 stop / relaunch 后的 PID |
| force-stop 资源回收对照 | 原四个登记 codec client 清零，随后新单路仍未恢复媒体 | clients=0 属清理后观察；不能证明失败瞬间无 codec、正常生命周期释放 PASS 或唯一根因 |
| 12-02 上午新生产构建 | 1.3.6 / code 17 原签名构建 PASS；144366 bytes；CRC / 原证书核对通过，无测试伪件 | APK SHA-256 `2d3a1130e2f2417c9dffd02566372c02ef741717656c404c4bf4c494a50b5f68`；包含 Main onDestroy 和 RemoteWebView 生命周期修复，旧实机结果不移植到新包 |
| 12-02 统一宿主 / Remote 专项 | 原 8 个 Java 主类及 6 组生命周期入口实际 PASS，exit 0、源码前后哈希一致；Remote 8 场景 / 423 检查、14 个负对照及独立编译 PASS | host-only，不替代 Android 绘制、媒体、设备生命周期或固件验收 |
| 12-02 模拟器安装身份 | 新 APK 安装成功，pull 回 SHA-256 与 2d3a1130 候选完整哈希一致 | API 28 / WebView 66.0.3359.158，physical_device_used=false；仅身份确认，不记媒体通过 |
| 单路驱动 PID 观测补强 | 启动后、video 观测结束 / 失败且 cleanup 前采样；18 项 host、8 个 mock 场景、4 个 mutation 负对照及 AST / JS / diff PASS | 保留 legacy pid_after 并标阶段；不反推旧报告，不把驱动离线验证写成设备结果 |
| 12-02 新 APK 模拟器 single-r1 | 单路短基线 PASS，时间与 WebKit 解码帧实际增长；独立复核安装 APK、原报告 / outcome 与源码绑定 | 测试 PID 3224；finally 清理后 PID 5753，阶段分离；不代表四窗、投影仪或长稳验收 |
| 12-02 新 APK 模拟器 entry-r1 | 入口播放→同时四窗→正常原生退出→同 PID 5753 Main 恢复 / 回放，33 项 PASS；保存标记与 scrollY=180 恢复 | 320×180 本地静音 H.264；公共检查点四路 mediaAdvance 各 >0.5 秒，但没有各路同窗口 decoded-frame 增量；入口 / 返回分别增长 10 / 11 帧，`codec_release_verified=false`，不是实机 / 高码率 / DRM / 长稳通过 |
| 12-02 新 APK 实机安装 / physical-single-r1 | 投影仪安装后 pull 回完整哈希与新 APK 一致；本次新启动、API 28 / WebView 66 受控单路短基线 2 项 PASS，原模式恢复、清理错误 0 | 总进度 +0.849882 秒 / +14 WebKit 解码帧、继续播放 +0.480003 秒 / +6 帧；测试 PID 15497、finally cleanup PID 20573，阶段分开；不代表四窗 / codec 回收 / 长稳 |
| 12-02 新 APK 实机 physical-entry-r1 | 正式 FAIL / exit 1，19 条已完成检查含退出 / 恢复项；四路共同推进未通过 | `/3` 错误 3、paused、time1.766229 / frame312 停止，JS 仍活跃；随后约 1 秒内其他三路各约 +1 秒 / +12 帧，不称四路全停；后续暂停 / 恢复 / 翻页等未到达 |
| 实机 entry-r1 正常退出 / 返回回放 | 正常原生退出、同 PID 20573、新 Main 标记及 scroll180 恢复通过；入口 / 返回各 +10 WebKit 解码帧，未使用 fallback / 默认最终 force-stop | 不覆盖共同四路 FAIL，`codec_release_verified=false`；回放后 1 个 AVC client 不证明泄漏 / 全部回收，logcat rc1 为 UNKNOWN；APK 与启动环境均变，不作修复因果归因 |

12-01 旧候选 APK 构建前的宿主范围分别为 Main / Popup 生命周期 13 场景 / 96 断言、5 个负对照；Multi 失败生命周期 12 场景 / 66 断言、9 个负对照；原四窗口全屏生命周期 7 场景 / 21 断言；单窗口 / 四窗口交接 10 场景 / 61 断言、5 个负对照；弹窗翻页 67 断言、10 个负对照。后续 onDestroy 宿主轮次另记 17 场景 / 259 检查、14 个负对照，不反写旧构建证据。这些检查组及基础回归范围分别保留，不累加为 Android 功能通过数量。

上午模拟器 single-r1 的初始到继续播放总进度为 +0.847444 秒 / +10 WebKit 解码帧，继续播放区间为 +0.479999 秒 / +6 帧。entry-r1 公共四路 mediaAdvance 增量分别为 +0.622495 / +1.000454 / +0.799340 / +0.810402 秒；入口与正常返回后的严格回放分别为 +0.547138 秒 / +10 帧和 +0.658556 秒 / +11 帧。旧 Main / owned pane 报告变安静、原生四窗退场且回放恢复，均不独立证明底层 codec 释放；未使用 fallback / 默认最终 force-stop，不将窗口末态解码帧总数冒充公共窗口帧增量。两份原报告及独立复核的完整 SHA-256 见测试证据。

四路媒体失败仍是已知阻断。新长素材 framework 与 native 对照已将复现范围收窄到设备原生媒体 / codec 路径，表明 WebView、浏览器布局及短素材循环不是必要条件；native 对照不是独立冷启动，不能由此认定固定三路硬件上限、唯一芯片故障或系统无错误。长素材测试、重启恢复与新探针仍按各自前置条件独立记录，HTTP Range 和跨进程媒体状态污染也未被确认为唯一根因。

12-02 凌晨交付边界：修复分支 `repair/1.3.6-lifecycle-20261201` 的 `8e78920` 已推送并远端核验，尚不是稳定 Release；onDestroy 新增源码当时未提交、未打包。02:00 前保存了 137 文件主检查点与独立最终增量，并通过源码 ZIP CRC / 逐文件 SHA、Git bundle、加密证据解密读回核验；主检查点与增量保持不可覆盖。原始失败、潜在敏感诊断与历史仅保存在 DPAPI CurrentUser 加密材料内，恢复依赖原 Windows 用户 / 配置，不提供跨机器恢复保证，不公开明文签名或私有配置。本地项目保留供继续验证。

投影仪的 `reboot -p` / `svc power shutdown` 返回 129 / 137，未确认生效；随后 00:34 遥控 POWER 后回读 Asleep、Display OFF。00:36 最后只读查询返回 1、无状态行，不推翻此前待机证据，也不能等同物理断电或重新 Awake。仅记录关屏待机已确认，完整断电状态未独立观测。没有 Windows 已关机或项目已删除的完成收据。

当前统一宿主入口在依赖缓存后为 `powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1 -Offline -Python python`，显式串行运行原 8 个 Java 测试主类及 6 个 Python 生命周期组，遇失败停止；可复制命令及组别见 [测试入口](TESTS.md#host-entry-136-20261202)。今日构建、宿主与安装身份和上列限定媒体结果分别记录，不预写其他尚无正式终态的回归，也不将昨夜物理结果绑定为新包实测。

交接恢复核查发现：19 份较早原始报告未在当前已扫描工作材料 / 外部归档中找到相同 SHA-256 字节副本，历史路径和哈希不等于可恢复凭证；本轮晨间源码、证据与 Git 历史读回仍通过，两者分开记录。扫描范围、脱敏清单及哈希见 [保全边界](TESTS.md#handoff-preservation-136-20261202)。该缺口阻止最终删除，当前工作树与签名恢复材料保留。

<a id="fix-135-20261201"></a>
## 2026-12-01 · 1.3.5 / code 16：PARTIAL_WITH_KNOWN_FAILURE

本节为当前 1.3.5 候选的独立分项记录。四窗口全屏归属修复已有宿主、模拟器和实机证据；四路同时播放及本轮完整实机导航仍有阻断，不将各次独立结果合并为全量稳定 PASS。验收记录冻结时，最终上传与本地项目清理未执行，后续状态以外部收据为准。下方 1.3.4 历史记录及所有原 FAIL、SKIP、中断继续保留。报告文件、终态与 SHA-256 见 [1.3.5 测试证据](TESTS.md#fix-135-20261201)。

| 范围 | 实际结果 | 解释与边界 |
| --- | --- | --- |
| 当前浏览器产物 | 1.3.5 / versionCode 16；144366 bytes | SHA-256 `8c025669b47171283b81f862d8bca868cb334bfc2cc472d69cd87c7ff7c4c4c8`；产物身份不代替功能验收 |
| 最后宿主汇总 r2 | 15 个检查组 PASS；基础数字检查 621 项、PhoneRemoteServer 协议独立通过 | 全屏生命周期 7 场景 / 21 断言；导航驱动 12、媒体 fixture 51、全屏驱动 28 项自测，32 份 Python 无 pyc，33 份生产源前后哈希一致；不重复合计或代替 Android 渲染 |
| 模拟器 / 实机安装身份 | 两端浏览器及管理器均 `installed_matches_dist=true` | 浏览器为当前 1.3.5 APK；管理器 1.3.1；不代替功能验收，第三个生产包仅在运行 / 清理范围核对保留 |
| 浏览器桌面 DOM fixture | 31 项 PASS；公开页面 NOT_RUN | 只限本地合成 fixture；不是实机或公开站点验证 |
| 模拟器全屏归属 r1 | FAIL，4 项已完成检查；返回主浏览器，`cleanup_errors=[]` | 原始失败保留，不能由 r2 覆盖 |
| 模拟器全屏归属 r2 | 12 项 PASS；返回主浏览器，`cleanup_errors=[]` | 验证全屏所属子页关闭、格子释放与复用、新会话及 Back；不测试视频解码 |
| 实机全屏归属 r1 | 12 项 PASS；返回主浏览器，`cleanup_errors=[]` | 合成 div 全屏；未改导航模式；不等于四路视频同时播放通过 |
| 实机四窗口逐路 r1 | `passed=true`，37 项检查 | 四路分别播放；`simultaneous_video_tested=false` |
| 实机四窗口同时 r1 | `passed=false`，失败前 13 项检查 | 一路在 `buffered=[[0,8]]`、`readyState=4` 时出现 `errorCode=3` 并暂停；其余状态不能补成四路同时 PASS |
| MainActivity / RemoteWebView 单页四视频 r1 / r2 | r1 ERROR、未播放；r2 FAIL，`all_four_advance_without_error=false` | r1 为组件名保护；r2 记录四次 206 / 每次准备体长 170250 bytes、play promise 均 fulfilled，原第三个视频错误 3 并暂停；两份 `cleanup_errors=[]` |
| 直接 framework WebView QA r1 | ERROR，尚未形成有效并发媒体结论 | 缺少非 null 默认 poster 导致 provider NPE；首轮报告及独立诊断保留 |
| 直接 framework WebView QA 有效 r2 | FAIL，`all_four_advance_without_error=false` | 无项目类 / 焦点注入，仅补缓存 Bitmap poster，HTML 与原断言未改；id2 错误 3 暂停，id0/1 最后停止推进且 ready2，id3 time0 / ready1 / promise pending / buffer `[0,6.159]` |
| 临时纯 WebView QA 清理 | 卸载成功、包缺失、自有 r2 UI dump 缺失均 true | `production_configuration_changed=false`；限该临时 QA，不表示本地项目已删除 |
| 系统 codec 元数据 | 普通 AVC 最大实例数声明为 4，secure 为 1；声明支持 fixture 尺寸 / 帧率 | 仅能力元数据，不是实测并发保证；不能据此认定硬件只支持三路 |
| 模拟器导航 r1 | FAIL，13 项已完成检查；`original_mode_restored=true` | 原失败保留；报告没有 `cleanup_errors` 字段，不推断清理零错误 |
| 模拟器导航 r2 | 独立 PASS，22 项；`original_mode_restored=true` | 未跳过光标专项，包含真实进程重启后的模式持久化；不称全程未重启；无 `cleanup_errors` 字段 |
| 实机完整导航 r1 | FAIL，完成 6 项；`original_mode_restored=true` | 前置遥控操作通过后视频 time0 / paused=false；`cleanup_errors` 两项为 reverse / UI dump；后续读回不覆盖该 FAIL |
| 实机运行 / 清理 r1 | FAIL；公开正文和 Main 前台可见，图像审阅未完成；周期任务匹配 0 | PNG 门禁拒绝截图的设备传输前缀；管理器处于 stopped，不能声称重启后周期任务自动保持通过 |
| 实机运行 / 清理 r2 | 限定 PASS，`cleanup_errors=[]` | 正常启动管理器后匹配 1 个周期任务，PERSISTED / 6 小时参数可见；三生产包保留，QA 与已知自有临时文件缺席，forward / reverse 为 0；公开 HTTPS 正文、前台及图像审阅通过，未见证书框 |

当前生产修复限定于四窗口全屏所属页面及回调生命周期，不是媒体解码问题的根因修复。逐路与同时播放均使用相同的 320×180、8 秒静音合成 H.264（170250 bytes，SHA-256 `e6628246294158f1ba2ce80f5c7f75f73fb6db9f452902fc512619e6c6f8aee4`），不外推高清视频、DRM、真实账号或长时间稳定。

MainActivity / RemoteWebView 对照说明复现不依赖 MultiWindow 布局；不含项目类和焦点注入的直接 framework WebView 有效 r2 也复现并发失败，可继续调查 provider / codec / 设备媒体资源路径，但不能唯一归因于硬件或固定三路上限。两种对照的状态不同：纯 QA 中并非全部 promise fulfilled 或全部缓冲完整，其他三路也未在最后区间持续推进。纯 QA 的四次 206 只记录每次准备体长 170250，未记录 completed，不能宣称完整送达；HTTP Range 不是已证实根因。历史零进度、重启后单路恢复及错误 3 分别保留，不串成已证实因果链。

运行 / 清理 r2 的截图仅按 PNG magic 定位，清除不超过 256 字节且以 Init wrapper 开头的设备传输前缀；本次去掉 45 字节后经 PIL 解码，未修改页面。管理器周期任务是在正常启动应用后恢复注册，未强制作业或更改订阅；自然 6 小时周期、stopped / force-stop 期间和重启后的自动调度仍未证明。r1 任务缺席与截图门禁 FAIL、导航 FAIL 均保留，后续限定读回不将它们改写为通过。

<a id="physical-retest-20261201"></a>
## 2026-12-01 · 1.3.4 历史实机分项验收：PARTIAL_WITH_KNOWN_FAILURE

本节记录 1.3.4 当轮已确认结果；下方 2026-11-30 节及其冻结状态保留为历史证据，不覆盖原 FAIL、SKIP、中断及未知项。各专项独立执行，不合并成一次无中断全套 PASS。原报告路径和 SHA-256 见 [当轮测试记录](TESTS.md#physical-retest-20261201)。

| 范围 | 已确认结果 | 解释与边界 |
| --- | --- | --- |
| 宿主基础检查 | 621 项数字检查 PASS；PhoneRemoteServer 协议独立 PASS | ProxyProfileStore 为 36 项；不把协议或专项自测并入 621 |
| 私有订阅工具 | 离线自测 11 项 PASS | 合成输入和保护分支，不证明真实订阅可用 |
| 遥控导航工具 | 主机自测 9 项 PASS | 不代替设备按键和绘制验证 |
| 临时 QA 输入工具 | 模拟器 10 项 PASS | 合成地址精确读回、非目标界面拒绝、取消与卸载；未请求导入真实订阅 |
| 临时 QA 调度快照 | 模拟器 6 项 PASS | 只读聚合快照；观察到持久化、周期 6 小时、需网络的任务，未触发下载 |
| 实机原导航报告 | FAIL；记录 6 项已完成检查 | 原生光标截图观测超时；原操作模式已恢复 |
| 实机光标独立 pointer-r2 | 8 项 PASS；原操作模式已恢复 | 实机截图观测预算为 5 秒，不代表应用输入耗时 5 秒 |
| 实机导航独立 navigation-r2 | 15 项 PASS；原操作模式已恢复；崩溃记录前后 0 / 0 | 只限本次导航专项；原报告无 `cleanup_errors` 字段，不补作空数组或通过结论 |
| 实机已安装产物 | 浏览器及管理器 APK 的 SHA-256 均与对应 `dist` 产物匹配 | 分别为浏览器 1.3.4 / 管理器 1.3.1；不代表所有功能均通过 |
| 实机完整四窗口 | FAIL（原报告 `passed=false`）；失败前 11 项检查通过 | 本地 320×180 静音合成 H.264；第四路媒体未推进，另一路转为暂停；归因未定 |
| 实机订阅删除及新增后复测 | 三条远程项来源精确，自动更新 360 分钟重开一致；管理器手动更新 3 成功 / 0 失败 | 远程历史标识 1、3、4，另有本地卡片；不等于全部节点与浏览器验收 |
| 实机逐路播放 sequential-r1 / sequential-cold-r2 | 两报告均 FAIL（`passed=false`）；各在前 5 项检查通过后失败 | 冷启动后仍首路媒体未推进；根因未定，不宣称逐路播放通过 |
| 公开 HTTPS 示例页 | 浏览器前台、两项页面文本及主 agent 图像审阅均确认；未见证书警告 | 仅限该页面，不代表账号、视频或所有目标站点 |
| 设备临时 QA 清理 | QA 卸载成功且包不存在、已知测试文件不存在、三项生产应用保留 | 限报告声明的已知测试文件，不代表设备所有文件扫描 |
| 本轮验收结论 | PARTIAL_WITH_KNOWN_FAILURE | 分项记录完成；源码包与发布/下载状态由外部交付收据确认 |

完整四窗口按 `/0`、`/1`、`/3`、`/2` 顺序装入。前三路各自在启动手势后的播放检查通过；第四路 `/2` 的末次记录为 `mediaTime=0`、`mediaAdvance=0`、`readyState=1`、`paused=false`，未观察到媒体推进；此前播放的 `/3` 末次 `paused=true`。原报告为失败，不将前三路的先后播放检查当作四路同时播放通过。现有证据不足以确定根因或硬件解码能力上限，本轮不作归因；独立逐路模式也不能覆盖或改写本次完整套件 FAIL。

后续独立逐路模式 `sequential-r1` 原报告也为 `passed=false`，前 5 项检查通过后，第一路 `/0` 的末次媒体记录为 `mediaTime=0`、`mediaAdvance=0`、`readyState=1`、`paused=false`。清理浏览器进程后的独立 `sequential-cold-r2` 同样为 FAIL，前 5 项通过后首路呈相同零进度状态；冷启动仍复现，根因未定。两份逐路失败及完整四路失败分别保留，停止继续重复视频测试，不宣称逐路专项通过。

最终公开 HTTPS 示例页的原报告确认浏览器前台、两项页面文本存在，主 agent 图像审阅确认正文真实渲染，`visible_certificate_warning=false`。设备清理报告确认临时 QA 卸载成功且包不存在、已知自有测试文件不存在，生产应用均保留。上述只支持本轮分项结论，不将其扩展为所有网站或设备全盘清理。

### 删除及新增后的订阅复验

已精确核对来源并分别在 FlClash 和管理器删除“我的订阅”（历史标识 2）；新增来源也已在管理器保存并精确读回。当前三条远程项使用报告中的历史标识 1、3、4，FlClash 共 4 张卡片（含本地项），原目标项已不存在。标识用于关联本轮报告，不代表删除后列表位置。

三条 FlClash 远程项均来源精确匹配，自动更新开启、360 分钟，保存后重开一致；更新后各自唯一卡片均显示“刚刚”。报告还记录指定配置按精确卡片选中。管理器本轮手动更新尝试 3 条、成功 3、失败 0。设备网络探测三源均为 `http_response` / HTTP 200，公共端点为 204；这些状态不单独证明 Clash 配置内容、所有节点、浏览器渲染或视频成功。

随后独立强制管理器任务被接受，由 active/ready 返回 waiting；前后快照均确认持久化、周期 6 小时、网络类型 1，最新成功时间前进、最新错误时间未变。历史成功计数 3→3、错误计数 1→1，YAML 数量 4→4、集合哈希未变。历史错误未清零，快照只能支持本轮无新增错误时间及集合保留，不能把聚合变化逐条归因。

没有完整等待 6 小时验证自然定时触发；FlClash 进程被终止或强停后的定时刷新也未由本轮验证，后台限制可能妨碍执行，应恢复客户端运行并复核更新时间。管理器 JobScheduler 与 FlClash 自身更新分别验证。相关报告 SHA-256 见 [测试证据](TESTS.md#physical-retest-20261201)。

### 订阅删除前的历史观测

以下均发生于用户要求删除“我的订阅”之前，只描述当时的历史索引，不作为当前有效配置清单。该项来源与历史索引 2 精确匹配；后续删除、新增与保留项复验已另列于上节，不改写本节历史失败。

| 删除前范围 | 已读回事实 | 不能推出的结论 |
| --- | --- | --- |
| FlClash 自动更新设置 | 历史索引 1、2、3 均开启，360 分钟，保存后重开确认；名称、来源、密码保持 | 设置保存不等于后台实际按时下载 |
| FlClash 同步 | 索引 1、3 从“1 小时前”变“刚刚”；索引 2 仍“3 天前”；未出现记录中的 UI 错误标记 | 不将无错误标记或发送同步当作三条都成功 |
| 设备网络探测 | 公共诊断端点 HTTP 204；索引 1、3 返回 HTTP 200；索引 2 经 VPN 为 TLS 握手连接关闭，底层 Wi-Fi 为 DNS 解析异常 | HTTP 200 不等于订阅内容校验、节点、浏览器或视频均成功；索引 2 的根因未定 |
| 管理器首次强制任务 | 命令被接受，任务由 active/ready 变 waiting；持久化周期 6 小时、网络类型 1；成功历史计数 1→2，错误计数仍 1，但最新错误时间前进；YAML 数量 4、聚合哈希不变 | 不把命令接受或任务结束等同全部订阅更新成功；历史计数及集合哈希不能按当前订阅归因 |

上述四份原报告与 SHA-256 见 [测试证据](TESTS.md#physical-retest-20261201)。当前保留项以上节删除及新增后的报告为准，不能把删除前索引 1、2、3 套用为当前清单。

### 测试工具边界

原导航失败后，只将物理设备的截图观测预算由 0.85 秒改为 5 秒，模拟器仍为 0.85 秒；输入动作、光标及滚动断言未改动。该修复针对测试工具的无线 ADB 截图传输等待，不能据此声称修复了应用输入问题，也不能把原 FAIL 改写为 PASS。

临时 QA 工具要求 API 26 及以上，仅测试时安装，使用后卸载。调度快照还要求与管理器同签名；Android 9 启动 instrumentation 会重启目标管理器，须等活跃任务结束再采样，以免中断待观测任务。快照只含历史成功/错误计数、最大时间及 YAML 集合聚合哈希；历史条目可能已不对应现有订阅，聚合哈希不能归因到单条订阅。工具说明见 [QA README](../tests/android-proxy-input/README.md)，实机订阅步骤见 [验证方案](PROXY-DEVICE-VALIDATION.md)。

上述合成和专项结果不覆盖真实 OAuth/Drive、DRM、真实手机 Wi-Fi、全部代理节点或长期连续稳定性；尚未确认的网络、导入、选用及定时下载结果仍分别保留。

<a id="popupfocus19cf-20261130"></a>
## 2026-11-30 · 1.3.4 候选19cf7db9：独立证据与收尾记录

<!-- 19CF-QA-STATUS -->最终文档证据冻结UTC 2026-12-01T00:55:36Z：实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。r90原STOP/RUNNING与今早r91当前新boot限定PASS分别保留；本轮仅逐份记录实机原始终态，不汇总为实机整体PASS，不外推四窗口、真实账号、DRM、真实手机Wi-Fi或持续稳定。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。<!-- /19CF-QA-STATUS -->

本候选在弹窗工具翻页的120ms延迟回调中校验当前页面、代数、附着、可见与窗口焦点，再请求页面焦点，仅实际聚焦后翻页。完整APK、构建收据、源码清单及每份原报告SHA-256集中列在[TESTS证据表](TESTS.md#popupfocus19cf-20261130)。

| 已读回范围 | API28 | API30 | 边界 |
| --- | --- | --- | --- |
| navigation / pointer / tabs | 15 / 8 / 8 PASS | 15 / 8 / 8 PASS | 独立新轮，保留原失败与设备传输问题记录 |
| certificate / scroll-state / widgets / certcontext | 6 / 5 / 24 / 6 PASS | 6 / 5 / 24 / 6 PASS | 前后19cf/Main、清理无错 |
| four-window | 28 PASS | 28 PASS | 320×180静音合成H.264，不代表四路高清或DRM |
| common | 8 PASS / 3 SKIP | 8 PASS / 3 SKIP | 原地址连续两次精确回读，原SKIP保留 |
| Google配置 | 7 PASS | NOT_RUN / 冻结套件不含此job | 配置/输入法范围，不代表真实OAuth或Drive |
| key-hold fresh r2 | PASS；独立复核通过 | PASS；独立复核通过 | 实际时序有效、短按2px/长按加速与释放停止、确认两场景，原址恢复 |
| stock SAF下载 | 本专项未运行 | 4 PASS | 实际完成/取消、文件字节及原生清理/主页核验 |
| stock SAF收藏独立r2 | 本专项未运行 | 5 PASS | 实际导入/导出/重导入、两个自有文件移除、原生集合为空与主页恢复；本轮未触发null重观察 |
| Popup TV + mouse/native | 本补充未运行 | 6 + 5 PASS | 实际Page和菜单各1379→2036→1379，父页/Main恢复；非全矩阵验收 |
| Popup host | 67 assertions / 10 negatives | 两份报告不重复累加 | 实际Java方法加scheduler doubles，不能替代Android |
| controls旧chunk4 r1 | FAIL：2前置业务+1清理check / 1 SKIP | INTERRUPTED / 无child或final / 不计PASS | API28 URL回读不符原因未定；API30宿主消失、终止原因UNKNOWN，独立r2结果另列 |
| controls strictchar r2 | FAIL：4业务+1清理check / 1 SKIP；6字段179次回读均精确 | API30实际chunk4 r2另列 | API28快捷入口下移顺序检查失败；cleanup含原选中标签恢复错误，不作产品归因或总体PASS |
| controls chunk4 fresh r2 | API28 fullvisible r3/r4/r5/r6仍FAIL | 13 PASS / 1 SKIP；6输入exact | 独立API30新轮；layout/selected=true，cleanup_errors及initial_address_reopened无字段；不覆盖API28失败 |
| native mode独立后续 | 此API30专项未覆盖API28 | r1及r4原FAIL；独立r5 PASS | 1次选择后重开原生框checked TV，3 tabs/索引2与原home/address保持；不代替最终全面恢复 |
| controls fullvisible r3/r4/r5/r6 | r3/r4各0 checks FAIL；r5两业务+一清理，r6三业务checks仍FAIL / 各1 SKIP | 此专项为API28 | r5根因UNKNOWN；r6前五字段exact、第六URL 12条后fresh读取中止/四项cleanup错误；主页独立回读不证明完整恢复 |
| r6后独立限定清理 / r7 HOST | 两指定入口清理PASS，587命令/46输入；r7 HOST 134 PASS | 此专项为API28；HOST含双API AST | 只保持清理前其余入口/模式/layout/tabs；r6旧基线/URL仍UNKNOWN；r7设备独立结果另列 |
| controls fresh UI r7 | 独立13 PASS / 1 SKIP；6字段exact | API28 | cleanup/地址缺失字段不补写，原layout/选中恢复；历史FAIL保留 |
| 恢复r90与新boot r91 | 原r90前8段PASS，第9段STOP/RUNNING | 两OS前8段目标包独立核验；今早原API30 AVD另验 | 新r91仅当前原61be/Main/base/0映射；不补证昨夜九段PASS |
| 稳定性终检 | 本终检未覆盖API28 | COVERAGE_PARTIAL_OR_UNKNOWN / 5小时12分32秒 | crash缓冲三类matching各0；events部分覆盖、matching为null；点采样不证明无泄漏 |

API30 controls chunk4 fresh r2子报告PASS / 13 checks / 1 SKIP，外层为PRIVATE_CANDIDATE_PASS_WITH_SKIPS，六个输入字段exact_final均true。实际检查覆盖原生tabs/布局、入口增加/编辑/排序/打开实际目标，以及通过ADB forward的phone HTML加载、未鉴权拒绝、原生会话配对、地址/翻页、Menu/Back、聚焦编辑器文本与停止listener；不外推真实手机Wi-Fi。唯一SKIP仍是one/non-fixture既有tab切换，用户页保留。new_crash_records=0只限原脚本retained计数口径，不建立持续稳定或ANR结论。cleanup_errors字段不存在，不能伪造[]；外层summary cleanup_error_count=0且cleanup_in_progress=false，布局及原选中标签恢复true。initial_address_reopened字段不存在，本次原生home基线不证明原地址恢复；事后只读19cf/Main/forward0/reverse0另列。此独立PASS不覆盖原r1中断、API28 r2 FAIL或common三项SKIP。API30 mode原r1及r4 FAIL保留，独立r5实际TV恢复通过；稳定性终检真实partial；恢复中断/新boot及推广/实机边界另列。

独立离线审校已对双OS key-hold r2及API30 navigation/four/common的原schema、原报告/compat/binding哈希链逐项核验，结论为限定范围通过并保留common原3项SKIP；41项输入哈希前后不变、未执行新设备或网络命令。长按实测API28为616ms、API30为609ms；两种确认长按分别1500/1500ms与1501/1501ms，按原Java float32规则复算时序通过。其范围不自动扩展到其它项目或实机。

common三项跳过原样保留：没有隔离SAF目的地的下载保存/完成、没有隔离目的地/来源的收藏导出导入，以及真实网站/Google登录与进程重启后持久性。独立stock下载与收藏通过只补充各自专项，不抹掉原common的SKIP；真实账号和真实网站未验收。key-hold Instrumentation会重启目标进程/任务，报告验证前后精确包/Main和原地址恢复；早期该快照中QA包保留供虚拟测试，当前r91范围仅原AVD/包/Main，不声称从未重启或已全部清理。

API30 native mode原r1门禁FAIL / mode_select_attempts=0保留，随后仅限定关闭其自有root菜单；rowguard-r4/api30-r2又因EXACT_MAIN_BASE_OR_NATIVE_DIALOG_OWNER_REQUIRED为FAIL，选择次数仍0。Root独立诊断仅确认cursor模式对话框并关闭1次，既不是模式切换也不升级该FAIL。独立rowguard-r5/api30-r3实际结果PASS_NATIVE_CHECKED_TV_SURFACE_AND_TABS_PRESERVED / COMPLETE：原checked cursor，经1次TV选择后重新打开原生模式框核验checked tv，3个tab、原选中索引2、标签/顺序/选择及home/address均保持；cleanup_errors=[]、自有dump已移除，前后19cf/Main/映射0。本项已实际恢复该轮原TV模式，不据此宣称所有最终设备/临时资源恢复完成。

API30稳定性终检实际为COVERAGE_PARTIAL_OR_UNKNOWN，冻结baseline与终检设备秒区间1796027957—1796046709，共18752秒（5小时12分32秒），同boot、前后19cf绑定及终检后绑定核验通过。crash缓冲原解析coverage=BOUNDED_SNAPSHOT_COVERS_REQUESTED_START，am_crash/am_anr/AndroidRuntime_Process三个matching计数各0；events仅2000行，earliest=1796040102.356晚于起点，coverage=PARTIAL_EARLIEST_RECORD_AFTER_START，matching_record_counts和observed_matching_records均为null，不得当0或整段无ANR/崩溃。终检capture_start/end各为单进程Main/base点采样，PSS 99476→98433KB；只限主包进程，不包括隔离renderer/GPU，不能证明5小时无泄漏、进程从未重启或全部历史状态恢复。33条读取、0设备输入/写入、未清日志；保持真实partial，不以重跑凑PASS。

API28 fullvisible fresh UI r7独立13 checks PASS / 1 SKIP，外层PRIVATE_CANDIDATE_PASS_WITH_SKIPS；六输入字段exact_final均true，原layout及选中tab恢复true。cleanup_errors和initial_address_reopened两字段原schema缺失，不补成[]或原URL已重开。fresh UI为917次读取、928次独立观察、11次DUMP_EMPTY_STATUS暂态、0耗尽，928个自有dump均清理核验。每次最多4个fresh只读观察，无缓存/合并XML、无重发输入或业务动作。phone仅ADB forward；new_crash_records=0仅原脚本retained计数范围，不外推真实Wi-Fi、ANR或持续稳定。

Root r90原报告仍STOP_RESTORATION_NOT_COMPLETE / LEG_9 / TimeoutExpired；前八段各独立PASS / COMPLETE，分别核验1 install / 1 Main、冻结目标包及forward/reverse映射0。旧第九段子报告仍RUNNING / LAUNCH_EXISTING_ORIGINAL，不补成昨夜成功。2026-12-01重新启动后的r91独立PASS_CURRENT_ORIGINAL_AVD61BE_MAIN_VERIFIED_AFTER_R90_STOP / COMPLETE：仅核验当前原AVD z7x-qa-api30-20261129、boot完成、Main前后原61be完整包哈希、Main/base及0映射；本次AVD launch=1、Main launch=1。期间Root另显式执行一次自有5038 daemon stop/start用于服务注册恢复；该独立收据不含重启AVD、安装或设备输入，不能称零daemon恢复。continuous_nine_leg_pass=false；不能补证昨夜Main、全部历史数据/临时资源或旧r6丢失基线恢复。

### 实机原始终态与最终文档证据冻结

最终文档证据冻结UTC 2026-12-01T00:55:36Z：实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。r90原STOP/RUNNING与今早r91当前新boot限定PASS分别保留；本轮仅逐份记录实机原始终态，不汇总为实机整体PASS，不外推四窗口、真实账号、DRM、真实手机Wi-Fi或持续稳定。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。

| 实际报告 | 原文终态（不汇总为整体PASS） | 原始路径 / 完整SHA-256 |
| --- | --- | --- |
| 实机报告1 | result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE" | <code>Q/projector-popupfocus19cf-connect-terminal-r2.json</code><br><code>d7a932bb1cf29739b41933bc3c9e59ff88c46d7cd18a476b6eeb813c8f8cfbf4</code> |

身份、原生保护、最终状态与cleanup只按原报告实际字段解释；缺失保持缺失，不补写[]、完整userdata备份、未选中tab完整URL相等或媒体推进结论。

交付须另核：APK与已测候选19cf完整SHA-256相同；产品源码逐路径原始字节对应app25/shared1清单；源码ZIP精确115项、CRC无错且解包字节与交付源码一致；SHA256SUMS保留原403字节前缀后仅追加APK/源码两项；两份artifact sidecar单独核验。源码推广、正式HOST及打包的实际结论以Root各自独立原始收据为准；本次文档证据冻结不代替这些校验，不预写其PASS或ZIP自身哈希。

### 证据快照与交付核对边界

| 证据范围 | 实际状态与交付核对边界 |
| --- | --- |
| controls | <!-- PENDING19CF:controls -->API28 fullvisible fresh UI r7独立13 checks PASS / 1 SKIP，外层PRIVATE_CANDIDATE_PASS_WITH_SKIPS；六输入字段exact_final均true，原layout及选中tab恢复true。cleanup_errors和initial_address_reopened两字段原schema缺失，不补成[]或原URL已重开。fresh UI为917次读取、928次独立观察、11次DUMP_EMPTY_STATUS暂态、0耗尽，928个自有dump均清理核验。每次最多4个fresh只读观察，无缓存/合并XML、无重发输入或业务动作。phone仅ADB forward；new_crash_records=0仅原脚本retained计数范围，不外推真实Wi-Fi、ANR或持续稳定。API30 fresh r2独立13 PASS / 1 SKIP另列。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。<!-- /PENDING19CF:controls --> |
| stability | <!-- PENDING19CF:stability -->API30实际终检COVERAGE_PARTIAL_OR_UNKNOWN，冻结区间5小时12分32秒；crash缓冲原解析matching三类各0，events仅部分覆盖、matching两字段均null而非0。完整期间ANR/崩溃、持续无泄漏与since-install稳定性未建立；保留真实partial，不以重跑改成PASS。<!-- /PENDING19CF:stability --> |
| final-restore-promotion-package | <!-- PENDING19CF:final-restore-promotion-package -->原r90 STOP/旧第九段RUNNING与今早r91当前新boot/原61be/Main独立结果已分列；不补证昨夜九段连续PASS。交付须另核：APK与已测候选19cf完整SHA-256相同；产品源码逐路径原始字节对应app25/shared1清单；源码ZIP精确115项、CRC无错且解包字节与交付源码一致；SHA256SUMS保留原403字节前缀后仅追加APK/源码两项；两份artifact sidecar单独核验。源码推广、正式HOST及打包的实际结论以Root各自独立原始收据为准；本次文档证据冻结不代替这些校验，不预写其PASS或ZIP自身哈希。<!-- /PENDING19CF:final-restore-promotion-package --> |
| physical | <!-- PENDING19CF:physical -->实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。仅按各报告原文记录，不汇总实机整体PASS。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。<!-- /PENDING19CF:physical --> |

### 历史失败与归因边界

API28旧navigation读取器证据缺失、旧pointer传输失败，以及两系统key-hold r1的alias/canonical路径失败，均保留原报告，独立新轮另记。API30旧navigation业务15项通过后清理FAIL；失败同秒观察到5038服务新进程，重建来源未知，未确证因果。stock收藏r1为UNKNOWN_FOREGROUND_DURING_TRANSITION，不能由后续null专用观测反推原现场已被证明为显式null。独立收藏r2已实际通过5项且没有触发null重观察，不证明复现原r1的null。原r1输入的单独精确清理为PASS：只删除一个canonical自有输入，1次删除/0 UI输入，输入及未生成导出文件均缺席、前后19cf/Main核验，原FAIL未改。历史报告与完整哈希见[TESTS](TESTS.md#popupfocus19cf-20261130)。未将投影仪旧61be四窗口FAIL改成通过；物理恢复、实机后续验证分别记录。

controls旧轮分别记录：API28 chunk4 r1的原3条checks为2个前置业务检查（原生tab manager可读、主页列数更改及恢复）加finally的生成入口清理/原标签顺序检查，另有1条existing-tab switching SKIP；在URL精确回读不符时FAIL，原因未定。原cleanup_errors字段不存在，不能改写为[]；cleanup_in_progress=false，布局、标签选择及原地址恢复均为true。API30旧chunk4 r1宿主消失、host log为0字节、无child及final，compat保留RUNNING，不应据其初始零计数推断实际覆盖，终止原因UNKNOWN。退出现场有原生root浏览工具及两个自有入口、精确reverse端口52555，未建立完整controls通过。

API28独立strictchar r2原结果为FAIL，失败阶段reorder QA shortcuts、错误Shortcut move-down order differs。5条checks包括4个业务检查（原生tabs可读、layout更改并恢复、增加两个自有入口、编辑入口名称/URL）及finally的生成入口删除/原标签顺序一致检查，另1条existing-tab switching SKIP。私有driver仅替换main.edit_field、逐ASCII字符输入，公开源码未改但public_main_run_unmodified=false；6个字段的179次exact_form_reads全部fields_exact=true。cleanup_errors=["restore original tab selection"]，布局和原地址恢复字段为true，原选中标签恢复未证实；后续只读身份为19cf/Main、forward/reverse均0，不等于基线完整恢复。本次未到phone且无crash-after结果，不据此归因产品或宣称总体PASS。API30独立chunk4 r2结果另列；原chunk4失败和中断记录均保留。

API28 fullvisible独立r3、r4均在read original tabs阶段FAIL / 0 checks / 0 SKIP：r3为FULLVISIBLE_EXACT_CURRENT_MAIN_WINDOW_REQUIRED，私有CRLF读取修正后的r4为FULLVISIBLE_UNIQUE_TITLE_LIST_AND_PANEL_REQUIRED。独立原生结构观察区分了未压缩parentPanel与压缩树parentPanel_count=0，不把观察通过改成controls通过。r3/r4仅initial_address_reopened=true，cleanup_errors及布局/选中恢复字段缺失，不能补成[]或全面恢复。r5采用压缩结构兼容读回后仍FAIL于add QA shortcuts / shortcut form: type and read back URL：前32条URL命令整表单精确，第33条expected_lengths=[15,33]、actual_lengths=[15,32]，actual_is_expected_prefix仍均true；无重试、无保存。原3 checks为tabs/列数两项业务加finally删除入口及标签顺序检查，另1 existing-tab SKIP；布局/原选中标签/原地址恢复字段均true，cleanup_errors字段不存在。六字段未全部完成，forward create/remove均0，未到phone、无crash-after结果，根因未知，不归为产品bug或测试false fail。独立r6实际结果另列，公开源码未改，历史FAIL各自保留。

API28 fullvisible fresh UI r6独立FAIL于edit QA shortcut / shortcut form: type and read back URL，error=FRESH_UI_BOUNDED_DUMP_STATUS_REQUIRED。原3条checks均为业务检查：tabs可读、layout更改/恢复、两个QA入口增加并回读，另1 existing-tab SKIP；不是r5的两业务加一清理。前五字段exact_final=true，第六URL仅发送12条命令，第11条后整表单仍精确，第12条后的第430次fresh UI dump状态stdout为空而停止，未保存该编辑、未重发输入。429份fresh snapshots已返回，430个本轮自有dump均已精确清理；但读取器进入永久failed锁，原finally四项清理均报错（入口/原顺序、layout、原选中tab、原地址），不能称完整恢复。外层仅before绑定19cf，最终绑定Refusal、无after字段，独立事后身份另列。未到phone、forward create/remove均0、无crash-after结果；r6不改写r5根因UNKNOWN，也不据此归因产品bug或测试false fail。

Root已对r6精确自有未保存编辑框执行一次Cancel；原cancel-r1报告仍STOP_RECOVERY_NOT_COMPLETE，停止点为额外要求base无EditText的过严后置检查，不覆盖该报告。独立fresh readback-r2为PASS_FRESH_FORMAT_AND_OWNED_FIXTURE_BASELINE：19cf/Main/base、NATIVE_HOME、3 tabs，0输入且自有dump清理核验true。随后独立scoped清理已PASS_EXACT_TWO_ROOT_SCOPED_SHORTCUTS_REMOVED：Root显式固定nonce/port，再次以原生edit核验两个完整URL并Cancel后，仅确认删除这两个入口。与该清理前的其余四入口标签/顺序、cursor模式（索引1）、layout4及3 tabs/selected2原文内存比对保持；Main/19cf/原生主页/0映射核验通过。原r6四入口原文基线及旧URL未留存，仍为UNKNOWN，不能声称已重开原地址或完整恢复原样。r7实际独立结果及r90中断/新r91限定结果另列；实机由后续独立原始报告判定，不重放输入或重跑凑PASS。

中断后的限定恢复以closure-r2为准：两个qa-eeee019469自有入口均在删除前通过编辑表单核验完整URL后取消，随后删除；其他入口标签/顺序不变，当前主页及tab count不变。原recovery-r3本身仍为FAIL_STOP_NO_RETRY，后续精确reverse移除、固定dump清理及独立19cf/Main/映射0核验另列，不能把原r3写为PASS。固定dump时间10:45:39 UTC处于中断测试10:27:50—10:57:20 UTC区间，旧closure-r1的preexisting/predates归因错误，新cleanup与closure-r2已明确纠正；该dump确认普通非symlink、字节和mtime稳定后仅精确删除1次并核验缺席。原中断前地址/选中标签恢复为UNKNOWN，手机会话未改，全部可能临时资源清理为NOT_ESTABLISHED；限定清理通过不等于controls测试通过。完整原报告与恢复证据见[TESTS](TESTS.md#popupfocus19cf-20261130)。

## 2026-11-29 · 1.3.4 历史候选 61befb5d：限定复测通过，完整验收待定

当时 dist/Z7X-Browser-v1.3.4.apk 的 SHA-256 为 61befb5d6ca40513c2b32ca19bb675ac9b3e96a1f35be49045dbf7c2bb8a0601，仍为 1.3.4 / code 15、原签名。build/device-checks/combined61be-local-promotion.json 为 PASS，已晋升 GoogleSyncActivity / RemoteWebView 两份源码及本地 dist；accepted61be-api28-install-r1-accepted61be-install-result.json、accepted61be-api30-install-r1-accepted61be-install-result.json、accepted61be-physical-install-r1-accepted61be-install-result.json 均为 PASS。API 28、API 30 模拟器及投影仪各一次 install -r 后读回 61be，app_data_cleared=false；旧 APK 备份不等于浏览器数据备份。

61be 保留 111b 的配置输入框 onKeyPreIme 纵向路由和水平焦点约束；滚动路径在 pageDown / pageUp 返回 nativeAccepted=true 后立即返回，不再与后续 DOM 目标补差同时执行，false 分支仍保留原坐标、导航及请求检查。私有 f22c trace 的 api28-native-scroll-trace-diagnostic-r1-native-trace-tag.log 记录原生接受后仍在动画期间执行 DOM correction：nativeY=29 时 DOM 回报 y=447，随后原生继续至 597，支持原生动画与 DOM 补差竞争的归因。该带日志诊断本次单页却为 PASS、y 0→597，日志可能改变时序，不能单凭此证明历史每次超调的唯一根因，也不是正式修复验收。

| 当前 61be 已确认项目 | 结果与覆盖边界 |
| --- | --- |
| API 28 quick 新序列 | emulator-final-61befb5d-quick-r1-sequence.json 为 PASS：原 scroll-state 5、quiet 1000ms 强诊断 5、Google 配置 7 checks，各阶段前后均绑定 61be、清理错误为 0，无恢复或复用旧 PASS。强诊断三次一页操作最大及稳定位移均为 597 / 621≈0.961 viewport，overshoot_failure=false；只覆盖该受控 fixture |
| API 30 / 投影仪 Google 配置 | final61be-api30-config-r1-binding.json 与 final61be-physical-config-r1-binding.json 各 PASS / 7 checks；ime_shown_before_input_checks=true、cleanup_errors=[]、original_main_activity_restored=true，前后安装均为 61be。验证可见输入法下遥控配置与取消，未保存凭据、未发起真实 OAuth / Drive |
| 宿主异步 native 分支 / 桌面 DOM | 滚动专项为原 179 加异步 native=true 30，共 209 assertions PASS，移除 native owner guard 的负对照 PASS、8 组导出兼容；native-owner-public-host-dom-offline-result.json 为桌面 Chromium DOM 31 checks PASS，public_result=NOT_RUN。默认 HTTP fixture 后续已本地 fulfill；初次运行旧 example iframe 可能触网，不宣称初次零网络。审计见 build/qa/native-owner-public-host-backup/verification.json；宿主及桌面通过不替代设备或公网验收 |
| API 30 stock SAF 收藏 | stock-api30-61be-bookmarks-r1-stock-bookmarks-result.json 为 PASS / 5 checks，前后 dist / 已装包均为 61be、cleanup_errors=[]；验证实际导入、导出 JSON、重导入及删除，两个未变更的自有文件已移除，native_collections_empty=true、home_verified=true。final61be-api30-readonly-r1-readonly-bindings.json 为只读 PASS：61be、MainActivity / focused base window、0 reverse mappings；只核对聚焦窗口，不证明其他不可聚焦窗口均不存在，未采集本轮崩溃 / ANR 计数。不外推物理 SAF |
| API 28 完整序列及独立 tail9 | emulator-final-61befb5d-all11-r1-sequence.json 为 FAIL：navigation 15 checks PASS，pointer 为 FAIL / 0 checks，Cannot locate actual WebView bounds，后 9 项未运行；原报告保留。独立脱敏现场观察能看到实际 WebView，尚不能将定位失败归为产品缺陷。另起 emulator-final-61befb5d-tail9-r1-sequence.json 独立为 FAIL：Google 配置 7、tabs 8、certificate 6、scroll-state 5、four-window 28、widgets 24 checks PASS；controls 在 add QA shortcuts / Shortcut manager did not open 为 FAIL / 2 checks / 1 skip，cleanup_errors 含 remove generated shortcuts and verify original order，不能视为完整恢复。其后 common / certificate-context 未运行，不复用旧 PASS，也不将分段合并为原 all11 通过 |
| 物理四窗口 r3 / r4 / r5 | r3 的 projector-accepted61be-fourwindow-r3-projector-fourwindow-result.json 为 FAIL / 1 check、INTERNAL_FOURWINDOW_ERROR，首地址仅发送并验证 23 / 24 字符、未提交；独立 r3-cleanup 为 CLEANUP_COMPLETE、Main 已恢复、无新增文本注入 / fixture URL 提交、前后 61be。r4-diagnostic1 为 FAIL / 3 checks：首窗精确 24 字符、本地页与播放通过，次窗 3 字符后 UI XML ParseError；不是产品丢字证据。独立 projector-accepted61be-fourwindow-r4-cleanup-exact1-projector-fourwindow-result.json 已 CLEANUP_COMPLETE、Main 恢复、cleanup_errors=[]。r5-parse1 仅在读取失败时重采只读 XML、不重发输入，四窗各 24 / 24 字符精确回读且各提交一次，前 9 checks PASS；随后 INDEPENDENT_PLAYBACK_AND_STATE / FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT 为 FAIL。前后 61be、cleanup_errors=[]，但 final_activity_kind=multi、owned_fourwindow_may_remain=true，不能以空清理错误推断已恢复，不记四路同时播放通过 |
| API 30 stock SAF 下载 | r1 与 owner-r2 原 FAIL 均保留：在 SAF_WAIT_PICKER / UNKNOWN_FOREGROUND_DURING_TRANSITION、SAVE 前停止；r1 唯一根因未知，r2 脱敏记录明确唯一 focus=null。独立 r1 / r2-presave-cleanup-1 均 CLEANUP_COMPLETE，取消拥有的 picker，save_actions=0、download_file_deletions=0、自有文件缺席、原生空集合及主页核验通过、前后 61be。后续 stock-api30-61be-download-null-r3-stock-download-result.json 已 PASS / 4 checks：完整 262144 bytes、取消部分 5210112 bytes 和精确 fixture 前缀核验，移除记录后文件保留，最后仅移除两个自有文件、原生集合为空、home_verified=true、cleanup_errors=[]、前后 61be；两次唯一 null 各只额外读一次、等 0.25s 后到 picker，不重发操作。只覆盖 stock SAF 合成下载，不代替物理或真实网站下载。final61be-api30-readonly-r2-readonly-bindings.json 为只读 PASS，61be / Main / 聚焦 base window / 0 reverse mappings，未采集本轮 crash / ANR 计数 |
| API 28 独立 last2 | emulator-final-61befb5d-last2-r1-sequence.json 为 PASS_WITH_SKIPS：common 8 checks / 3 skips、certificate-context 6 checks / 0 skips，两 job exit 0 / accepted=true、无 runner 清理或恢复错误，逐阶段前后均 61be、子报告哈希已记录。跳过项不计通过；这是独立序列，不改写原 all11 / tail9 FAIL |
| pointer 独立视口重测 | viewport-r1 原报告 FAIL / 0 checks，发现 2 个本应用 WebView、全部为同一有效矩形，无 foreign WebView / native alert；不是“两块不同页面”的证据。viewport-r2 仅将私有观测规则改为所有 owned bounds 有效且唯一矩形，异矩形 / 无效边界 / foreign WebView / alert 仍拒绝，其余输入、8 个 pointer 断言和恢复逻辑不变；124 项离线检查 PASS，公开视口观测规则此后已应用，宿主检查 PASS（final61be-public-pointer-r2-applied.json），仅 main.viewport_bounds 改动且其他 AST 不变。emulator-final61be-pointer-viewport-r2-pointer-wrapper-binding.json 已 PASS / 8 checks，前后 dist / 安装均 61be、Main 前台、cleanup_errors=[]、original_mode_restored=true；原 all11 / viewport-r1 FAIL 保留，不回写为整轮通过 |
| 物理恢复及 r6 诊断 | r5-cleanup-exact1 已 CLEANUP_COMPLETE、前后 61be、Main 恢复、cleanup_errors=[]；原 r5 播放推进 FAIL 保留。r6-metrics1 原报告仍为 FAIL / 9 checks、FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT，前后 61be、该报告最终 multi；只增加脱敏观测，未放宽断言。离线时间线 build/qa/fourwindow-r6-metrics-timeline.json：/3 在 PANE_3_PLAY 为 paused=false / time=0.344124，PANE_2_LOCAL 后停留 time=7.276704，到 PANE_2_PLAY 已 paused=true；后续 25s 等待中 ticks 794→919、指标年龄 46–110ms，而 time / mediaAdvance 不变；其余三窗 mediaAdvance 增加约 24.91–25.18s，全部同 instance、muted、readyState=4。持续新指标支持观察到真实暂停状态，不能认定暂停发起者或解码器根因；观测可能影响时序。后续旧现场诊断及 Main 恢复另行记录，不回写原 r6 FAIL |
| 2026-11-30 实机诊断及延期 | projector-r6-existing-diagnostic-20261130-r1.json 为 DIAGNOSTIC_COMPLETE、非发布验收：第四路原 paused=true，单次 Play 后约 10 秒 paused=false 但 advance=0，其余三路推进约 10 秒，未恢复四路共同推进；html_get=0，不证明跨 r6 实例连续性。已回 Main、cleanup_errors=[]、前后 61be。r7-20261130-media1 原报告为 FAIL / FILL_PANES_ONLY / WRONG_PANE_ADDRESS_DIALOG，仅 5 checks（进入四窗口、0/1 两窗 local/play），前后 61be、最终 Main、cleanup_errors=[]；进入标志不等于四窗完整通过，尚未进入媒体验收。native sidecar 仅覆盖 original catch 附近 515ms，不能说明四路状态。现依用户要求暂停实机，后续虚拟全矩阵测试进行中，完成后再集中实机 |
| controls 独立重测快照 | manager-r1 子报告 PASS / 13 checks / 1 skip，cleanup_in_progress=false、无 cleanup_errors 条目，原布局及标签选择恢复字段为 true；前后 61be / Main。外层 controls-wrapper-binding.json 因额外要求 initial_address_reopened=true 仍 FAIL，原报告保留。独立离线 final61be-controls-offline-supplement-r1.json 为 PASS / 13 checks / 1 skip，冻结控制流证明未捕获可恢复 URL，但初始 addresses_count 未采集，不能区分零个或多个地址。独立 finalhome-r1-result.json 已只读 PASS：0 key / 1 capture、4 个默认首页标签及顺序哈希与复测前一致、alert=0 / synthetic=0、前后 61be / Main；仅证明可见首页标签，不证明完整 URL 或历史 r1 基线相同，不覆盖 tail9 controls 原 FAIL |
| 2026-11-30 本地收尾 | 当前源码宿主汇总 build/qa/final61be-current-host-sweep-r1.json 为 PASS：JVM 619 项及独立 Protocol、scroll 209、find 79、Google 20 cases / 127 assertions、popup 20、pointer 9 checks，分别计数。fourwindow-paging-current61be-native-owner-20261129.json 为 PASS / 31 checks + 4 dispatch + 5 negative controls，仅更新过时源码断言，仍为模拟 DOM / native movement。公开 manager 只读采集补丁已应用为 ca60a5ef，无私有 hook，4 cases 宿主 PASS。API 28 readonly-r1 和既有 API 30 readonly-r2 均 PASS / reverse=0；本地收尾完成，APK 未重建，ZIP 未重新打包，旧报告文件日期保留 |
| 仍待完成 | 本轮尚未全通过；原 all11、tail9、物理四窗口及下载 r1 FAIL 保留，相应恢复 / 独立复测另行记录。旧现场诊断已回 Main 但未恢复四路推进，r7 填充阶段失败，均不记媒体验收通过。实机现依用户要求延期，待虚拟全矩阵完成后再集中测试；新矩阵仍在进行中，不继承历史本地通过。真实 OAuth / Drive、真实手机 Wi-Fi、四路高清 / DRM、用户网站 TLS 根因和真实 B 站 WebView 播放等仍无本轮全面通过结论，本地通过不代表通用稳定，候选未发布 |

补充历史候选：preime111b-physical-config-r2-binding.json 已为 PASS / 7 checks，visible IME=true、cleanup_errors=[]、原 MainActivity 恢复，前后 111b；修正读取器后的结果独立记录，原 r1 因正则退格字符导致的覆盖门禁 FAIL 保留。下方旧候选段落中的“当前”“待测”均按各自测试时点理解，后续结果以本节为准。

## 历史候选 115fb9：安装完成，同包回归停止于失败

该历史阶段 dist/Z7X-Browser-v1.3.4.apk 的 SHA-256 为 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463，版本仍为 1.3.4 / code 15。build/qa/local-fixes-promotion-install-20261129.json 为 PASS：已将该候选推广到 dist，并保留数据覆盖安装到 emulator-5584（API 28）和 emulator-5586（API 30），两台已装 APK 哈希均读回为 115f，app_data_cleared=false。此结果只证明推广、安装和哈希绑定，不代表功能回归通过。

115f 的 API 28 模拟器 11 任务同包回归已在第 6 项停止，build/device-checks/emulator-localfixes115f-1-3-4-sequence.json 为 FAIL：前 5 项 navigation 15、pointer 8、google-config 7、tabs 8、certificate 6 checks 各自 PASS；scroll-state 为 FAIL / 3 checks，慢资源完成后 y 从 476 移至 1044，原报告 emulator-localfixes115f-1-3-4-navigation-state-result.json 保留，后 5 项未运行。不记整轮 PASS，也不继承下方 3a 的设备通过。收藏 r5 的独立恢复已完成，原功能 FAIL 保留，详情见 3a 阶段记录。

独立 API 30 Google 配置检查 localfixes115f-api30-config-google-config-result.json 为 FAIL / 2 checks：ID right retains input focus 失败，向右键使焦点离开输入框到达底部按钮。localfixes115f-api30-config-binding.json 核验前后安装均为 115f，original_main_activity_restored=true、cleanup_errors=[]。该失败独立保留，不能以配置 UI 的历史通过或 Google 授权宿主测试覆盖；未做真实 OAuth / Drive。

投影仪此前重新连接，build/device-checks/projector-localfixes-preflight-r1-projector-preflight-result.json 为只读预检 PASS、SDK 28；当时安装为 1.3.4 / code 15，APK SHA-256 为 3c5d109e0402803975031de994e0ddcae1d28bd20b4d00b1d60c6917189c1c9f，前台为 local.z7x.adb.MainActivity 辅助界面，预检未写设备状态。后续 projector-localfixes115f-update-20261129-projector-update-result.json 在 DEVICE_STATE 因 ADB_COMMAND_FAILED 为 FAIL，install_attempts=0，该次未备份、未安装、未清数据。独立 r2 报告 projector-localfixes115f-update-20261129-r2-projector-update-result.json 为 PASS：先核验同签名旧 APK 备份，仅尝试一次 install -r，安装后哈希由上述 3c5d 读回为 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463，app_data_cleared=false。安装通过不代替浏览器实机功能验收；原 r1 FAIL 保留，当前候选未发布。

投影仪原生配置报告 projector-localfixes115f-config-r1-google-config-result.json 为 FAIL / 2 checks，binding 报告前后 APK 均为 115f、cleanup_errors=[]、MainActivity 已恢复。ID 左右键观察均留在 ID，但 ID down 后仍聚焦 ID、secret 未获焦点；首次 Back 只使对话框下移，第二次才取消，提示输入法参与按键或窗口处理，尚未证明根因。未填写或保存凭据、未做 OAuth / Drive；145f 的 7 行水平焦点候选尚不能据此视为解决实机纵向导航。

按用户要求，projector-idle-power-20261129-r1.json 记录 AC 供电下防休眠设置回读 PASS：仅将 global stay_on_while_plugged_in 从 0 改为 1、system screen_off_timeout 从 300000 改为 2147483647，电源服务 mStayOn=true；sleep_timeout=-1 未改。projector-idle-power-observation-20261129-r1.json 已实际观察 390.2 秒并为 PASS，no_input_events_sent=true，14 次只读采样均为 awake、stay_on、powered、same_boot=true；这只证明本次观察区间，厂商自动关机计划未验证，也不保证永久不会关机。

115f 独立 API 30 收藏往返报告 stock-api30-115f-bookmarks-r1-stock-bookmarks-result.json 为 PASS / 5 checks，测试前后已装 APK 均绑定 115f，cleanup_errors=[]：原生 SAF 导入精确测试收藏、实际导出 JSON 校验并重新导入后删除测试收藏；测试拥有的文件已删除，原生收藏集合为空、home_verified=true。此结果单列为 115f / API 30 的限定流程，不覆盖下方 3a 的历次 FAIL，也不代表投影仪 SAF 验收。

115f 的 API 28 独立尾部补测中，emulator-localfixes115f-tail-r1-four-window-result.json 为 PASS / 28 checks，widgets 为 PASS / 24 checks / 0 skips；browser-controls 在 add QA shortcuts 阶段因 Native text entry read-back differs 为 FAIL / 3 checks / 1 skip，tail-r1 序列仍 FAIL。另行 remaining-r1 的 common 为 PASS / 8 checks / 3 skips、certificate-context 为 PASS / 6 checks，remaining 序列为 PASS_WITH_SKIPS。以上分段结果不改写原 full11 FAIL，也不将跳过项算作通过。

投影仪 115f 四窗口 r1 / r2 均在 FILL_PANES_ONLY 的输入驱动阶段 FAIL / 1 check：projector-localfixes115f-fourwindow-20261129-projector-fourwindow-result.json 为 PANE_ADDRESS_EXACT_MATCH_FAILED，projector-localfixes115f-fourwindow-r2-20261129-projector-fourwindow-result.json 为 PACED_PANE_ADDRESS_PREFIX_MISMATCH。两份独立 cleanup 报告均为 CLEANUP_COMPLETE，已取消拥有的地址框并恢复原 Main，前后 APK 115f；r2 未提交 fixture URL。不能据此宣称实机四窗口功能通过，也不能将输入驱动失败直接归为四窗口产品缺陷。r2 cleanup 的 IME=false 仅是清理时观察，不代表输入期间状态。

投影仪独立 IME-hidden 诊断 projector-localfixes115f-imehidden-r1-google-config-result.json 为 PASS / 8 checks、cleanup_errors=[]、Main 已恢复；这是收起输入法后的限定诊断，不覆盖原 visible-IME 配置 FAIL，也不证明真实 OAuth / Drive。

私有水平焦点候选 145f65cd10706a1e7eff96f91e97d24b71c975fbe9bfbf1f5bc10d73c34ead2b 的独立 API 30 配置 emulator-horizontalfocus145f-api30-r1-google-config-result.json 为 PASS / 7 checks，binding 核验安装和测试后均为 145f，保留数据、未推广 dist、未改生产源码。后续私有 pre-IME 候选 111bea2c273b199788e8437e7133e7526460b696ef51a1974c09e3c12350c5f2 的 preime111b-api30-config-r1-google-config-result.json 为 PASS / 7 checks、cleanup_errors=[]、Main 已恢复；IME 可见字段为 null，不宣称 visible-IME 覆盖。物理 r1 在 2 checks 后因可见性覆盖门禁为 FAIL，原因为测试副本正则含退格控制字符，不能读取 IME bool，尚未执行后续导航断言；这不是输入法实际隐藏或产品导航失败的证据。物理与 API 30 当次安装后均核验 111b，dist 仍为 115f；r1 文件与失败保留，独立 r2 读取器修正后待实际报告，不提前记通过。

本轮宿主独立复测通过：test.ps1 -Offline 的 8 套、Google auth 20 cases / 127 assertions、four-window paging 31、popup 20、find 79、scroll 179，分开计数。同步宿主 mock 不能反证真实 WebView 超调。api28-115f-navigation-diagnostic-r1-navigation-state-result.json 已实际为 FAIL / SINGLE_PAGE_OVERSHOOT：一页操作从 y=0 到 1044、viewport=621，最大及稳定位移约 1.68 个 viewport，前后绑定 115f、cleanup_errors=[]。私有 f22c trace 候选待测，不能作为修复通过或推广依据。

## 上一候选 3a3167：滚动补差修复及后续恢复记录

本节“当前”按 3a 测试时点理解；历史失败及补充结果分别保留，不代表 115f 同包回归。

当前 APK dist/Z7X-Browser-v1.3.4.apk 的 SHA-256 为 3a31671ceb7377991280720d86633d7ec8818a3a117029d71a525f1b5b692885，版本仍为 1.3.4 / code 15。相对 c91，仅修改 RemoteWebView.scrollPage 并增加 1 个请求状态字段：以 DOM CSS 位置为基线，对带方向的固定目标补差，协调 native fallback，并用旧导航 / 请求标识检查拒绝过期回调；scrollDocumentPage 未改。候选保留数据覆盖安装到 emulator-5584 与 emulator-5586，并逐一读回已装 APK 哈希，报告 build/device-checks/scrollfix-candidate-install-20261129.json 为 PASS；这只证明安装与哈希，不等于功能或 API 30 兼容性通过。未安装本轮投影仪、未发布。

| 当前候选已确认项目 | 结果与边界 |
| --- | --- |
| 离线宿主 | 3a 滚动修复对应源码的宿主 619 项及独立 PhoneRemoteServer 协议 PASS，日志 build/qa/host-scrollfix-20261129.log；滚动专项宿主 179 项、查找焦点专项宿主 79 项 PASS。不能代替 WebView 设备回归 |
| 桌面 DOM / 桥接 | build/device-checks/scroll-page-signed-dom-20261129-qa2.json 为 31 项 PASS；报告明确 public_result=NOT_RUN，属于桌面 Chromium 受控 DOM 集成，不是公开网页、模拟器或投影仪验收 |
| 新包设备序列 | build/device-checks/emulator-scrollfix-1.3.4-sequence.json 最终 FAIL。前 9 个任务均 exit 0 / accepted=true；第 10 项 common 因 runner 漏传 --disposable-fixture-history 而参数退出 2，未运行检查、没有结果报告；第 11 项 TLS context 未启动。原序列不改写为 PASS |
| 滚动边界补充 | build/device-checks/emulator-scrollfix-boundaries-1-3-4-r2-page-scroll-boundary-result.json 为 26 项 PASS、cleanup_errors=[]；覆盖非零起点、长短页上下边界、整屏以内页面、快速反向后稳定及立即导航后拒绝旧回调。快速按键批次的最后方向标为 NOT_ASSERTED，不宣称逐事件方向均被确认 |
| common 独立尾部失败 | build/device-checks/emulator-scrollfix-tail2-1.3.4-common-features-result.json 仅完成受控会话初始未登录 1 项后 FAIL：Owned dialog changed during D-pad navigation，1 次 DOWN；cleanup_errors=[]。tail2 序列 FAIL，TLS context 仍未启动。两份失败序列及原始报告保留 |
| 菜单转换驱动修订 | 已补充根菜单 → 全部工具 → 查找框的已知标题等待；15 项离线 mock PASS，未知 / 重复 / 混合标题及超时仍拒绝操作。后续同包 tail3 结果另列，不据补测成功认定历史失败的唯一根因 |
| 同包 tail3 补测 | build/device-checks/emulator-scrollfix-tail3-1.3.4-sequence.json 为 PASS_WITH_SKIPS，前后核对 3a 哈希。common 8 项 PASS / 3 项 skip，TLS context 6 项 PASS / 0 skip；两 job 均 exit 0 / accepted=true，runner 摘要 cleanup_error_count=0、error_present=false。common 原报告 cleanup_errors=[]；context 原报告无此字段，退出与恢复以其第 6 项检查为准，不补造字段 |
| SAF 隔离 provider 失败与清理 | ICON 修复的私有 f8a19 provider 已安装，浏览器前后均核对为 3a。emulator API 30 的前台观察 helper 已改读全量 window dump；原准备失败保留，不归为生产浏览器故障。实际 isolated-api30-iconfix-3a31671-isolated-download-result.json 仅空收藏 / 下载基线 1 项后 FAIL，stock picker 未显示自定义 QA root，下载 / 取消 / 书签均未通过；取消选择器后，isolated-api30-iconfix-3a-5a1d-cleanup-saf-maintenance-cleanup-result.json 为 CLEANUP_COMPLETE、cleanup_verified=true、saf_workflow_verified=false。清理不是功能通过 |
| stock SAF 下载 r1 / r2 失败与清理 | r1 因 CLICK_NOT_AVAILABLE 失败；r2 在 SAF_WAIT_DOWNLOADS_TOOLBAR 因 STOCK_DOWNLOADS_TOOLBAR_NOT_STABLE 失败，均发生在 SAVE 前。对应 stock-api30-3a-download-r1-cleanup.json 与 stock-api30-3a-download-r2-cleanup.json 均为 CLEANUP_COMPLETE，精确文件缺席、原生收藏 / 下载为空、主页已核验。两份原始 FAIL 与清理报告保留，不能将清理写为功能通过 |
| stock SAF 下载 r3 | stock-api30-3a-download-r3-stock-download-result.json 为 PASS，4 项检查：实际完整文件 262144 bytes、原生取消后的部分文件 5308416 bytes，逐字节核对完整 fixture 与精确前缀，移除下载记录后文件保持不变；最终仅删除两个精确自有文件，原生收藏 / 下载为空、主页已核验，cleanup_errors=[]，3a 安装哈希前后绑定通过。仅覆盖该 API 30 stock Downloads 受控流程，不覆盖原 provider FAIL 或真实网站下载 |
| stock SAF 收藏阶段 | r1 在 CREATE_EXCLUSIVE_OWNED_INPUT 因 SHELL_NOCLOBBER_NOT_PROVEN 拒绝，零文件创建、零收藏写入；r2 已完成自有输入 JSON 的独占创建与字节读回，随后在 BROWSER_TOOLS_SELECT_KNOWN_ACTION 因 EXPECTED_OWNED_UI_TIMEOUT 失败，尚未导入或写入收藏；独立 stock-api30-3a-bookmarks-r2-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页均已核验，原 FAIL 保留。驱动已补多列 shell 选项解析及上下边缘 2px 菜单行的充分可见检查，当前 16 组离线 host-only mock PASS、0 设备命令 / 0 网络请求；stock-api30-3a-bookmarks-r3-stock-bookmarks-result.json 已确认为 FAIL，仅完成输入独占创建与字节读回 1 项，随后在 BROWSER_TOOLS_SELECT_KNOWN_ACTION 因 BOOKMARK_KNOWN_ITEM_NOT_FULLY_VISIBLE 停止，原报告保留 failure_state_not_automatically_repaired=true。后续独立 stock-api30-3a-bookmarks-r3-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合和主页四项均核验，dist / 安装哈希前后均绑定 3a；原 r3 FAIL 保留，收藏往返仍未完成，不把清理或脚本检查记为功能通过 |
| stock SAF 收藏 r4 失败与恢复 | stock-api30-3a-bookmarks-r4-stock-bookmarks-result.json 为 FAIL，仅完成输入独占创建与字节读回 1 项，已到达 SAF_SELECT_EXACT_OWNED_JSON，随后因 CLICK_NOT_AVAILABLE 停止。独立 stock-api30-3a-bookmarks-r4-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页四项均核验，dist / 安装哈希前后均绑定 3a；r4 原 FAIL 保留，清理不代表收藏往返通过 |
| stock SAF 收藏 r5 失败与恢复 | stock-api30-3a-bookmarks-r5-stock-bookmarks-result.json 为 FAIL / 1 check，阶段 SAF_SELECT_EXACT_OWNED_JSON，错误 IMPORT_BROWSER_RETURN_TIMEOUT；不能仅据返回超时认定未导入或未写入收藏。后续独立 stock-api30-3a-bookmarks-r5-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页四项均核验，dist / 安装哈希前后均绑定 3a；原 r5 FAIL 保留，收藏往返未完成，恢复不作功能通过 |
| API 30 B 站普通启动观察 | emulator-3a-api30-bili-mobile-r2-api30-bilibili.json 为 OBSERVED_STABLE_NOT_PLAYBACK_PASS：手机版普通启动观察 15.08 秒，浏览器保持前台、原生地址匹配、无新增 native / Java 崩溃，原移动模式与主页恢复。media_playback=NOT_PROVEN，报告仍标目视渲染复核待登记；不记真实播放、账号或 DRM 通过 |
| API 30 B 站桌面版失败与恢复 | emulator-3a-api30-bili-desktop-r2-api30-bilibili.json 为 FAIL：15.12 秒观察时仍前台且新增崩溃为 0，随后 UI_UNAVAILABLE_NO_RAW_OUTPUT，原轮恢复也失败。独立 emulator-3a-api30-bili-desktop-r2-api30-bilibili-restore-cf3d1c29.json 为 RESTORE_ONLY、cleanup_success=true、pending=[]，已验证恢复原移动模式 / 主页；不追改桌面 FAIL 或 observations-r2 序列 FAIL，不把 UI 读取失败写成新包原生崩溃 |
| 本轮 FlClash | 仅准备 / 只读门禁诊断，三份 prepare-flclash-profiles-3a 报告均 REFUSED，profile_actions_activated=0；部分准备发过 MENU，但未执行 profile 导入、更新、改名、删除或 VPN / 节点功能复测。完整原卡集合 / 选中项 / VPN 结束状态未完成本轮验证，不把未完成的回读写成恢复通过；57b5 历史结果保留在下方 |

同包 emulator-5584 前 9 个任务的检查数量分别如下，互不合并为另一测试总数；具体范围仍受各自 fixture 限制。

| 任务 | 检查结果 | 报告（build/device-checks/ 下） |
| --- | --- | --- |
| 导航 | 15 项 PASS | emulator-scrollfix-nav-1.3.4-remote-navigation-result.json |
| 光标 / 播放中菜单翻页 | 8 项 PASS | emulator-scrollfix-pointer-1.3.4-remote-navigation-result.json |
| Google 配置 UI / 取消 | 7 项 PASS，未授权或请求 Drive | emulator-scrollfix-1.3.4-google-config-result.json |
| 标签恢复 | 8 项 PASS | emulator-scrollfix-1.3.4-tabs-result.json |
| 主 WebView 顶层证书拒绝 / 恢复 | 6 项 PASS，不定位原网站故障 | emulator-scrollfix-1.3.4-certificate-result.json |
| 导航滚动状态 | 5 项 PASS | emulator-scrollfix-1.3.4-navigation-state-result.json |
| 四窗口 | 24 项 PASS，受控静音合成视频 | emulator-scrollfix-1.3.4-four-window-result.json |
| 网页与视频控件 | 24 项 PASS，无跳过 | emulator-scrollfix-1.3.4-widgets-result.json |
| 首页与手机控制 | 13 项 PASS，另跳过标签切换 1 项；手机链路为 ADB forward | emulator-scrollfix-1.3.4-browser-controls-result.json |

tail3 common 报告 emulator-scrollfix-tail3-1.3.4-common-features-result.json 验证真实 DOM 的三处查找匹配、前后项、无匹配、关闭重开及受控 HttpOnly 会话导航 / 刷新保留与退出失效；仍跳过下载保存、书签 SAF 导入导出及真实账号 / 重启会话。TLS context 报告 emulator-scrollfix-tail3-1.3.4-certificate-context-result.json 覆盖自签图片、脚本、原生弹窗和四窗口拒绝后的父页 / 其余窗口可用与普通浏览恢复；不定位用户原站故障，不单独隔离过期证书。原 11 任务 FAIL 和 tail2 FAIL 均保留，没有追改为 PASS。

另有 Google 修订包 8c6318757714afcb7307bf9c8b09eafdd1b02da639fb30973832b04584cb11cb 仅私有 staged：相对 3a 只有 GoogleSyncActivity.class 及 classes.dex 变化，其余应用 class 相同，未推广到当前 dist。Google 宿主专项为 20 个用例 / 127 个断言，重跑 PASS，独立于原宿主 619 项、不是新增模拟器通过，也不代表真实 Google 账号登录或 Drive 往返。公开源码扫描 112 个文件 findings=[]、diff check PASS；这仅是源码交付检查，不是 APK、网络或功能验收。

推广前的最终修订候选 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463 曾仅私有 staged，当时 dist 仍为 3a，并非将 8c 推广。相对 3a 的三处源码 / 应用 class 变化仅为 GoogleSyncActivity（Google 401 处理）、MultiWindowActivity（四窗口重复翻页）及 WebPopupController（弹窗默认策略）；APK payload 仅 classes.dex 变化，其余应用 class 相同。修订对应宿主专项独立通过：四窗口 31 项及额外 4 项、弹窗 20 项、Google 20 用例 / 127 断言、配置焦点 17 fixture / 51 断言；基础 619 个数值断言、独立 PhoneRemoteServer protocol 与桌面 DOM 31 项分别记录，不合并为一个数量，也不代替设备、真实账号或网站验收。后续已完成的推广 / 安装及已停止为 FAIL 的同包回归见上方 115f 当前阶段。

2026-11-29 08:08:59 UTC（北京时间 16:08:59）的新独占宿主直连状态探测：源 1 为 HTTP 200，源 2 为 HTTP 404。仅记录该次 HTTP 状态，不公开地址、token 或响应正文，不等同 FlClash 导入、订阅 CRUD、系统 VPN 或节点连通，也不覆盖历史不同响应。 此处 2026-11-29 08:08:59 UTC 的结果来自主机直连诊断请求，显式设置 User-Agent 为 FlClash/v0.9.4；它仅记录该诊断请求的 HTTP 状态，不能证明官方 FlClash 客户端发送了相同请求头或发起了这些请求。

当前仍待证明：真实 Google OAuth / Drive、手机 Wi-Fi、四路高清 / 有声 / DRM、用户网站 TLS 根因、SAF 收藏往返、本轮订阅 CRUD / VPN、B 站 WebView 实际播放及投影仪适配；115f 虽已安装两台模拟器，仍不能继承 3a 的同包功能结果。API 30 / WebView 83 已有上述限定下载通过、观察与失败记录，未全面通过，另一模拟器的功能结果不能移植到该环境。下方按 APK 分层保留原失败和后续补充，不将驱动修订后的通过反推为原失败由误选造成。

## 上一候选 c91：定向回归与补充记录

本节“当前”均指 c91 及该次测试时点，不代表 3a3167 复测；原始失败与补充报告分别保留。

当前版本仍为 1.3.4 / versionCode 15，候选 APK 为 dist/Z7X-Browser-v1.3.4.apk，SHA-256：c91ccc56cb4a84e643b11fe127152709a702eb227874e44a8566641bd4ba1617。相对 57b5，生产代码仅调整网页查找框的上下焦点路由及局部 48dp 按钮；投影仪已关闭，本轮继续本地模拟器测试，尚未整体验收或发布。

| 当前候选已确认项目 | 结果、凭据与边界 |
| --- | --- |
| 当前源码宿主检查 | 619 项及独立 PhoneRemoteServer 协议 PASS，日志 build/qa/host-findfix-20261129.log；查找焦点专项宿主 79 项 PASS。宿主检查不代替设备网页验证 |
| 查找与受控会话 | Android 9 模拟器 8 项 PASS，报告 build/device-checks/emulator-findfix-1.3.4-common-features-result.json，cleanup_errors=[]；验证 3 个真实 DOM 匹配、方向键前后查找、无匹配、关闭重开及受控 HttpOnly 会话在导航 / 刷新后保留、退出失效。合成 HTTP 会话不代表真实网站或 Google 登录 |
| TLS 扩展上下文 | 模拟器 6 项 PASS，报告 build/device-checks/emulator-findfix-1.3.4-certificate-context-result.json；自签 TLS 图片、脚本、原生弹窗及四窗口目标均未到达 HTTP，普通父页 / 其余三窗仍可用，受影响窗口及普通主页面恢复。报告没有 cleanup_errors 字段；退出和恢复依据第 6 项检查，不补造清理字段。未覆盖独立过期证书、真实代理线路或用户原网站故障 |
| 核心九任务序列最终结果 | build/device-checks/emulator-findfix-1.3.4-sequence.json 最终 FAIL，固定并核对 c91 APK；Google 配置 7 项、标签页 8 项、顶层证书拒绝 / 恢复 6 项、导航 15 项均 exit 0 且 accepted=true。pointer 阶段退出 1；后续 scroll-state、four-window、widgets、controls 四任务未启动，不记通过 |
| 光标阶段失败证据 | build/device-checks/emulator-findfix-pointer-1.3.4-remote-navigation-result.json 为 FAIL，已完成 5 项检查；随后播放中菜单 Page Down 断言失败，实际 y=150，未达到最低滚动增量 248.4。短按 2px、四边小按钮、播放中边缘滚动及松键停止、物理 Page Up / Down 的已完成检查不能覆盖该菜单失败。原模式最终恢复，恢复共尝试 2 次；原始失败报告和日志完整保留，未重试序列或修补其状态 |
| 独立光标补充 | 修订原生列表选中观察的驱动后，独立报告 build/device-checks/emulator-findfix-pointer-observed-1.3.4-remote-navigation-result.json 为 8 项 PASS，原模式恢复、无清理错误；不覆盖原 FAIL，也不能据后续成功归因原轮误选 |
| 尾部补充序列 | build/device-checks/emulator-findfix-tail-1.3.4-navigation-state-result.json 的滚动状态 5 项 PASS。随后 four-window 的 24 项功能检查已执行完成，但 ADB daemon 断线导致 reverse / UI dump 清理共 2 项失败，报告 emulator-findfix-tail-1.3.4-four-window-result.json 的 passed=false、尾部序列最终 FAIL；不能记四窗口整项通过。widgets 与 controls 未启动 |

Google 配置仅验证原生遥控焦点及取消，未保存凭据、授权或请求 Drive。当前 common 报告明确跳过下载保存与书签 SAF 导入导出，以及真实网站 / Google 登录和进程重启会话保持；前三类之外的通过项不能覆盖这些缺口。SAF 首次驱动尝试失败，后续预检未显示隔离存储提供器根目录，仍未完成。API 30 / WebView 83 环境已经建立，仅属准备，不是兼容性通过。

旧版 B 站 WebView 崩溃、源 1 CRUD / VPN、源 2 当次 HTTP 404，以及旧九任务完整序列均保留在下方上一候选记录，未当作 c91 复测。c91 尚未完成全部真实网页、视频、手机 Wi-Fi、Google OAuth / Drive、投影仪或全部订阅节点验收。

### 本地功能覆盖缺口

| 功能 | 目前不能证明的范围 |
| --- | --- |
| 光标与视频翻页 | 原轮菜单 Page Down 失败保留；同包独立 observed 驱动 8 项通过，不反推原失败原因，也不作为新 3a3167 的同包证据 |
| 滚动、四窗口、网页控件、首页与手机控制 | 原九任务后四项未启动；独立 tail 滚动状态 5 项通过，四窗口 24 项功能后清理失败，widgets / controls 未启动。57b5 历史通过不替代这些缺口 |
| Google 账号与同步 | 仅配置 UI、取消与合成会话通过；真实 OAuth、Drive 往返及真实账号会话仍未证明 |
| 真实手机 Wi-Fi | 历史手机控制使用 ADB forward；实际局域网手机配对、断连与重连仍待验 |
| 四路视频能力 | 历史受控素材仅四路 320×180 静音合成 H.264；四路高清、有声混音、DRM 与真实平台尚未证明 |
| 用户网站证书 | 本地自签场景验证拒绝与恢复；原网站、代理线路及独立过期错误根因仍未定位 |
| SAF 下载与书签 | 隔离提供器预检未就绪，下载完成 / 取消、文件保留与书签导入导出尚未完成 |
| B 站实际播放 | 57b5 / WebView 66 桌面版出现原生崩溃，移动播放按钮只到 App 推广；WebView 83 仅环境准备，不能宣称兼容或播放已通过 |

## 上一候选 57b5 的执行记录（2026-11-28—29；不代表 c91 复测）

本节中的“当前源码”“当前候选”“最新候选”均指当时 57b5 及其测试时点；原报告文件名按证据保留。以下完整九任务、公开网页和 FlClash 结果仅为上一候选历史，不移植到 c91。

当前版本 `1.3.4` / versionCode `15`。以下按实际执行范围记录，**本轮尚未整体验收通过**；用户已确认投影仪关闭，本轮先完成本地模拟回归，最终 APK 的投影仪复测另行进行。单项通过不代表全部网页、登录、高清视频、真实订阅或所有固件适配。

最新候选 `dist/Z7X-Browser-v1.3.4.apk` 的 SHA-256 为 `57b5e0e712a1cf7797e6df8b92893e69eae55167fd8d1751f2af3b7682a8b8bb`，已覆盖安装模拟器；已完成的同包项目见下表，浏览器常用控制分段 7+6 项、视频默认封面 4 项及真实按住测试均通过。`emulator-complete-1.3.4-sequence.json` 的 9 个任务均退出 0、序列结果 PASS，其中 controls 保留分段恢复记录；这不等于真实网络、账号与投影仪整体验收通过，当前候选尚未安装投影仪。下表通过项均注明所属候选；上一候选 `1d8b56eddab0ab33486c885cc0dc1eb42a97c7b80bad82efe34f2d6eb848769b`、前轮 `5c6e10330ae7904018550a1d0666b2f1163e33e2122b2078d00adf788448a439` 及更早 e02f 的设备结果均不作最新候选凭据。

| 项目 | 已确认结果与边界 |
| --- | --- |
| 宿主测试 | 当前源码 `scripts/test.ps1 -Offline` 的 619 项检查与 PhoneRemoteServer 协议 PASS，日志为 `build/qa/host-google-final-tests.log`；不验证 WebView 渲染或真实网络 |
| DOM 与桌面公开网页 | 当前源码的桌面 DOM / Java / JavaScript 桥接 31 项 PASS，报告为 `build/device-checks/navigation-google-final.json`；fresh Chrome 的真实 B 站视频时间 4.097→4.892 秒，播放时页面滚动 468→2022。桌面版与手机版 B 站首页均 HTTP 200，焦点可达视频卡片。以上均为桌面 Chrome，不是模拟器或投影仪 WebView 验收，也不代表账号、DRM 或其他视频可用 |
| 本地遥控导航 | 当前 57b5 模拟器导航 15 项、光标 8 项 PASS，分别记录于 `emulator-complete-nav-1.3.4-remote-navigation-result.json` 与 `emulator-complete-pointer-1.3.4-remote-navigation-result.json`；含三模式切换、实际视频全屏退出再滚动、2px 精移、四边 16 CSS px 按钮点击、播放中边缘与嵌套滚动。VPN 状态显示核对不代表真实代理已连接 |
| 导航滚动状态 | 当前 57b5 模拟器 5 项 PASS，报告为 `emulator-complete-1.3.4-navigation-state-result.json`；覆盖新文档回顶、fragment、302 fragment、慢资源前滚动及加载中 Back 的历史位置恢复，不外推到全部网站 |
| 网页控件 | 当前 57b5 模拟器 24 项 PASS、无跳过，报告为 `emulator-complete-1.3.4-widgets-result.json`，结束恢复 cursor；受控普通页、模态层、同源 iframe 与 Shadow DOM 的文本 / 选择 / 滑块及 input/change 通过，视频播放、暂停、±10 秒、静音与进度编辑均核对实际媒体状态。范围以 fixture 为限，不代表所有网站或 DRM |
| 浏览器常用控制 | 当前 57b5 分段 7+6=13 项 PASS，报告为 `emulator-complete-1.3.4-browser-controls-result.json`，无清理错误。首页 7 项通过并恢复基线后驱动中断，修复驱动后以 `--resume-phone` 核对相同 APK SHA 与前段清理，再完成手机控制 6 项；不是单次无中断整轮。范围为模拟器和 ADB forward，不代表真实手机 Wi-Fi；此脚本跳过的 tab switching 不算通过，标签专项另验 8 项 |
| 标签页切换恢复 | 当前 57b5 候选模拟器整轮 8 项 PASS，报告为 `emulator-complete-1.3.4-tabs-result.json`：切换独立滚动位置及关闭 / 重开通过，原有 3 个 live tabs 的数量、顺序和选择已恢复，无清理错误；最近关闭槽按测试声明变为 QA 页。每次动作后等待同文档及 y 稳定 1.2 秒，恢复容差保持 ±8。上一候选 1d8 的 8 项结果另存前轮归档 |
| 真实按住方向键 | 当前 57b5 的 `emulator-5584-hold-20261129-092631/result.json` 以真实 v4 按住测试通过：短按 2px、长按实际 617ms，timing_valid / accelerated / release_stops 均为 true |
| 中心键长按与菜单 | 当前 57b5 同份 hold 报告两例通过：实际持有 1501 / 1502ms，UP 后根菜单稳定 411 / 412ms，fixture 点击前后均为 0、未误入子组，BACK 清理通过 |
| 模拟器四窗口 | 当前 57b5 的 `emulator-complete-1.3.4-four-window-result.json` 为 24 项 PASS：四个 320×180 静音合成 H.264 独立推进，暂停 / 恢复进度、切窗滚动保留、关闭一窗后三路继续播放、父子 `window.opener` 与返回单页通过。不代表四路高清、有声混音或 DRM |
| 视频默认封面 | 当前 57b5 模拟器 `video-poster-result.json` 4 项 PASS：四个未设 poster 的视频加载、JavaScript 完成、浏览器存活且无新增崩溃；不代表真实平台播放或 DRM |
| 模拟器重启持久化 | 当前 57b5 导航专项验证了实际进程重启后的导航模式保留；不据此推断所有数据或会话恢复。此前失败环境的 shared_prefs 属主 / XML 异常已备份，仅清空本模拟器浏览器包；不把异常测试数据归为产品保存缺陷 |
| 投影仪最终回归 | 用户已确认关机；本轮只测本地模拟器。上述 SHA 对应当前候选尚未安装投影仪，实机结果保持待验；此前四窗口 URL 输入错位超时仅作历史诊断，不算当前候选通过 |
| 公开 HTTPS 网页 | 当前 57b5 最初无 VPN 轮中 Google 等待 8 秒未确认渲染；随后 FlClash VPN 轮已目视确认 Google 首页、example.com 与 B 站移动首页，视频详情可加载。移动播放按钮仅打开 App 推广层，没有真实播放证据。原始公网站点报告及独立截图复核均保留；未见证书对话框，不代表账号、全部视频平台或用户原证书问题根因已解决 |
| B 站桌面视频兼容 | 当前 57b5 在 API 28 / WebView 66 / SwiftShader 模拟器中，桌面版视频普通启动与 instrumentation 各一次均出现 `Chrome_InProcGp` 原生 SIGSEGV；普通启动 15 秒内退出且新增崩溃 1，报告为 `emulator-bilibili-normal-launch.json`。不能归因观察 runner，根因未定位；已还原移动版设置。受控视频 fixture 通过不覆盖此真实站点失败 |
| 证书拒绝与浏览恢复 | 当前 57b5 候选模拟器 6 项 PASS，报告为 `emulator-complete-1.3.4-certificate-result.json`，无清理错误；系统网络且无 VPN / 全局代理前提下，主 WebView 顶层拒绝本地自签及“过期且自签”证书，未到达 HTTP，只有确认按钮、无绕过入口，关闭提示后普通 HTTP 恢复。过期错误未独立隔离；四窗口、弹窗和 TLS 子资源未做本轮设备回归，仅静态核对取消处理 |
| FlClash 订阅 1 | 当前模拟器 FlClash 0.9.4 通过独立 QA 配置真实导入、单配置 Sync 两次、改名后恢复及删除，URL 与其余编辑字段保留；只读 `last_update_date` 增加 238。原卡片集合与选中项最终恢复，未改原配置。此前重名拒绝和 HTTP 500 是历史响应；本次成功不代表全部节点可用 |
| FlClash 订阅 2 | 本轮核对原始 URL 后通过原生 Import from link 提交，实际 FlClash 显示 HTTP 404，导入被阻塞且未新增 profile；报告为 `flclash-source-two-20261129.json`。关闭错误弹窗后，原配置集合、选中项与 QA 配置缺席均核验保持，未启动源 2 VPN。此前 08:15 严格 TLS 请求和历史客户端亦有 404 记录；仅报告当次响应，不泛称用户地址无效，后续 CRUD / 节点连通未验证 实际 FlClash 请求头未采集，因此其 User-Agent 未知。 |
| FlClash VPN 与停止恢复 | `flclash-vpn-20261129.json` 对浏览器 UID 的只读观察：启动前 transport_vpn / validated 均 false，启动后均 true，且 Google / example / B 站移动首页实际渲染。STOP 公开 action 的 `am start -W` 返回超时，不能据此记操作成功；随后独立观察确认 transport_vpn=false，原选中项恢复且 QA 配置删除。未验证所有节点、速度或投影仪固件 |
| FlClash TV 遥控菜单 | 长按 QA 卡片实际变成选中，未打开菜单，此路径 FAIL；选中 QA 后 MENU 未打开菜单，后续菜单断言 NOT_REACHED。不能扩大为所有 D-pad 路径不可用，也不能写 FlClash 全遥控适配通过 |
| 订阅地址交付 | 本轮使用真实 Java `SubscriptionLink` 对两条私有地址和三种导入协议做 6 次往返，原始路径及查询参数逐字保留，全部通过；不等同客户端完成导入或 VPN 连通 |
| Google 配置原生操作 | 当前 57b5 候选模拟器 7 项 PASS，报告为 `emulator-complete-1.3.4-google-config-result.json`，无清理错误；覆盖从真实菜单进入、两个输入框和按钮的方向键可达、左右编辑光标与返回取消。未保存 OAuth 凭据、未发起授权或云端请求 |
| Google OAuth / Drive | 用户尚未配置 Google OAuth 客户端；上述配置 UI 通过不代表真实登录，授权与 Drive 同步往返尚未验收 |

当前导航策略是新装默认光标，升级保留已有选择。短按方向键移动 2 个物理像素，长按加速并可在边缘继续滚动；TV 焦点作为兼容选项保留，不保证全部网站适配。网络主入口为“FlClash · 订阅与 VPN”，旧版管理器仅在高级选项保留本地副本；修改副本不会同步到 FlClash。

最新导航修复使显式导航仅在新文档 commit / finish 时复位滚动，用户交互或历史导航会取消复位；移除 `loadUrl` 前归零，保留历史位置。四窗口以 generation 和 ticket 保护滚动快照，导航、输入或关闭会取消旧恢复。WebView 默认整页焦点染色已关闭，自绘 TV 框与光标保留。

已保留 `MainActivity.editShortcut` 上下键路由修复，左右键继续移动文本光标；当前 57b5 常用控制首页段覆盖编辑、保存与读回。本轮另确认 `GoogleSyncActivity.configure` 的客户端 ID 单行输入吞下方向键，现显式路由上下焦点，保留左右光标操作；57b5 候选的 Google 配置 7 项已通过。当前方向键及中心键 hold v4 证据为 `emulator-5584-hold-20261129-092631/result.json`，前轮 010420 报告只作历史。最新候选的标签恢复使用不可变坐标和 pending 状态，于 commit / finish 恢复，绑定 WebView、Tab、generation 和 ticket；用户输入、显式导航、首页、stash、Back、reload 取消恢复，第二次 onPageStarted 取消旧 pending，并校验 URL 防止过期恢复。

中间构建 fb62 曾把 A 页恢复到 2049，而不可变基线是 1018；排查发现 `RemoteWebView.scrollPage/scrollDocumentPage` 返回 `JSON.stringify` 造成双重编码，原生 JSONObject 解析失败后可能后备或重试而重复翻页。最新候选改为 JavaScript 直接返回对象。测试要求同文档及 y 稳定 1.2 秒，离开前复核不可变基线，恢复容差仍为 ±8；本轮 57b5 的标签专项 8 项已通过，其他设备结果以上表为准。

额外驱动诊断不计作产品失败或整轮通过：hold v3 旧 Accessibility root 误判由前轮 v4 正确观测替代；observed 导航 7 项后 UI dump 非零退出且 stderr 为空，原 cursor 首次清理恢复成功。驱动增加固定安全诊断与最多 3 次只读 UI 重试，不重放按键。标签页前两次驱动问题均清理恢复成功，后续原生 ListView 观察定位已检出上述真实恢复缺陷；最新候选回归结果另行记录。

历史诊断：模拟器清理前已将浏览器全部数据备份到私有 tar，仅清空 `emulator-5584` 浏览器包，未清除 FlClash 或投影仪数据。旧权限 / XML 异常、overlay 清理失败、重复 URL metrics 串扰及前轮成功重跑均保留为诊断；不把异常测试数据归为产品保存缺陷，也不当作最新候选通过。私有订阅地址、响应正文和备份不进入公开记录。

FlClash 后续真实测试使用独立 QA 配置，源 1 导入、更新、编辑恢复及删除通过，浏览器 UID 在启动后观察到 VPN / validated 均 true，并实际渲染上述公共首页。停止 action 等待超时后以独立 observer 确认 VPN transport 已为 false；原卡片集合与选中项恢复，QA 删除。原卡片 UI 基线仅相对时间一行变化，枚举替换该行可复现原完整 hash，未为匹配基线而修改原 profile。早期未启动 VPN 的检查及 HTTP 500 只作历史；各阶段与 TV 菜单失败仍须分开报告。

历史订阅诊断：2026-11-28，订阅 1 使用精确 UA `ClashMeta/1.18`、`FlClash/v0.9.4` 均曾返回 HTTP 200，分别为 40 / 21 节点、各 1 处重名；本地 FlClash 0.9.4 的 handoff 与 Confirm 完成后，核心以重复名称拒绝当时配置。后续单次精确 FlClash UA 请求返回 HTTP 500。这些历史结果与 2026-11-29 08:15 的 HTTP 200 / 18 节点无重名响应分别记录，不推断当前仍有重名，也不说明订阅本身无效。没有自动去重、修改原订阅、节点或路由。
这些带 UA 的主机探测发生在不同时间；响应差异不能证明是 User-Agent 导致。官方 FlClash 客户端实际订阅请求使用的 User-Agent 仍未核实。


2026-11-29 08:15 的检查每源仅请求一次、未跟随重定向，继续校验证书；原始正文仅保存在忽略的私有目录，公开记录只保留安全统计。订阅 1 的 YAML 结构及组引用检查不代替核心验证；后续实际客户端与 VPN 结果见上表。真实 Java 离线交付校验的 6 次往返全部保留原始路径和查询参数，未发现当前浏览器编码改坏两条地址的证据，此离线项自身不构成代理连通证明。
The 08:15 check was also a host-side request explicitly selecting FlClash/v0.9.4 as its User-Agent, not an observed official-app request.


独立长按 runner 的源码、构建命令、extras、截图及结果说明见 [`tests/android-hold/README.md`](../tests/android-hold/README.md)。测试会重启目标应用并打开受控 fixture，执行前应保存工作、记录原模式，结束后恢复；QA APK 不进入发布产物。

## 历史执行记录（以下 1.2.x 及更早结论不代表 1.3.4）

2026 年 11 月 28 日的 1.2.3 回归使用 Android 9 / API 28 / x86_64 模拟器 emulator-5584（WebView 66，1280 × 720）。浏览器与代理管理器 v1.2.3 构建、安装通过；宿主机 590 项测试通过。模拟器 TV 焦点 5 项和遥控导航 19 项通过，覆盖焦点点击、光标移动与松键停止、视频播放期间滚动、嵌套滚动、全屏退出及模式重启保留。首页两列、三列、四列布局均已显示检查，D-pad 能打开布局选择，测试后恢复四列。代理管理器本地订阅流程 6 项通过：导入、无效新地址回滚、编辑名称与订阅地址、刷新及删除；无效更新保留原配置文件。真实 B 站网页检查来自独立桌面 Chrome，不代表模拟器 WebView 播放兼容。AndroidRuntime 崩溃日志没有新增异常。投影仪当前关闭，本版尚未做真机测试；本轮未验证用户的真实订阅凭据、FlClash VPN 连通、Google OAuth 或投影仪固件行为。

2026 年 11 月 28 日的 1.2.1 既有检查使用 Android 9 / API 28 / x86_64 模拟器（WebView 66，1280 × 720）。浏览器与代理管理器签名构建、安装和启动通过；宿主机当时 556 项测试、桌面 DOM 导航 16 项和 TV 遥控器 5 项通过。已验证首页快捷入口增删与网格布局，并使用用户提供的远程订阅完成管理器导入、更新和删除。尚未完成 Google Cloud 真实账号授权或 Drive 往返。FlClash 深链可打开其主界面，但首次启动提示曾挡住订阅确认页，因此 FlClash 最终导入确认与 VPN 连通尚未验证。管理器中的更新和删除只作用于本地暂存副本；FlClash 内配置需在 FlClash 中单独维护。

以下为历史 Android API 28 / API 30 模拟器记录，最初执行日期为 2026 年 11 月 20 日；它们不代表 1.2.2 的全部功能或投影仪真机验收。

## 历史验证范围

当时开发环境为 Windows，使用官方 Android API 28（Android 9）和 API 30（Android 11）x86_64 模拟器进行运行检查。模拟器使用机器已有的 WHPX 加速，没有安装新的系统组件。当时未连接极米 Z7X 真机，尚未获得其 Android / GMUI / WebView / CPU ABI 读数；这段历史描述不代表当前设备连接或验收状态。

最低 Android 5.0 是构建下限，实际运行测试覆盖 Android 9 与 Android 11；**不能表述为已经通过 Z7X 真机或所有 Android 版本测试**。两份模拟器使用不同版本的 Chromium WebView，分别覆盖应用代理不支持与支持的路径。

## 历史检查

- Windows 宿主机自动化测试通过：UrlUtils、BrowserTabs、HomeShortcuts、GoogleBookmarkSync、BrowserStore 与 ProxyProfileStore，共 590 项。Android 9 模拟器焦点和遥控导航回归分别通过 5 项和 19 项，代理管理流程通过 6 项；记录由 scripts/tv-focus-smoke.py、scripts/remote-navigation-smoke.py 和 scripts/proxy-profile-ui-smoke.py 生成。桌面 Chromium 本地 DOM 导航另通过 16 项。准确范围见 TESTS.md。这些测试不代替真实固件验收。
- 首页提供两列、三列或四列快捷入口网格；快捷入口仍可添加、编辑、删除和上移 / 下移，布局选择保存在本机。模拟器已检查各列数和布局对话框的 D-pad 操作；自由拖放和组件级摆放尚未实现。
- 代理订阅支持新增、编辑名称 / 地址、更新和删除；换地址时会先下载并校验，再替换旧配置。HTTP 订阅未加密，建议使用 HTTPS。浏览器的系统级 VPN 仍由 FlClash 等客户端提供。
- Android 9 模拟器实际添加并删除了首页快捷入口；5 个入口的最后一项保持四列网格宽度。首页管理支持编辑、排序和删除；模型层的增删改排与持久化另由主机测试覆盖。
- 远程 Clash / Mihomo 订阅在 TV 管理器模拟器中完成导入、重新更新和删除。此项只验证管理器取得并保存配置副本；没有将该结果推断为 FlClash 已导入、VPN 已启动或流量已走代理。
- Android API 28 模拟器完成浏览器 APK 安装、启动、主页与兼容信息页面检查。通用 Android API 28 环境能够启动，不证明极米固件、原配遥控器或 DRM 平台已经通过验证。
- API 28 还完成受控 HTTP / JavaScript 网页加载和覆盖安装后收藏保留检查。其 Chromium 66 内核不支持应用代理，程序正确识别并提示系统 VPN。
- 历史 API 30 / Chromium 83 测试验证了 HTTP 代理绝对 URL 请求及源站标记、SOCKS5 握手和网页加载、关闭代理端口后源站无直连请求。目标使用可直接到达且不是回环地址的 `10.0.2.2:8765`。该组结果使用 2026-11-20 的 v1.0.0 构建，不代表本次版本完整回归。
- 历史 API 30 还测试了遥控方向键、短按确认触发网页 JavaScript、长按确认打开菜单及 schema 2 数据保护。原始结果与边界见 [`runtime-api30-results.json`](runtime-api30-results.json) 和 [`RUNTIME-TESTS.md`](RUNTIME-TESTS.md)。
- 两份 FlClash 官方 APK 已完成完整文件 SHA-256 复核、`aapt` manifest / ABI 检查及 `apksigner` 签名检查。两包均为 `com.follow.clash` / `0.9.4`，`minSdk 24`、`targetSdk 37`，具有电视启动入口；各自只包含文件名指示的 ARM ABI。两包均通过 APK v2 签名验证，签名证书 SHA-256 相同：`2859e236b6c1c6073773752678c52e8e902a9503ae9beed6729ca999c376841c`。

没有对 FlClash 的 VPN / TUN、实际订阅节点、HTTPS CONNECT 隧道、特定 DRM 视频及 Z7X 固件进行运行验收。后续补充这些项目或更高 API 版本时，应按实际日志更新记录，不能从 HTTP 代理测试推导全部网络场景通过。

## 1.3.4 当前设计与兼容条件

| 项目 | 检查结论 |
| --- | --- |
| 浏览器包名 / 版本 | `com.lantern.tvbrowser` / `1.3.4`（code 15） |
| 浏览器 SDK 配置 | `minSdk 21`、`targetSdk 35` |
| 电视入口 | manifest 同时声明普通启动入口与 Leanback 启动入口；触屏不是必要硬件 |
| 显示方向 | 横屏设计 |
| 网页内核 | Android System WebView / Chromium；不捆绑完整 Chrome |
| 代理能力检测 | 依 WebView 的 `PROXY_OVERRIDE` 能力检查，不能仅凭 Android 版本保证支持 |
| 无应用代理能力 | 提示改用系统 VPN；不静默降为直连 |
| 本机数据 | 收藏 / 历史 / 设置保存在应用私有数据中；收藏 JSON 备份不包括 Cookie、密码和订阅 |
| 证书与外部协议 | 不忽略 TLS 证书错误；特殊协议不自动跳转外部应用 |
| 网页弹窗 | 用户手势触发的 `window.open` 支持独立子页并保留父子通信；父子合计最多四页，四窗口模式占用空位；自动弹窗被阻止 |
| 网页导航 | 新装默认光标，升级保留已有模式；短按 2 物理像素、长按加速；TV 焦点是兼容选项，不能保证所有网站适配 |
| 代理 VPN | FlClash 是统一主入口，由其管理订阅与 VPN；高级选项保留旧版副本及应用代理，不捆绑或修改 FlClash 内核 |

以上内容来自源代码与官方资料检查，不能代替运行时验证。

## 真机验收顺序

使用设备自身允许的 APK 安装路径。若使用 ADB，需由设备所有者先开启受支持的调试；不要刷机或变更系统组件来完成测试。

1. 记录设备型号、固件、Android API、ABI 和 WebView 版本。可用浏览器“内核、系统与兼容性”页面，或运行下面只读命令。
2. 安装浏览器并从投影仪应用列表启动，确认没有“无触屏无法操作”“闪退”或横竖屏异常。
3. 只用原配遥控器依次操作主页、输入框、菜单和对话框，确认焦点清晰、所有常用按钮可达。网页测试方向键、短确认、长确认、返回键及无独立菜单键的情况。
4. 打开普通 HTTPS 页面、中文页面和长页面；检查指针位置与实际点击坐标一致，边缘滚动、翻页模式、桌面模式、文字大小与缩放有效。
5. 播放一个设备能解码的普通 HTML5 视频；进入 / 退出网页视频全屏；分别检查返回键、失去焦点、切后台与恢复。单独记录 DRM 平台限制，不把普通视频成功等同于所有视频平台可用。
6. 收藏两个网页、重启应用、确认收藏和设置仍在；导出收藏、清空 / 导入并核对合并结果；历史与 Cookie 清理分别检查。
7. 使用一个小型 HTTPS 文件测试下载、系统文件选择器、覆盖 / 取消及网络中断。确认故障时没有误报成功；部分文件按提示清理。再测试一次文件上传和收藏备份。
8. 安装与设备匹配的 FlClash，导入自有配置，确认系统 VPN 授权与浏览器访问；若系统不兼容，记录原因并改用兼容客户端 / 路由器。
9. 单独测试浏览器 HTTP 与 SOCKS 应用代理：正确主机端口、错误端口、服务停止、重启恢复、退出应用后配置保留。错误代理时不得自动直连；切换“系统网络”必须是明确用户操作。
10. 检查应用代理不受支持的 WebView 提示。连接检测只能证明 TCP 可达，需用受控服务日志核对实际 HTTP / HTTPS 请求的代理路径。
11. 连续使用至少 30 分钟：多次打开长页面 / 视频、快速反复按遥控器、切后台、网络断开恢复；观察内存不足、WebView 进程退出与恢复提示。

```powershell
adb devices
adb shell getprop ro.product.model
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk
adb shell getprop ro.product.cpu.abilist
adb shell dumpsys webviewupdate
adb shell dumpsys package com.lantern.tvbrowser
```

若某旧系统没有 `ro.product.cpu.abilist`，补查 `ro.product.cpu.abi` / `ro.product.cpu.abi2`。不要在公开问题报告中上传设备账号、订阅、Cookie 或完整个人浏览记录。

## 建议记录的结果

| 测试项 | 状态 | 备注 |
| --- | --- | --- |
| Z7X 安装与启动 | 已有真机运行记录；最终 APK 全量复测待完成 | 不以早先版本单项结果替代最终验收 |
| 原配遥控器完整操作 | 前轮部分通过，最新候选待完整复测 | 5c6e 导航 15、光标 8、hold v4 和常用控制恢复结果不替代最新候选及实体遥控器验收 |
| 普通网页 / 中文输入 / 缩放 | 公开 HTTPS 页面显示通过，其余按项验收 | 网页显示不代表输入、登录及视频播放通过 |
| HTML5 视频与全屏 | 当前 57b5 受控视频控件及全屏退出滚动通过；真实 B 站移动版未证明播放，桌面视频页两种启动均崩溃，根因待查 | 实机待验；fixture 不覆盖真实站点失败 |
| DRM 视频站点 | 未承诺支持 | 依系统 DRM 与平台政策 |
| SAF 上传 / 下载 / 收藏备份 | 待真机验证 | 固件必须提供文件选择器 |
| 系统 VPN + 浏览器 | 待目标设备验证 | VPN 客户端独立授权 |
| HTTP / SOCKS 应用代理 | API 30 模拟器通过；待 Z7X 真机验证 | 受控代理 / 源站请求与握手日志 |
| 应用代理故障不自动直连 | API 30 受控 HTTP 场景通过 | HTTP / SOCKS 关闭端口后源站均未收到直连请求；不等于所有协议的全机隔离 |
| 代理配置管理器深链导入 | 待目标设备验证 | FlClash 行为依客户端版本 |

## 官方核验资料

- Android WebView 不是完整浏览器，应用负责导航与交互：<https://developer.android.google.cn/develop/ui/views/layout/webapps/webview?hl=zh-cn>
- Android TV 的遥控器和焦点要求：<https://developer.android.google.cn/training/tv/start/start?hl=zh-cn>
- AndroidX ProxyController 与 WebView 代理支持：<https://developer.android.google.cn/reference/androidx/webkit/ProxyController>
- FlClash 官方客户端与其许可证由上游项目独立维护。

本记录不将极米官网的“U 盘升级固件”入口当作“安装第三方 APK”的入口。两者不同；Z7X 具体 APK 安装界面尚无本次可核验的官方机型专属说明，因此安装步骤采用条件式表述。
