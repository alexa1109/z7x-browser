# 自动化测试

<a id="fix-137-20261202"></a>
## 2026-12-02 · 1.3.7 / code 18 冻结证据：PARTIAL_WITH_RETAINED_FAILURES

本版移除四窗口生产功能和专用分支，保留单窗、普通标签、弹窗、共享设置与分页。以下报告均按当前候选及各自范围绑定，不继承旧包通过项，不把移除四窗视为媒体修复成功。原始报告仅随私有交接保存；公开文件名 / 相对路径和原始字节 SHA-256 用于核对，不代表原始报告公开上传。

### 候选、宿主与最终聚合

`dist/Z7X-Browser-v1.3.7.apk` 为 140270 bytes，SHA-256 `2a1b15bad2661ccd5eeec878ec05b99841d7162e37dd9e0dd76af0397d8e620d`，原签名连续性已核对。本轮分发产物及八份安装 pull APK 复核一致（模拟器 r1 / r2 / r3 / r4 / r5，实机 r1 / r2 / r3）；较早结构化绑定收据只包含其当时三份 pull，不能说该旧快照覆盖全部八份。原构建进程 exit=null / UNKNOWN；日志成功标记和产物校验不能推定进程 exit 0。

最终宿主 r3 三个入口均 exit 0 / PASS：`scripts/test.ps1` 实跑 8 个 Java 主类和 6 组 Python 生命周期；native-entry 为 12，phone-only 为 14 项正式测试，不将较早 26 个审阅场景当作该测试数量。普通标签生命周期 `tests/test_tab_page_lifecycle.py` 覆盖 7 个实际生产方法、9 场景 / 50 检查 / 8 个实际源码负对照，共享分页 `scripts/page-scroll-dispatch-host-test.py` 保留独立回归。host-only 不能代替设备或真实网络。

最终独立聚合：19 次正式尝试为 13 PASS / 6 FAIL / 185 条检查；14 个最新环境 / 任务范围为 13 PASS / 1 FAIL / 166 条检查，唯一最新 FAIL 为实机 full-controls r1。phone-only 独立分组，不替代 full-controls。这些是记录条数，不是唯一覆盖率 / 全量验收。模拟器 r5 widgets 24 + remote 22 + controls 13 共 59 条 PASS 检查，controls 另有 SKIP 1，计划项完成且无活动任务。

| 绑定 / 聚合 / 决策私有报告 | 结果和范围 | 原始字节 SHA-256 |
| --- | --- | --- |
| build/private/repair/regression137-independent-review-r1.json | 19 次正式尝试：13 PASS / 6 FAIL / 185 条检查；14 个最新环境/任务范围：13 PASS / 1 FAIL / 166 条检查 | 6dd9fc446db895b39a8ef4c0f5aec232cdda9bc8b02584f9ceee1367d47f4d07 |
| build/private/repair/regression137-emulator-r5-final-audit.json | 模拟器 r5 控件24、遥控22、完整浏览控制13条检查通过；完整控制另有 SKIP 1 | a39208d510a59e77f5fbb9f3ad578339215338794a121bbfecc178588d06c383 |
| build/private/repair/regression137-emulator-r5.json | 最终模拟器队列 PASS，计划项完成，无活动任务 | 117dfd778badb1eac18e130cb86307033848b984894e0dbe436218b6239ae13c |
| build/private/repair/host-final137-r3-outcome.json | 三个宿主入口均 exit 0 / PASS：统一入口、native-entry 12、phone-only 14 | af3375abe0eb738b09ffb367dd92f8900aab9506d5891ac05e290d2954d326d3 |
| build/private/repair/candidate137-build-host-apk-signature-install-binding-20261202-r1.json | 候选、原签名与该收据时点三份安装 pull 绑定；原构建进程 exit 为 null / UNKNOWN | 43282a148b90d2a9177465c14fca593dd6778df26e71367c4dd36009c8fc2dfd |
| build/private/repair/regression137-physical-phone-only-r3-audit.json | 实机 phone-only 6 条 fresh 检查及七步清理；不继承完整控制检查 | b3681dbeaaca74a2b1c55ba490948a84599216c240ffc06f53f12251b62fafd9 |
| build/private/repair/regression137-physical-r3-audit.json | 实机 r3 phone-only 6 / remote 22；分别限定范围 | 86efce0f3a67cd83286fb1d2cdca3809398ab5e01e885802c27e51b0f682326c |
| build/private/repair/physical137-cleanup-power-independent-review-20261202-r4.json | 实机定向清理与电源审计；sleep 输入成功，后置状态不可验证 | b720e3c07c75e0ac1284f0dd81d9a568eda26d67c58de2bc8d66f505c96492e4 |
| build/private/repair/historical-raw-evidence-recovery-20261202-r1.json | 历史19份缺口中精确恢复2份原始字节，当前剩余17份未找到 | d8d78d53366ab7c32e291eb15a9d74b9ee90b6ea32713c02bf45f6e8f0d4056a |
| build/private/repair/historical-raw-evidence-recovery-independent-review-20261202-r1.json | 两份恢复字节的源切片、预期 SHA、JSON 与稳定性独立复核通过 | c78c311f78d46881bf63f92e4ec3beb9fd95d7cdec5352be8abe58ceaf9b24ef |
| build/private/repair/supplemental-official-research-20261202-r4-CORRECTION.json | 撤回 r3 官方网页读取成功说法：工具结果空白，无可核对正文及来源 ID | 5aab8c1c9b5cad1232598d54f61268e8ae6bd16f18f057e93c935a7caec78d10 |
| build/device-checks/repair136-day-newapk-physical-entry-r1-four-window-result.json | 旧生产实机四路 FAIL；局部正常退出与回放不覆盖四路失败 | d3530f9bb61e8c248c4b2959940ab164ecccdcdf4b048c7c01a8b3a13291646d |
| build/private/codec-probe/physical-long-cold-r4report.json | 旧独立 framework 长素材 driver PASS / media FAIL；无循环，其他三路推进 | 88ebdb1f480eb32f60953741c36c0f7cc0c2e4a535594f2481bce7108f815d9f |
| build/private/native-codec-probe/native-vendor-long-cold-r2-result.json | 同次启动的 native 四路失败；render / stopFailed 保留，其他三路真实输出 / GL 推进 | 08b1c75c2d48418cea9e3f66d6ebce03d06fe2a963f998dce002c2273f0c6062 |

### 全部 19 次正式设备尝试

下表文件均位于 `build/device-checks/`，统一前缀 `repair137-`、后缀 `-result.json`。检查数按报告 checks 长度原样记录，FAIL 中的记录并不表示整套通过，零条也不是未执行 / 无错误证明。

| 文件名中段 | 终态 | 检查记录数 | 原始字节 SHA-256 |
| --- | --- | --- | --- |
| emulator-common-r1-common-features | PASS | 8 | f5de03e1eb5530e8f1d270f78edc57a5f2433be138f6289a265816251d09883e |
| emulator-certificate-r1-certificate | FAIL | 5 | 72eb4242127ab16555f6dd614cf333bc0d26b9fefb94985a01d51cfd7cba0cdb |
| emulator-certificate-r2-certificate | PASS | 6 | c3816d58d3ee6606a9c3ffa1b41ed3f5a2c758369857cb07171d41ed72067c0e |
| emulator-certificate-context-r2-certificate-context | PASS | 5 | e5880f3ca34bbf28ac8941be5ee1156ae427c2ffb8c89af8b05b338b34c805b1 |
| emulator-google-config-r2-google-config | PASS | 7 | 5ed51a1dc4b13a05ad08089799ab80e5e695dca35ec9312a01863a7482826a47 |
| emulator-tabs-r2-tabs | PASS | 8 | 2d8132ceaca030b058e21f2f86bc8f745fb762c864a3bb14b3e5bf8238da3d8d |
| emulator-navigation-r3-navigation-state | PASS | 5 | 468f945149cff1e716d934b252caa008ff9d4c1c845f394fce519ff5010b5e98 |
| emulator-controls-r2-browser-controls | FAIL | 4 | 5d5c3d28cd4aa3fe8fc2ab3be26a586d8a8b084f17e740e69498a19352511007 |
| emulator-widgets-r3-widgets | FAIL | 10 | d60d6bbc6298ec164f0787b250134ebd5bfb3272ce258e9e72c99eb5e1b49ef0 |
| emulator-widgets-r4-widgets | FAIL | 0 | aea5cb23daaca23c3506baf54c0850bd99cdb4e8dd887da0363af21e9f6573fe |
| emulator-widgets-r5-widgets | PASS | 24 | 21fcb1db00d8f31d5a21547f3dd81bd6c886741247870f3484ea90bfdb4ffaee |
| emulator-remote-r5-remote-navigation | PASS | 22 | e53e7d399ca7f58a3fa83de4029e13bfe9305c97a256afb0a4a2d38bb8e60b34 |
| emulator-controls-r5-browser-controls | PASS | 13 | 734cc7f4c7da8fb51bdd2a61450634333f3a63b973c689efc724ab13bdd66c39 |
| physical-controls-r1-browser-controls | FAIL | 11 | 9bda8e3c9ff2750454f8d7fa73dadfc9e5d0c90593376952c8f7d087f1503fb7 |
| physical-navigation-r2-navigation-state | PASS | 5 | 458726639819a1f3aa7949716c460259396f7040e58fea71005b14f34cdcf718 |
| physical-widgets-r2-widgets | PASS | 24 | a8538ea8137ef76e84067d1b51137e8cc8fc2de7a5438419fb272de173f1c0dc |
| physical-remote-r2-remote-navigation | FAIL | 0 | f5114ad1518ef7b8b34217f9fa631e4c45d561ba7f4da7e64a3dafe58a247358 |
| physical-phone-only-r3-browser-controls | PASS | 6 | ab0ef95ddd7ba94fff3c83930dfcdf7fa41d9d93c11551784558eaa1552fe7e4 |
| physical-remote-r3-remote-navigation | PASS | 22 | 6b03a75e2d94a686b864a49c487644514c96554b4c606df56c175a70279c1c77 |

### 范围、历史失败与清理解释

- certificate r1 FAIL 保留；后续有界 fresh-read 恢复驱动后的 r2 PASS 独立成立。tabs r2 恢复原活动标签数 1 / selected 0，但最近关闭项有意成为 QA B，不是全部数据恢复。
- 模拟器 controls r2 首字符预期长度 1 / 实际 0，未执行 Save，根因未知；旧 URL 标记只证明调度 / 打开窗口，不是精确 URL 恢复。widgets r3 socket 10055 后只有模式恢复，reverse / UI 清理不完整，完整清理 UNKNOWN；r4 daemon 握手失败为环境阻塞，不认定产品缺陷。
- 实机 controls r1 的 11 条为 10 业务 + 1 清理，FAIL 在 exec-out cat，不是已证实的监听关闭断言失败。布局 / 标签 / 快捷基线只是部分恢复，原 URL / 主页精确恢复未证明。实机 remote r2 为 ADB input.keyevent 返回 1，不能唯一归因 10055 或产品，模式恢复不等于全部清理。
- ADB 数字主机 r2 自动启动 10061；r3 清除 socket 环境并显式端口 5038 start-server 后成功，只是该实验结果，不证明泄漏或唯一根因修复。
- 模拟器 full-controls r5 为 13 条 fresh 记录（12 业务 + 1 清理），无继承检查；已有标签切换 SKIP 1，原因是单标签或非 fixture 用户标签。为保护最近关闭数据，排除标签新建 / 关闭。清理记录确认生成快捷入口删除且原标签 / 排序一致、布局 / 选中标签恢复、所建手机 session native-disabled / 监听关闭 / session 停止确认，新增崩溃 0，cleanup_in_progress=false。
- r5 initial_address_reopened 只证明重开发送，不是两次精确原地址回读或完整页面状态恢复；报告没有 cleanup_errors 字段，缺失不能等同空数组。full-controls 对关闭监听的失败探针允许较宽 OSError / HTTPException，弱于 phone-only 窄异常允许列表；没有 phone-only 七步清理或两次精确地址证明。
- 实机 phone-only r3 的 6 条为 5 条 fresh 手机业务 + 无新增崩溃，明确排除 tabs / layout / shortcut CRUD，不继承完整控制检查。七个显式清理步骤 PASS，native-disabled / 窄列表监听关闭确认，初始原生地址两次精确回读；不恢复原滚动 / 历史。使用 ADB forward，不是实际手机 Wi-Fi。remote r3 22 条独立成立。
- 最终电源审计前原生主页两次读回；两个 codec QA 包实际卸载，另两个本已不存在，之后四个均不存在。五个 UI 路径原来就不存在，不是五次删除；forward / reverse 空只针对自有 QA。reboot -p / svc power shutdown 为 129 / 137，之后仍成功读到 Awake / Display ON；sleep keyevent 223 返回 0，后置读状态失败 / 空 / 连接关闭，sleep 后关屏、睡眠及完整断电未验证。

### 历史原始字节恢复与研究纠正

原冻结审计的 19 份历史原始报告缺口保持不变。本轮从有界已扫描材料中恢复其中两份精确原始字节，独立核对源切片、预期 SHA、JSON 与稳定性，当前剩余 17 份未找到。恢复后的两个原始字节 SHA-256 为 `012909a69c1639a7694a90ad5502edd0b0e056b25bd6ababc56065b8c160b989` 和 `aeb6476150652d374cead75dbe21caba698bbae0a5ed17db9168f2955d2522ba`。未恢复原文件系统元数据；未找到不等于物理不可恢复，也不使其余 17 份可恢复。不因这两份恢复就推导全面清理许可；旧历史的 19 份措辞保留各自时点。

官方开发者站最初直接超时记录保留。AOSP 官方源码镜像 Android 9 tag android-9.0.0_r1 的已保存正文支持“并发上限提示依赖资源、WebView 暂停为尽力而为、destroy 非同步 codec 释放验收依据”的边界。后续 r3 声称官方网页读取成功，因工具结果空白且无可验证正文 / 来源 ID，由 r4 CORRECTION 明确撤回。上游 #8987 / #9630 只按已保存文本 / 评论审阅，#9630 不作为维护者针对本机的诊断或修复。

native 对照与 framework 为同次启动，render / stopFailed 和其他三路真实输出 / GL 推进分别保留；released / fresh 不抹去失败。AVC 查询 vendor-only / 无 Google 名称不证明所有软件 codec 不存在或固定三路上限，具体根因仍未知。

真实账号 / Drive、真实手机 Wi-Fi、全部订阅节点和自然更新周期、公共站点、DRM、高码率与长期稳定均不在已完成全面验收范围。本文仅记录本轮验收 / 冻结，上传与恢复另以实际收据确认。未宣称全面稳定或稳定 Release。以下旧版 FAIL / UNKNOWN 和原始记录原样保留。

<a id="fix-136-20261201"></a>
## 2026-12-01 · 1.3.6 / code 17 进度证据：IN_PROGRESS_WITH_KNOWN_FAILURE

本轮生产生命周期与资源清理修改的 5 个宿主回归组、9 项基础回归均 PASS，原签名生产构建与本地 APK 身份核对完成；候选已安装到实机并 pull 回核对哈希，完整生产实机终态待确认。下列分别列出生产宿主、构建 / 安装身份和独立 QA 对照的冻结原始文件哈希；宿主通过和 QA 对照不等于 1.3.6 实机验收通过。原报告仅保留在私有备份，不随公开源码或 Release 发布；公开表仅提供受控路径 / 文件名、范围和原始字节 SHA-256。以下 1.3.5 及更早记录原文保留。

| 私有报告 | 已确认结果与限制 | SHA-256 |
| --- | --- | --- |
| `host-production-final.json` | 最后 5 个生产宿主回归组全部 PASS；不代替实机结果 | `035bfdac5fcce5ecd905166b274df3bfbbae30f3e4c2f722cff280358a5896f9` |
| `host-baseline-r2.json` | 9 项基础回归 PASS；独立范围，不与其他组重复累计 | `b882db71b0f0aad26cb65b6957686d9f0683f910438dd2adf3610c5dbf557d54` |
| `final-production-identity.json` | 原签名构建 1.3.6 / code 17；本地 APK 身份已核对；安装结果另见下列收据 | `60b0097c802ef395f2912c02146cace2fe6712d98905a265840cb859178fd977` |
| `build/private/repair/install-final-cold-r1.json` | 生产候选及两款独立 QA APK 实机安装成功，pull 回哈希均与本地产物一致 | `f1e9f721408183d5ea044d8eca93609b1c3592155b9ea86f91c1faab85a977df` |
| `physical-short-r2-report.json` | 原始总态 ERROR；1 / 2 / 3 路 PASS，四路流 2 错误 3 且零推进；暂停、单路恢复及释放元素 PASS，fresh 点击前驱动错误 | `4e892e1bdc6bd1aacda40b89cf5c4e923179c4ec192400d68a821a90368f04a3` |
| `physical-long-r3-report.json` | driver PASS / media FAIL；120 秒无循环素材初始单路零帧、未就绪，不作为独立四路复现 | `5110c6fdfa44508d92ff309f002c5027170b84091f34e978d9c8fda001777933` |
| `build/private/codec-probe/physical-long-cold-r4report.json` | 新启动后完整 10 阶段 driver PASS / media FAIL；先 1 / 2 / 3 路 PASS，四路仅流 2 错误 3、暂停停在 167 帧，其余三路推进；seek / wrap 0，健康 view 0 / 新 view 的两个 fresh PASS，清理错误 0 | `88ebdb1f480eb32f60953741c36c0f7cc0c2e4a535594f2481bce7108f815d9f` |
| `native-vendor-r1-result.json` | 单路 / 三路 PASS，四路 FAIL，release-all 失败且 fresh 跳过；首路输入 PTS 触及短素材循环边界，GL 因素未隔离 | `cc6f342367549f6161f216025150d12ca673bd6d243e4880c17f709ae3d6fd81` |
| `native-google-r1-result.json` | 显式旧 Google 名称 create 时 illegal_argument、零帧；无运行时 codec 清单，不能推出所有软件 AVC 解码器不存在 | `a67d9b6bcebc57fbf9593eab62ecaee1179211e75c9b25d6e12fce21860fb599` |
| `build/private/native-codec-probe/native-vendor-long-cold-r2-result.json` | 同次启动、framework fresh 成功后；单路 / 三路 PASS，四路旧 id 1 render illegal_state、stopFailed，其余三路真实输出 / GL 消费推进；全部 released，fresh id 4 PASS；无循环、未 EOF、seek 0 | `08b1c75c2d48418cea9e3f66d6ebce03d06fe2a963f998dce002c2273f0c6062` |

该轮已安装 APK 构建前的生产宿主分别通过 Main / Popup 13 场景 / 96 断言和 5 个负对照、Multi 失败生命周期 12 场景 / 66 断言和 9 个负对照、原全屏生命周期 7 场景 / 21 断言、四窗口交接 10 场景 / 61 断言和 5 个负对照，以及弹窗翻页 67 断言和 10 个负对照。9 项基础回归另记；各范围不重复累加。该轮已安装 `Z7X-Browser-v1.3.6.apk` 为 144366 bytes，SHA-256 `16117f65cbc90ca18b4128b78712e9f5fcfaaccdbe6c40b5686145f7103a9dd7`；原签名证书 SHA-256 `906d1c954d7d193a083486ec8126e01b4cd8e9d9a43bcaa678b846fa5cb2e463`。已通过安装后 pull 回哈希确认实机候选身份，不声明完整生产实机通过或稳定发布；修复分支备份另见下表。

短 framework 对照的四路失败与后续驱动错误分别保留；长对照的驱动完成不表示媒体通过，初始单路前置条件失败使其不能隔离并发因素。旧 native 对照同时包含 codec、EGL 与 SurfaceTexture 消费链路，不能从一次失败认定固定并发上限。

新 framework cold-r4 在设备新启动、预检 uptime 约 53 秒后进行，120 秒长素材无循环；先 1 / 2 / 3 路播放通过，再记录四路失效。恢复单路 / 同 WebView fresh 测的是健康 view 0，重建单 WebView fresh 测的是新 view，均 PASS；不证明故障 view 2 已恢复。增强 native 随后在同次启动及 framework fresh 成功后运行，并非独立冷启动：四路只有旧 id 1 的 codec render 路径报 illegal_state / stopFailed，另三路输入、真实输出、GL 消费与心跳均推进。全部 released=true 和 fresh id 4 PASS 不覆盖停止异常。未到 EOF、seek 0；该次 video/avc 解码查询仅暴露 1 个 vendor decoder，未暴露 Google 名称，不外推其他格式或所有软件 codec。

新证据将复现范围收窄到设备原生媒体 / codec 路径；WebView、浏览器布局及短素材循环并非必要条件。不能据此断言固定硬件三路、唯一芯片故障或系统无错误，也不反向修改旧报告的前置条件及失败。

增强版 native 驱动的 32 项宿主自测 PASS、`real_io=0`；Python AST、diff 检查及 Java / APK 隔离构建通过。新版支持 `--media`、`--no-loop`，记录 EOF / seek、GL 心跳 / 独立错误及运行时 codec 清单；缺少所选显式 decoder 时单列 UNSUPPORTED，不计播放 PASS。该行为尚不能反向改写旧 Google 名称报告。冻结 QA APK 为 24967 bytes，SHA-256 `a2cb019da23ed98c8fd7537f5e4708d3eabbca50a1126e8ef0ad233dfc5bef91`；驱动 SHA-256 `fed769a82087ce86d83d70fe40582ad5d563681829c6d85629c093f4ab6d7d08`。这是临时工具身份，不是生产 APK 或实机通过证明。

2026-12-02 凌晨独立终态与备份证据如下；原始文件均保持私有，公开 SHA-256 不代表公开上传了原始报告。onDestroy 源码 / 宿主轮次晚于上述 APK，不能将其结果反写为已安装包的能力。

| 私有报告 | 已确认结果与限制 | SHA-256 |
| --- | --- | --- |
| `build/private/repair/host-on-destroy-r3.json` | 五组宿主 PASS；Main / Popup 17 场景 / 259 检查、14 个实际源码负对照；host-only、ADB 0、apk_built=false | `01b834d6658dc2d7afc53b3fe059be44d68ef7ca6409421d50b67a20cc617977` |
| `build/private/repair/compile-on-destroy-r3.json` | 独立 Java 编译 / Python AST PASS；未构建 APK、无 ADB | `c56c38ab01540d17ac3577d656ab29ab5b2166a5f7cea9b46c260c8cb0b92f03` |
| `build/device-checks/repair136-final-entry-sim-r1-four-window-result.json` | 原始 FAIL / 7 项检查；与另一 r1 调度区间可能重叠，解释为 UNKNOWN，不作产品结论 | `82bf8b0c1e0298fad68f6dedf9013dcf7c629dd82e37c3768f82a6cab692234a` |
| `build/device-checks/repair136-entry-simultaneous-r1-four-window-result.json` | 原始 FAIL / 0 项检查；同属调度污染，不据此归因入口或媒体 | `f6d37f91665d58106e9f59087ea9106f0d4f399cdedf0a2c4d001ee38a49afe0` |
| `build/private/repair/overlapping-production-r1-audit.json` | `UNKNOWN_ORCHESTRATION_CONTAMINATED`；两原始 FAIL 保留，两会话已结束 | `d4dd554fcbaa75880af10999c5e6b14f18dcabb0eaccfb328b3b5153a363486d` |
| `build/device-checks/repair136-entry-serial-r2-four-window-result.json` | 独立串行原始 FAIL / 16 项检查；释放分项通过、清理错误 0，不合为整套 PASS | `5e76c92200e06ac6162280c27c0fb2b66f2960d3f0c22b487507255a0cbe0b41` |
| `build/private/repair/production-entry-serial-r2-outcome.json` | exit 1；entry_passed=false、release_passed=true；不由总态外推唯一媒体原因 | `b3795880dc5de0fbb298cdbc350f032fcc47bd4300c2f0dfd65b56caf3c5a97f` |
| `build/device-checks/repair136-post-four-single-r1-remote-navigation-result.json` | 后续单路原始 FAIL / 0 项检查；与正式新进程单路分别记录，不改写旧末态 | `a5e37be4e1cd24f1d75eec8d7315663b96ae0191380f4bba5d8d9a926e76c220` |
| `build/device-checks/repair136-process-cold-single-r1-remote-navigation-result.json` | 正式新进程启动单路 FAIL / 0 项检查；末态 pending / error 0 / ready 1，time / decoded 为 0、buffered 0–8 秒 | `908a39d96b7551b90647090db947a8accb2bd73c97dd8c45cd9610d2682614d3` |
| `build/private/repair/resource-reclaim-force-stop-r1.json` | 原四个登记 client 在 force-stop 后清零；新单路未恢复，不作为正常释放 PASS | `f9bb61b25ae849af88a8a3fbd33c52101d54db8b6774c2e4ea976ebf40a49164` |
| `build/private/repair/resource-client-audit-r1.json` | 资源审计冻结；尾部 PID / clients=0 均属 finally 清理后观察，不代表失败瞬间 | `f30def1c96df4d577262c2c8addc2bc3dfdf4cf0f123573206110712f030ab52` |
| `build/private/repair/resource-client-audit-final-receipt.json` | 保留正式 fresh-launch FAIL 及 PID / 资源观察的时间边界；未确定唯一根因 | `194a8c0fb206586c7cc8eed52abc03eb2aa4fdc0cd78ba94fe60875185f35289` |
| `build/private/repair/git-upload-r1.json` | 修复分支 `repair/1.3.6-lifecycle-20261201` 的 `8e78920` 已推送并远端核验；不包含后续未提交修改，不是稳定 Release | `8583477afebab5c72703a52f3447d9ec555a2777bf70190443abee923e81b6cf` |
| `build/private/repair/projector-power-key-20261202-r1.json` | 00:34 POWER 后回读 Asleep / Display OFF，仅确认关屏待机 | `ff9637f5a208d214a4712b69e1c6b52f77877f61f560a80f68a39e81d6bc41b1` |
| `build/private/repair/projector-night-final-state-r1.json` | 00:36 只读查询返回 1、无状态行；不推翻此前待机，也不推断断电或重新 Awake | `7ca2ceec5f6eb596555728ed7e828198b68e440d2faa30e8b076929991e4c038` |

主检查点在 00:29 保存 137 文件源码与未提交 patch、包含修复分支的 Git bundle、旧生产 APK 和 96 份加密原始证据；独立最终增量在 00:38 加密保存 10 份正式终态 / 审计 / 电源 / 独立核验报告。两者均经源码 / ZIP CRC、逐文件 SHA 与 DPAPI 解密读回验证，主快照保持不变，收据 SHA-256 分别为 `e7f2d8309ebf00509d771e5d5e37646ca26c83bd7c68f8ce31d52caf900991ba` 和 `21012561cedaf205e31c820abc9f8263c02123053cea893e1eeffa4086eabd77`。DPAPI 恢复依赖原 Windows 用户 / 配置；原始敏感诊断、签名恢复材料与配置不公开，不能据此保证跨机器恢复。本地项目保留，无稳定 Release、删除项目或 Windows 已关机的完成收据。

2026-12-02 上午的新候选与上述旧实机结果分开：同为 1.3.6 / code 17、144366 bytes，新 APK SHA-256 为 `2d3a1130e2f2417c9dffd02566372c02ef741717656c404c4bf4c494a50b5f68`，原证书仍为 `906d1c954d7d193a083486ec8126e01b4cd8e9d9a43bcaa678b846fa5cb2e463`。Main onDestroy 和 RemoteWebView onPause / onDetachedFromWindow 的清理、super 调用与重入保护已进入该构建；宿主通过及模拟器安装身份不补成媒体 PASS。

| 今日私有报告 | 已确认结果与限制 | SHA-256 |
| --- | --- | --- |
| `build/private/repair/build-day-r1.json` | 新候选构建 exit 0；原证书 / APK CRC 通过，无测试伪件；记录四份生产源码哈希，构建收据本身不代表安装或设备验收 | `d70322cd2fc19ac39df921c16c4fd39f35d26debb5f7ecdda40b08f434e8cea9` |
| `build/private/repair/host-unified-day-r1.json` | 原 8 个 Java 主类与 6 组生命周期入口实际执行 exit 0 / PASS；host-only、ADB 0、前后源码哈希一致 | `864da574b9a5c6a5a6b676c78611c768a531b6006065121ea48086977f517906` |
| `build/private/repair/host-remote-lifecycle-20261202.json` | 六组宿主 PASS；Remote 专项 8 场景 / 423 检查、14 个实际源码负对照；原 Main 源码保持 | `55e3830fc54cc2a397abfdac060f2f0075c6066df8a4a4c3ddad65d08551884e` |
| `build/private/repair/compile-remote-lifecycle-20261202.json` | 独立 Java 编译 / Python AST PASS、17 份源、ADB 0；该专项未自行构建 APK | `f39381cfd3b88722a453a481fcf8435b56164c9a836d48b66bca2038b40fc3ed` |
| `build/private/repair/install-emulator-day-r1.json` | API 28 模拟器安装成功，pull 回与新 APK 完整哈希一致；WebView 66.0.3359.158，未使用物理设备 | `4bae1f9fb65bdedd6ae64f2d73c56b0cf29dafa60a17bdd1ce682f99c5ef5fe6` |
| `build/private/repair/remote-pid-instrumentation-r1-receipt.json` | 启动后与播放观测结束 / 失败、cleanup 前采样；18 host / 8 mock / 4 mutation 负对照及 AST / JS / diff PASS；legacy pid_after 保留并标阶段 | `0c7e837c3ecef65784bb7e1595f8d1b74268e931a949304e7827e41e990685bf` |
| `build/device-checks/repair136-day-newapk-single-r1-remote-navigation-result.json` | 新 APK 的 API 28 模拟器单路短基线 PASS / exit 0；时间和 WebKit 解码帧实际增长，非物理设备 | `ea08ec1bc8a03233c5db342bdc4e79d457866383c9aed4fd64b8aa2ee46235ed` |
| `build/private/repair/emulator-day-single-r1-outcome.json` | 单路正式 outcome 与安装新 APK 身份对应；不代表四窗、实机或长稳通过 | `019642fdda96861fb5da57cfcd73a746e2da3c35d448008590bf45c35b873430` |
| `build/private/repair/emulator-day-single-r1-review.json` | 独立只读复核 PASS_WITH_SCOPE_LIMITS；实际时间 / 解码帧、测试 PID / cleanup PID 分离及 APK / 四份源码绑定核验通过 | `a77fd0f8e891263605c7a492190ac8decccec7b2900c528b86caacaa96c5544a` |
| `build/device-checks/repair136-day-newapk-entry-r1-four-window-result.json` | 新 APK 的模拟器入口→同时四窗→正常退出→同 PID Main 恢复及回放路线 33 项 PASS；清理错误 0、未使用 fallback / 默认最终 force-stop | `40b08727a24e2014fdda17e2c541f3982e376f55a71c3a5c9ca6516d29802c2f` |
| `build/private/repair/emulator-day-entry-r1-outcome.json` | 四窗路线正式 outcome 与原报告 / 新 APK 身份对应；不继承为实机结论 | `ba307238b17cccaa56fad184db71f7ee7523c5d0a9ad540540167f0e8477730b` |
| `build/private/repair/emulator-day-entry-r1-review.json` | 独立只读复核 PASS_WITH_SCOPE_LIMITS；四路同时 mediaAdvance、入口 / 返回严格帧增量及状态恢复通过；公共窗口各路 decoded delta 未记录，codec 释放未证实 | `97e6475472ae1b84cccda2d53db0173b98c7950641f7dfb0aa428b4772dfc9f2` |
| `build/private/repair/physical-day-install-r1-outcome.json` | 新 APK 投影仪安装与 pull 回完整哈希一致；本次新启动、API 28 / WebView 66，不单由安装收据判功能通过 | `3d287b57cd8fa3fac3c60816286aca8844a2c83a8377d9a589087975f17a42ab` |
| `build/device-checks/repair136-day-newapk-physical-single-r1-remote-navigation-result.json` | 本次实机受控单路短基线 2 项 PASS / exit 0；模式恢复、cleanup_errors=[]，记录崩溃前后 0 / 0；非四窗或长稳验收 | `4b43d7004744a9a07431493095b9e8b4c24ddb9638a01eca45f39d6879b51f20` |
| `build/private/repair/day-newapk-physical-single-r1-outcome.json` | 正式单路 outcome 绑定新 APK、安装与原报告；不替代独立的实机入口 / 四窗结果 | `a26ce939d9aaa090c888aba6ee1c68dc227ae2d2eeb6abc9187fa0e23edf1a29` |
| `build/private/repair/physical-day-single-r1-review.json` | 独立只读复核 PASS_WITH_SCOPE_LIMITS；实际时间 / WebKit 解码帧增长、PID 阶段及拉回 APK / 四份源码绑定通过，不推论 codec 回收 | `d4457e7fcff2896d6b71c8a1c929d4e549229da76b5eb1a88640dfb4d1a815e7` |
| `build/device-checks/repair136-day-newapk-physical-entry-r1-four-window-result.json` | 新 APK 实机正式 FAIL / exit 1，19 条已完成检查含退出恢复项；simultaneous_video_tested=true 只表示尝试，共同推进未通过 | `d3530f9bb61e8c248c4b2959940ab164ecccdcdf4b048c7c01a8b3a13291646d` |
| `build/private/repair/day-newapk-physical-entry-r1-outcome.json` | 正式 entry outcome 绑定新 APK / 原报告，保留四路 FAIL 与正常退出恢复分项 PASS | `1860bed49bf3ea23d0ffcf9d9d506b2c322e7a2010ba349c7d74364fc9ea547f` |
| `build/private/repair/physical-day-entry-r1-review.json` | 独立只读复核：`/3` error3 / paused / frame312 不动，另三路仍 +12 帧；正常同 PID 退出恢复 / 回放通过，codec 回收未证实，非修复因果证明 | `90f2ea7c925adb544ddbb1878a297abe263f7280c7f19320036638c142373e09` |
| `build/private/repair/physical-day-entry-r1-post-resource.json` | Main 回放后的受限资源快照：1 个登记 AVC client，不证明泄漏或全部回收；logcat 返回 1、非空，系统错误结论 UNKNOWN | `8c5aac919784e7472cdeef2b438a3134c2c480ba15c203fa76b5932c0b983f3a` |

本轮构建记录的 Main 源码 SHA-256 为 `2aadd8fda692603a0677b9ff33636d5e2ff6dffa39cbca32ea4602de557bf0ff`，RemoteWebView 为 `674c8bbc1b593ab65692aa06d1d6747537166f62ac84035d737675f9a8885a35`。补强后的单路驱动 SHA-256 为 `d8119989171ff4132deee635ab7a1f627cadbece9096c7c97d6ba74b71c38423`；新 PID 字段仅适用于之后的观测，不反向填充或改写昨夜报告，也不把清理后的 PID 当作测试期 PID。

single-r1 总进度为 +0.847444 秒 / +10 WebKit 解码帧，其中继续播放区间 +0.479999 秒 / +6 帧；测试期 PID 3224，legacy pid_after=5753 属 finally 清理后。entry-r1 采用 simultaneous 分支，四路公共检查点均未暂停、静音且 mediaAdvance 分别增长 +0.622495 / +1.000454 / +0.799340 / +0.810402 秒；不是逐路模式。入口播放增长 +0.547138 秒 / +10 帧，正常原生退出后在同 PID 5753、新 Main 文档恢复原标记及 scrollY=180，回放增长 +0.658556 秒 / +11 帧；旧 Main / owned pane 报告变安静。

四路公共窗口没有保留每路 decoded-frame 增量；文档末态的帧总数不能替代该增量。原报告 `codec_release_verified=false`，原生活动退场、文档安静与同进程回放成功均不独立证明 codec 回收。上述仅限 API 28 / WebView 66 的 320×180 本地静音合成 H.264 短测，不代表投影仪、高码率、DRM、物理显示同步或长时间稳定验收；历史实机 FAIL 和 UNKNOWN 原样保留。

本次投影仪新启动环境的 physical-single-r1 受控单路短测中，一次 Center 后 playClicks=1、promise fulfilled、error 0，时间 / WebKit 解码帧从 0 / 4 增长到 0.369879 / 12，再到 0.849882 / 18；总进度 +0.849882 秒 / +14 帧，持续区间 +0.480003 秒 / +6 帧。测试期采样 PID 15497，legacy pid_after=20573 明确属于 finally cleanup；本次未要求保留进程，不能由采样相同推断采样之间从未重启。拉回 APK 独立 SHA-256 与新构建一致，四份生产源码匹配构建收据。2 项 PASS 仅证明本次受控单路基线；记录崩溃 0 / 0 与清理成功不证明 codec 释放或长稳，实机入口 / 四窗按独立正式结果记录。

physical-entry-r1 的四个页面均分别加载并在真实手势后开始播放，四个 JS 文档身份检查通过；共同四路 mediaAdvance 推进超时，正式 FAIL。`/3` 在失败快照及截图后、清理前约 1.015 秒保持 time1.766229、mediaAdvance25.766229、decoded312、paused、error3，JS tick267→272；同区间其他三路时间分别增长 0.999986 / 1.000441 / 0.999479 秒且各 +12 帧，不把局部故障写成四路全停。后续暂停 / 恢复 / 翻页 / 关闭与 pane popup 等业务检查未到达，19 条已完成检查含 finally 的正常退出 / 恢复 / 回放项。

该失败轮次入口先增长 0.543340 秒 / 10 帧；随后正常原生退出四窗、无 fallback / 默认最终 force-stop，在同 PID 20573 的唯一新 Main 文档恢复原标记和 scroll180，返回回放增长 0.536789 秒 / 10 帧，cleanup_errors=[]。这些分项不覆盖共同四路 FAIL，`codec_release_verified=false`。资源快照采于回放后，仅 1 个 AVC 登记 client 可属于当前合法回放，不证明泄漏或全部回收；logcat rc1 且非空，不能记为无系统错误。本轮 APK 和启动环境都不同于昨夜，返回成功不能因果归因两项生命周期改动，不推断固定硬件并发上限或完整稳定。

<a id="handoff-preservation-136-20261202"></a>
### 交接与历史证据保全边界

2026-12-02 的只读恢复核查对当前 `build` 与外部交接目录中的 165 份 JSON、6 份现存 ZIP 按原始字节 SHA-256 比对，包含夜间 / 上午检查点和最终增量的 DPAPI 解密、元数据哈希及 ZIP CRC 核验。19 份较早报告（`poster-compatibility-evidence.json` 与 18 份 `final-20261201-*`）均未在已扫描材料中找到同哈希副本，结论为 `HISTORICAL_EVIDENCE_RECOVERY_GAP`。该缺口早于上午文档修改；历史报告路径 / 哈希和冻结结论保留，但不能作为原始字节可恢复凭证。此结论仅限现存已扫描材料，不证明物理磁盘不可恢复，也不判断未取得的远端 / 私有归档。

脱敏逐项清单位于 `historical-evidence-recoverability-20261202.json`，SHA-256 为 `1f5f16d887c9447bd7a6d3bc8338551074fa14298920ba0bd3b2d73a0a5a8da8`。此前恢复清理收据记录四个旧备份目录已删除、历史未提交备份内容未逐项证明上传；核查时这四个路径均不存在，不以该收据反推某一报告的删除原因。

本轮上午检查点已独立读回 138 份源码、119 份加密私有证据及 Git bundle，与上述早期证据缺口分开记录，未发现本轮已保全部分丢失。上午文档变更和检查点后的新报告仍需最终增量保存。该历史恢复缺口阻止最终删除；当前工作树与签名恢复材料保留，不声明项目已清理或全部历史原始证据可恢复。

<a id="host-entry-136-20261202"></a>
### 统一宿主入口

项目内 JDK 准备好后，统一入口先执行原 8 个 Java 测试主类，再按顺序执行 Main / Popup、Multi 视频、单窗 / 四窗 handoff、Multi 失败、RemoteWebView 与 popup paging 共 6 个 Python 生命周期组；每组失败即停止。首次允许获取固定哈希的宿主依赖：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1 -Python python
```

依赖已缓存时：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1 -Offline -Python python
```

`-Python` 接受 Python 可执行文件，默认值为 `python`。新增 RemoteWebView 组的独立调用为 `python -B -X utf8 tests/test_remote_webview_lifecycle.py`。该入口不再只覆盖 Java；各组统计仍独立，不能累加为 Android 功能通过数量。今日构建 / host / 安装收据与已完成的模拟器及实机单路媒体报告分开记录，不预先记载仍待终态的媒体或物理设备范围。源码归档递归包含 `tests`，会自动纳入新测试；发布前需按实际候选集合核对 ZIP 成员、逐文件哈希和隔离性，不沿用昨夜 137 项固定数量。

<a id="fix-135-20261201"></a>
## 2026-12-01 · 1.3.5 / code 16 证据：PARTIAL_WITH_KNOWN_FAILURE

当前 `dist/Z7X-Browser-v1.3.5.apk` 为 144366 bytes，SHA-256 `8c025669b47171283b81f862d8bca868cb334bfc2cc472d69cd87c7ff7c4c4c8`。构建默认参数为 1.3.5 / versionCode 16；宿主汇总报告中的既有 APK 哈希与该值一致。以下为读取原报告并按原始文件字节计算的校验值，报告位于忽略目录；公开文档不包含私有 URL、UI 或设备日志。`D/` 表示仓库下 `build/device-checks/`。

| 报告 | 原始终态及范围 | SHA-256 |
| --- | --- | --- |
| `D/final-fix-20261201-host.json` | PASS；13 个检查组；全屏生命周期 7 场景 / 21 断言；基础数字检查 621 项及独立协议通过 | `921e31409bc55fe883dac5f8ef26dbdb58c280bd04b72e2bac1b17d466c0a0aa` |
| `D/final-fix-20261201-host-r2.json` | 最后独立 PASS；15 组；33 份生产源前后哈希一致；32 份 Python 编译检查未写 pyc | `0ec39631ebcb79d6c9e035a4c567192e844989400a4483b02b15f7f20fccc472` |
| `D/final-fix-20261201-navigation-browser-result.json` | PASS；本地 DOM fixture 31 项；`public_result=NOT_RUN` | `e6e283cc4fd6e376ed789e76e3da3f061a34bb4341f76b1f78f2b086eddfc31d` |
| `D/fullscreen-owner-135-r1-four-window-fullscreen-result.json` | 模拟器 FAIL；4 项后在 `fullscreen_owner_closes_itself` 阶段失败；返回 Main，`cleanup_errors=[]` | `f33617429935950744d83e0bc8f3d390a49469e69e8901daddd3f77ae975d146` |
| `D/fullscreen-owner-135-r2-four-window-fullscreen-result.json` | 模拟器 PASS；12 项；返回 Main，`cleanup_errors=[]`；未验证视频解码 | `d9c54bf1258576b7abb5578515cb369531283e84b1d06069bec62ba2156b156e` |
| `D/physical-fullscreen-owner-135-r1-four-window-fullscreen-result.json` | 实机 PASS；12 项；返回 Main，`cleanup_errors=[]`；未验证视频解码 | `6f787331e7a27f903877a83ee12a5ffec7d87d239e277d99a1b7cd527e52847b` |
| `D/final-fix-20261201-physical-sequential-r1-four-window-result.json` | 实机 `passed=true`；37 项；逐路模式，未测试同时播放 | `a750de64f404c7c9c8213c70abd3d87cfc622d17e3ea89082064c981ef6ec323` |
| `D/final-fix-20261201-physical-simultaneous-r1-four-window-result.json` | 实机 `passed=false`；13 项后失败；一路完整缓冲后错误 3 并暂停 | `c5817337bf60e00674f46d59108de6bc6244a6674e77e61319e6159ab370444d` |
| `D/final-fix-single-page-four-r1.json` | ERROR / RuntimeError；组件名保护，0 次播放观察；`cleanup_errors=[]` | `f13d238c1bda5dafb37d62dfe8faef4bfcee73e2ca0ac7ceeef396289765de68` |
| `D/final-fix-single-page-four-r2.json` | FAIL；4 次逐源点击观察，`all_four_advance_without_error=false`；`cleanup_errors=[]` | `64581cc0ef805a797fce795b2188f889c06997519e912d9ab537cbe087d8e791` |
| `D/final-fix-plain-webview-four-r1.json` | 临时纯 WebView QA ERROR / RuntimeError；未形成有效并发结论；`cleanup_errors=[]` | `c9807a52e5040703d48a89599b5bd775ed1716b6dd035a8d088021c28f58972d` |
| `D/final-fix-plain-webview-observation-diagnostic-r1.json` | OBSERVED；启动 / 请求观测诊断；`cleanup_errors=[]`；不计视频 PASS | `3681a20892ea1615434436496e66f6480fc44333c4e99ccba3960f1a8844a7b4` |
| `build/private/codecprobe/poster-compatibility-evidence.json` | 首轮 QA 兼容诊断：2 个 QA 进程 NPE 块；默认 poster 空 Bitmap；HTML 与原四视频断言未改 | `fd2295d54a4b377f12934f0328bb751b78229cfea81ba80e0ce79e75a34b6284` |
| `D/final-fix-plain-webview-four-r2.json` | 有效 FAIL；直接 framework WebView，`all_four_advance_without_error=false`；`cleanup_errors=[]` | `e4c27ee32ef250692b45e7dafcb3c4eba663e31d7a820189d84e06eed52307ac` |
| `D/final-fix-plain-webview-cleanup-r2.json` | QA 卸载 / 缺席读回、自有 r2 dump 缺席均 true；生产配置未改；无总 PASS 字段 | `7e4b5e1c1679530033ec8effe66c5a77d262b42ab657d60d3cd2057e83723681` |
| `D/final-fix-20261201-codec-capabilities.json` | 能力声明：普通 AVC 4 实例、secure 1 实例，均声明支持 fixture 尺寸 / 帧率；无测试 PASS 字段 | `dfe92d4527b03d0b4f20f55e8407c2954ac99727c4e532bc8713523a28f3e23d` |
| `D/final-fix-20261201-emulator-nav-remote-navigation-result.json` | FAIL / AssertionError；13 项已完成检查；`original_mode_restored=true` | `b5a4807a8cc07266dea12d57a6a44fba7d2692079fd6bdb16955adda5b8cf3dc` |
| `D/final-fix-20261201-emulator-nav-r2-remote-navigation-result.json` | 独立 PASS；22 项；未跳过光标专项，`original_mode_restored=true`；无 `cleanup_errors` 字段 | `6c9f0cbdde759ca2398748a86bf5190a9724c744f390c50052001cf4bb670cc4` |
| `D/final-fix-emulator-installed-hashes.json` | PASS；模拟器浏览器与管理器两项 `installed_matches_dist=true` | `c7f20fc6526a6e3d224f2af46e7b1facbc9821e999149e02965aaef78cb1c4ae` |
| `D/final-fix-20261201-physical-nav-r1-remote-navigation-result.json` | FAIL / AssertionError；6 项后视频 time0；原模式恢复；两项清理错误保留 | `2b3d408f35aebe52e94b1ecd990b41838aa2bd13c756a46d4ef6fd5ed5e822e4` |
| `D/final-fix-physical-installed-hashes.json` | PASS；实机浏览器与管理器两项 `installed_matches_dist=true` | `b590cce74421ac835d66099314c5ff1b278c9c3b78fcfb7d4cd509614cd1a535` |
| `D/final-fix-physical-runtime-cleanup.json` | FAIL / RuntimeError；正文 / Main 可见，图像审阅未完成；管理器周期任务匹配 0 | `e4e75a79893e2dc52c3c22bfbf2c71607d201d4f12c36f8fd694521a587b7060` |
| `D/final-fix-physical-runtime-cleanup-r2.json` | 限定 PASS；正常启动管理器后周期任务匹配 1、持久化 / 6 小时参数可见；公共页面与已知设备临时资源清理读回通过 | `99405eb20cde1c3a9678797577d0b7c4eb37ba4bfcd53633567350744af9f57d` |

首轮宿主 13 个检查组是独立范围：四窗口翻页 31 checks、全屏生命周期 7 场景 / 21 checks、弹窗导航默认值 20 checks、查找对话框 79 assertions、Google 授权 20 cases / 127 assertions、遥控导航工具 9 checks、私有订阅工具 11 checks、Java 基础 621 项及 PhoneRemoteServer 协议、滚动 321 assertions、弹窗菜单翻页 67 assertions / 10 负对照、桌面 DOM fixture 31 checks、diff 检查及 31 份 Python 源码编译检查。不同检查组的范围可能重叠，不汇总成一个 Android 功能通过数量。

最后 host-r2 独立 15 组 PASS：保留上述生产范围，导航驱动自测为 12 checks，新增媒体 fixture 自测 51 checks、全屏驱动自测 28 checks；公开 Python 编译检查为 32 份，`bytecode_written=false`。报告记录 33 份生产源及验证脚本运行前后未变，33 份生产源的报告哈希与最终读取的文件一致。首轮报告和当时的计数保留，不合并成一次连续运行。

全屏归属专项使用独立 opener / 子页及 div 全屏，验证所属子页定时关闭后恢复格子、旧页面停止上报、格子被新弹窗复用、新页面再入全屏与原生 Back，最后返回单窗口浏览器；报告明确 `video_decoding_tested=false`、`navigation_mode_changed=false`。模拟器 r1 原 FAIL 保留，r2 不覆盖它。

实机逐路和同时模式媒体均为 320×180、8 秒静音合成 H.264，170250 bytes，SHA-256 `e6628246294158f1ba2ce80f5c7f75f73fb6db9f452902fc512619e6c6f8aee4`。同时模式末态 `/3` 为 `errorCode=3`、`paused=true`、`readyState=4`、`buffered=[[0,8]]`；不能把已通过的 13 项当整套 PASS。逐路报告明确 `simultaneous_video_tested=false`。

MainActivity / RemoteWebView 单页四视频 r2 记录四次 206、每次准备响应体长度 170250 bytes；四个 play promise 均 fulfilled、缓冲均 `[0,8]`。加入第四源后原第三个 video 出现错误 3 并暂停，其他三个继续推进。它仅说明复现不依赖 MultiWindow 布局，不是纯原生 WebView 或外部浏览器对照。

随后直接 framework WebView 临时 QA 首轮 r1 在第一份 metrics 前 ERROR。仅筛选 QA 进程的诊断确认两次 `NullPointerException`，顶帧 `WebViewContentsClientAdapter.getDefaultVideoPoster:603` 对空 Bitmap 调用 `getWidth`；这是 QA 缺少默认 poster 的兼容缺陷，不能当解码结论。r2 仅补返回缓存 Bitmap 的 `WebChromeClient.getDefaultVideoPoster`，没有项目类、焦点逻辑或 JS 注入；HTML 与原四视频断言保持不变。

纯 QA 有效 r2 收到 129 份 metrics，四次逐源按钮点击完成；第四源加入后 id2 错误 3 并暂停。最终前后两次观察中 id0 的 time 均为 6.712814、id1 均为 7.291639，二者 ready2；id3 time0、ready1、promise pending、buffer `[0,6.159]`。不能套用此前 Main 对照的“全部 promise fulfilled / 全部完整缓冲 / 余三路继续”。服务器只记录四次 206、每次准备体长 170250，未记录 completed 或断连，不能据此证明完整送达。QA 卸载、包缺席和自有 dump 缺席均已读回，生产配置未变。codec 元数据仍只是声明，Range 不是已证实根因，也不能唯一归因硬件或固定三路上限。

模拟器导航 r2 独立 22 项 PASS，包含模式切换、真实进程重启后的模式持久化、网页翻页、视频全屏退出及代理面板检查，原模式已恢复；不称全程未重启，r1 原 FAIL 保留。实机完整导航 r1 为 FAIL：完成原生菜单、卡片确认、长按、地址编辑、短光标及四边 16 CSS 像素按钮共 6 项后，视频 time0 / paused=false 未推进；原 cursor 模式已恢复，reverse / UI dump 两项清理错误与随后 ADB 断联保留。

模拟器与实机安装报告均确认浏览器 144366 bytes / SHA-256 `8c025669b47171283b81f862d8bca868cb334bfc2cc472d69cd87c7ff7c4c4c8`、管理器 37267 bytes / SHA-256 `84c86a807e13387205a1f4230a6402648a056ca746946a56377b7089d0ad2416` 精确匹配 dist。运行 / 清理 r1 的公开正文与 Main 前台已见，但截图因设备 Init wrapper 前缀未通过 PNG 门禁，图像审阅未完成，管理器 stopped 且周期任务匹配 0；原 FAIL 保留。r2 只按 PNG magic 定位并去除不超过 256 字节且以 Init wrapper 开头的传输前缀，本次为 45 字节，经 PIL 解码后审图；未修改页面。

运行 / 清理 r2 正常启动管理器，未强制作业或更改订阅；匹配 1 个周期任务，PERSISTED 与 6 小时参数可见。三生产包保留、临时 QA 和已知自有设备文件缺席、forward / reverse 为 0，公开 HTTPS 正文、Main 前台和图像审阅确认，未见证书框，`cleanup_errors=[]`。`natural_six_hour_cycle_observed=false`，未证明自然 6 小时、stopped / force-stop 期间或重启后的自动调度。报告明确 `does_not_supersede_physical_navigation_failure=true`，该限定 PASS 不覆盖导航或并发视频 FAIL。

当前仍有验收阻断。验收记录冻结时，最终上传与本地项目清理未执行，后续状态以外部收据为准；本节不作为已提交、已上传、已清理或全面稳定的证明。下方所有 1.3.4 历史计数、失败、跳过和未知项保留。

<a id="physical-retest-20261201"></a>
## 2026-12-01 · 1.3.4 历史分项验收证据：PARTIAL_WITH_KNOWN_FAILURE

宿主基础数字检查共 **621 项 PASS**：UrlUtils 56、BrowserTabs 16、HomeShortcuts 44、GoogleBookmarkSync 5、BrowserStore 435、ProxyProfileStore 36、SubscriptionLink 29。PhoneRemoteServer 协议独立 PASS；私有订阅工具离线自测 11 项、遥控导航工具主机自测 9 项分别 PASS，不计入 621。下方各日期段中的历史 619 项仍对应当时运行，不追溯改写。

临时 QA 工具模拟器输入 10 项与调度快照 6 项分别 PASS。输入使用合成地址并取消，验证精确读回、错误界面拒绝及卸载；快照验证确认参数、只读字段和持久化的 6 小时周期网络任务，没有触发任务或证明实际下载成功。工具边界、哈希算法和 Android 9 目标进程重启注意事项见 [QA 工具说明](../tests/android-proxy-input/README.md)。

本轮已读回的投影仪原始报告如下；文件位于忽略目录，公开交接仅列校验值，不附设备日志或私有订阅。

| 报告 | 原始终态及范围 | SHA-256 |
| --- | --- | --- |
| `build/device-checks/final-20261201-remote-navigation-result.json` | FAIL；6 项已完成检查；原生光标截图观测超时；`original_mode_restored=true` | `9c0a0f15ffa8e2395cd6231e7d6e20ebc38ab1d0a8d2ad18d0c32c981dbc2aad` |
| `build/device-checks/final-20261201-pointer-r2-remote-navigation-result.json` | 独立光标专项 8 项 PASS；`original_mode_restored=true`；截图观测预算 5 秒 | `6337ef8be80ba0cca2e4da038676388a54ad214eea3f0dca21bbe9cb22b0eed5` |
| `build/device-checks/final-20261201-navigation-r2-remote-navigation-result.json` | 独立导航专项 15 项 PASS；`original_mode_restored=true`；浏览器崩溃记录前后 0 / 0；无 `cleanup_errors` 字段 | `cd14b6a448defd9ba51d73d41b1ee4b11d8c762b624a359b8c51cec3dd1e8c19` |
| `build/device-checks/final-20261201-installed-hashes.json` | 已安装浏览器与管理器分别匹配 `dist` 对应 APK，两项 `installed_matches_dist=true` | `119e5651892fcb19bc7bf31ba669d20063cab438fe15e6390f0dafe363345e82` |
| `build/device-checks/final-20261201-four-window-result.json` | 完整套件 FAIL（`passed=false`）；失败前 11 项检查通过；四个页面均装入，第四路媒体未推进 | `aeb6476150652d374cead75dbe21caba698bbae0a5ed17db9168f2955d2522ba` |
| `build/device-checks/final-20261201-flclash-settings.json` | 删除前历史：设置报告 PASS；当时三条均开启，间隔 360 分钟，保存后重开确认 | `77fc28e135cd77e192b172891aff3d34758be980ad1ecc07e67780dc95d2da1a` |
| `build/device-checks/final-20261201-flclash-sync.json` | 删除前历史：仅索引 1、3 年龄标签由“1 小时前”变“刚刚”，索引 2 仍“3 天前” | `00a91c3556ba1842bbd6acd8d2d3bb1a099ad76802832ba9ca35bc352b93be25` |
| `build/device-checks/final-20261201-network-probes.json` | 删除前历史：公共诊断端点 204；索引 1、3 为 HTTP 200；索引 2 VPN/TLS 及底层 Wi-Fi/DNS 探测失败 | `fee3184a83f95fb3bb055a99df2b81ef50fe3c822ecaf5ba174fd12df71990da` |
| `build/device-checks/final-20261201-manager-job.json` | 删除前历史：强制任务接受并从 active/ready 变 waiting；存在成功及错误时间变化，不能判全部成功 | `1694a6867447993cace24eaf75efdd71de4eaa2ada51c53f685dbf04fefdce56` |
| `build/device-checks/final-20261201-removed-subscription2.json` | 旧项在 FlClash 与管理器均来源精确核对后删除；另两张远程卡片保留 | `399e62cbaf12a5528d6f5c12f9ae085437696e5c8b3c4cc5e43d43cdf1452029` |
| `build/device-checks/final-20261201-retained-subscriptions.json` | 删除并新增后：三条远程来源精确、自动更新开启 / 360 分钟重开一致；FlClash 均“刚刚”；管理器手动更新 3 成功 / 0 失败 | `4a5b4dbb2152721fd6fb2c91e5e0bd7e0649c1e4b577e16873dc844eeaf4a3f3` |
| `build/device-checks/final-20261201-retained-job.json` | 独立强制任务返回 waiting；成功时间前进、错误时间未变；持久化 6 小时周期、网络类型 1 | `03e28c8be911de825a8bcdb0bde1527bba949cca9442659a65f6f06efd56826e` |
| `build/device-checks/final-20261201-retained-network.json` | 保留三源均 `http_response` / HTTP 200；公共诊断端点 204 | `5c925db9722968eee9d45f1ceb440bec027d99d580b1dbd8aad79da12ba40d12` |
| `build/device-checks/final-20261201-host-final.json` | 收尾重跑 PASS：621 数字项 + 独立协议、私有工具 11、导航自测 9、30 份 Python 无写入语法检查及 diff 检查 | `dbf6846d430df7a527ce35b0b3a729ac96cfa4678352db16dd1513eed0ec6d8a` |
| `build/device-checks/final-20261201-sequential-r1-four-window-result.json` | 独立逐路模式 FAIL（`passed=false`）；失败前 5 项检查通过；第一路媒体未推进 | `0df8b52d839260af82f414ed022a5595eb08900a931ac47929bd6f431ad5baac` |
| `build/device-checks/final-20261201-sequential-cold-r2-four-window-result.json` | 进程清理后独立冷启动逐路模式仍 FAIL（`passed=false`）；前 5 项通过后首路零进度 | `012909a69c1639a7694a90ad5502edd0b0e056b25bd6ababc56065b8c160b989` |
| `build/device-checks/final-20261201-public-browser.json` | 公开 HTTPS 示例页真实正文文本及主 agent 图像审阅确认；浏览器前台、无可见证书警告 | `cc0a258b31902fc557357e5102b5c319d7f435664cf3b2197c5c6c2948f759ab` |
| `build/device-checks/final-20261201-device-cleanup.json` | QA 卸载且包不存在、已知自有测试文件不存在、三项生产应用保留，全部确认 true | `230cbf76351ed438594d899a2e51fcb217a042b73bf2ca7791a9ceaffbc1c797` |

已安装浏览器 `Z7X-Browser-v1.3.4.apk` 的 SHA-256 为 `19cf7db979c9a032d71d766c6beaf6d12e2ddf0b0ac197f2aa8d9873b2eff0f5`；管理器 `Lantern-Proxy-TV-v1.3.1.apk` 为 `84c86a807e13387205a1f4230a6402648a056ca746946a56377b7089d0ad2416`。以上身份核对仅确认测试产物一致，不代替功能验收。导航重跑报告没有 `cleanup_errors` 字段，不能据缺失字段推定清理错误为零。

完整四窗口报告的 11 项已通过检查覆盖单页加载、父弹窗通信及返回、进入四窗口、首窗口存活，以及 `/0`、`/1`、`/3` 先后加载和播放、`/2` 独立加载。测试使用本地 320×180 静音合成 H.264；末次 `/2` 为 `mediaTime=0`、`mediaAdvance=0`、`readyState=1`、`paused=false`，同时 `/3` 已转为 `paused=true`。未形成四路同时播放 PASS，也不能凭此归因为硬件解码限制。原报告无 `result` 字段，以上 FAIL 是对 `passed=false` 的表述；后续逐路播放或其他交互补测须作为独立范围记录，不能覆盖本次失败。

独立逐路模式 `sequential-r1` 也保留 FAIL：原报告 `passed=false`，前 5 项通过后首路 `/0` 为 `mediaTime=0`、`mediaAdvance=0`、`readyState=1`、`paused=false`，未观察到媒体推进。清理浏览器进程后，独立 `sequential-cold-r2` 同样 `passed=false`，前 5 项通过后首路媒体时间及推进仍为 0、`readyState=1`、`paused=false`。冷启动复现而根因仍未定，两轮逐路及原完整套件的失败均保留，停止重复视频复跑，不归因硬件解码。

删除前四份订阅/调度报告保留各自范围：设置报告确认历史索引 1、2、3 的来源精确匹配，均开启自动更新、360 分钟，保存后重开仍一致；“我的订阅”精确对应历史索引 2。同步只观察到索引 1、3 的更新时间标签前进，索引 2 未变。网络探测要求实际 `http_response` 和 HTTP 状态；索引 2 的 VPN 路径报告 `SSLHandshakeException` 且连接关闭，底层 Wi-Fi 报告 `UnknownHostException/GaiException`，没有把 instrumentation 结束当作联网成功。HTTP 200 也不单独证明配置有效、节点可用或浏览器访问。

管理器首次任务前后均为已注册、持久化、周期 21,600,000 毫秒、网络类型 1；确认快照均有效。成功历史计数 1→2，错误计数 1→1，最新成功与错误时间均改变；YAML 数量 4→4，集合聚合哈希不变。只能记录任务被接受并结束以及这些聚合变化，不按单条归因或宣布全部成功；不公开历史时间戳及私有内容哈希。用户随后要求删除历史索引 2；此处三条是删除前历史，与后续复验分别记录。

删除及新增后的报告确认旧项在两应用均已精确核对并删除；远程保留项为历史标识 1、3、4，新增项在管理器保存且来源精确。FlClash 总卡片数为 4（含本地项），旧项不存在；三条远程项来源精确、自动更新开启且重开仍为 360 分钟，更新后各唯一卡片均显示“刚刚”，指定配置通过精确卡片选中。管理器本轮手动更新尝试 3、成功 3、失败 0。三源设备探测均为 HTTP 200、公共端点 204；不扩展为节点全可用或浏览器渲染通过。历史标识不可直接当作当前列表位置。

删除新增后的独立管理器强制作业被接受，active/ready→waiting；前后任务均持久化、周期 21,600,000 毫秒、网络类型 1，快照有效。成功时间前进、错误时间未变，历史成功计数 3→3、错误计数 1→1；YAML 数量 4→4，集合哈希未变。未清除历史错误，不据聚合统计声称逐条作业结果。未完整等待 6 小时自然触发，也未证明 FlClash 进程被终止或强停后仍可定时刷新；后台限制及恢复运行后的更新须继续按客户端实际状态检查。

公开 HTTPS 示例页报告确认浏览器前台、两项页面文本及主 agent 图像审阅为 true，可见证书警告为 false；这是该页面的渲染验证，不代表所有目标站点或真实账号。设备清理报告的 QA 卸载成功、QA 包不存在、已知测试文件不存在、生产应用保留均为 true，范围限已知自有测试文件。

本轮分项验收记录以 **PARTIAL_WITH_KNOWN_FAILURE** 收尾。原导航失败后的改动限于截图观测预算：物理设备从 0.85 秒调为 5 秒，模拟器仍为 0.85 秒；输入动作与光标/滚动断言不变，不是应用输入性能指标。原导航 FAIL、两轮逐路 FAIL 及完整四路 FAIL 均保留。源码包重打包及实际发布、下载、最终交付清理状态由外部收据另行确认；不宣称全面实机、真实账号、DRM、所有节点或长时间稳定 PASS。

<a id="popupfocus19cf-20261130"></a>
## 1.3.4 候选19cf7db9（2026-11-30）：完整证据快照

<!-- 19CF-TESTS-STATUS -->最终文档证据冻结UTC 2026-12-01T00:55:36Z：实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。r90原STOP/RUNNING与今早r91当前新boot限定PASS分别保留；本轮仅逐份记录实机原始终态，不汇总为实机整体PASS，不外推四窗口、真实账号、DRM、真实手机Wi-Fi或持续稳定。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。<!-- /19CF-TESTS-STATUS -->

| 身份/来源 | 完整SHA-256及核验 |
| --- | --- |
| 私有APK：build/qa/candidate-popupfocus-window-r1/dist/Z7X-Browser-v1.3.4.apk | <code>19cf7db979c9a032d71d766c6beaf6d12e2ddf0b0ac197f2aa8d9873b2eff0f5</code>；1.3.4 / code15，原签名 |
| 虚拟冻结前历史时点正式dist为61be | <code>61befb5d6ca40513c2b32ca19bb675ac9b3e96a1f35be49045dbf7c2bb8a0601</code>；不与私有结果混用 |
| 中间私有6d8a | <code>6d8ab0f1a270351200707b8132e34444379259bcafbc0fb4763486e0c2e0d28c</code>；结果不转记19cf |
| 构建差异收据 | <code>Q/candidate-popupfocus-window-r1/build-delta.json</code><br><code>271c05b572704c9659cabd5222d07d9578ae6afcf388a98a4916a3ef55843717</code>；相对6d8a仅WebPopupController.class变化 |
| 精确源码清单 | <code>Q/candidate-popupfocus-window-r1/source-manifest.json</code><br><code>fa67817c824be609927937fd1ed6d0816d7147166c93bb5eeeb918e74fdabe95</code>；staged app/src/main完整25文件、shared/src完整1文件均逐路径/原始字节SHA核验 |

表内路径缩写：<code>D/</code> = <code>build/device-checks/</code>，<code>Q/</code> = <code>build/qa/</code>，均相对仓库根。原始报告、绑定报告及common最外层报告分别列出，不以报告文件名中的历史61be/private7a17标签推断包身份；绑定中的完整安装哈希、前后台Main及聚焦base window已实际核验。

### 已完成原始报告与绑定

| 系统 / 任务 | 实际结果及边界 | 原始子报告 / SHA-256 | 绑定/最外层报告 / SHA-256 |
| --- | --- | --- | --- |
| 28 / navigation | 15 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-navuifresh-r2-navigation-remote-navigation-result.json</code><br><code>c36d7ef52107d5707d661adae31dda51fb289addf41731c3c1bdb0959e5bc82e</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-navuifresh-r2-navigation-private7a17-binding.json</code><br><code>290deba1b8ecf9e436426f89320891bf36ce6ac7a1a7b30f2084bfbde76821dc</code> |
| 28 / pointer | 8 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r2-pointer-remote-navigation-result.json</code><br><code>a2f35145e6add7acfab0f72434d55a041191b929f3f5a5cfc1005cd060aaee9f</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r2-pointer-private7a17-binding.json</code><br><code>cae0b95673a590e72e5d0697e9295dfb6b8c52ba48e7039132ac0c1e7150fbc8</code> |
| 28 / tabs | 8 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-tabs-tabs-result.json</code><br><code>c77ad1815cd640cf414438053d7497d573e3a5642f981b36492471a6f96dd255</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-tabs-private7a17-binding.json</code><br><code>d4c1cfcb5c8d1ff906a18e7674f756fac627e422695a2c1368b249be4da093d0</code> |
| 28 / certificate | 6 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-certificate-certificate-result.json</code><br><code>994f6c90b603f892de622e4f5fe26324e3475b010b1f4a40d865ba77c06ff643</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-certificate-private7a17-binding.json</code><br><code>ecdcd8617f03efb3f4e0eb6b2e7f3d1f2edc74429e2e33dc0118380e91a68189</code> |
| 28 / scroll-state | 5 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-scroll-state-navigation-state-result.json</code><br><code>8688813bfab28bc7e7443c080f6401eca471fc1b07c94cf417feb48aa4de2fbe</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-scroll-state-private7a17-binding.json</code><br><code>48b1f8f30e36367bcbc0e35b79fe7ede59b323ecd1363092be91c55ce0019cd4</code> |
| 28 / widgets | 24 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-widgets-widgets-result.json</code><br><code>c605a171877d1e23fae246b761efd547247f5d2d4d45c0031d0050eef3d1afb4</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-widgets-private7a17-binding.json</code><br><code>18e82c0fa4660b72d77579fd86f6c4b2df4cf831ae991ccf4edab67223283a43</code> |
| 28 / certcontext | 6 PASS | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-certcontext-certificate-context-result.json</code><br><code>af195ad49d5bcf775a422d820a36b48eb7ee96a042a82189402825e7ff54963e</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-certcontext-private7a17-binding.json</code><br><code>40be88c2edf2d37fd3f34a5ef68ca67c597c158d0cac06ec2af787d16df6d35f</code> |
| 28 / four-window | 28 PASS；320×180合成H.264 | <code>D/emulator-current61be-api28-popupfocus19cf-four-activepane-r1-four-window-four-window-result.json</code><br><code>dedad1d07f281108a3c8ca6631b9fe33bfd789385aec7965c0fd07df232f8b93</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-four-activepane-r1-four-window-private7a17-binding.json</code><br><code>bdd14b35f7bff23d763740b23fe0dd5782930fcb58721f19f780cb945fb8f85c</code> |
| 28 / common | 8 PASS / 3 SKIP | <code>D/emulator-current61be-api28-popupfocus19cf-common-shellquote-r1-common-common-features-result.json</code><br><code>32f6d3f781403c41c050e657e2ce439d209a604fbed78fe85e7d04c2a06300a0</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-common-shellquote-r1-common-private7a17-binding.json</code><br><code>26eb1e2629cc33a6da3cb1d8e38af1632a6268b15fd4349660bace40fd63d7e3</code><br>最外层 <code>Q/emulator-current61be-api28-popupfocus19cf-common-shellquote-r1-common-final-job-result.json</code><br><code>99936890857e7c6dbe0b6452b41d1846c1cb145e7a7aebb499bfd494479c5c3d</code> |
| 28 / google-config | 7 PASS；仅配置/IME | <code>D/emulator-current61be-api28-popupfocus19cf-core-r1-google-config-google-config-result.json</code><br><code>74223e37607b527fd4735ac0627fac00ccf5321aa968f09399ed0130eb2ac49e</code> | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-google-config-private7a17-binding.json</code><br><code>30efa98ecc599545bf1e23909689cf72f03106af4382b80008d92d88b9e29915</code> |
| 30 / navigation | 15 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r2-navigation-remote-navigation-result.json</code><br><code>67bf9ec1b59971aa761527966c9c3d932f559192452d988d419c2692f7b158c5</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r2-navigation-private7a17-binding.json</code><br><code>26eddaf43fd8fe85ddce1e1e987c129cc7937ff2774cc61dfa2256899ae46eab</code> |
| 30 / pointer | 8 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-pointer-remote-navigation-result.json</code><br><code>543c9cf6fbd76f6ae8cd33c609c0f31e3c2232a476812619ab04ef0a03241310</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-pointer-private7a17-binding.json</code><br><code>7514ee2599f32997001d0530fa131ae11d04dd34cfc602605a73cd3e1cf4ff7b</code> |
| 30 / tabs | 8 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-tabs-tabs-result.json</code><br><code>752213499dad85db1ab9ff8ad35c40f5a0b0941ce2991ccc32699fcf1c627ca9</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-tabs-private7a17-binding.json</code><br><code>7d5acc60338902d4b4f2d7ec582b10b32be50e2ebaba8d52c2c44d8dbc505ec9</code> |
| 30 / certificate | 6 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-certificate-certificate-result.json</code><br><code>f5728073ec6a1926cd62ee06bcdc63cf08ee274364be50dea0f26250175e6a81</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-certificate-private7a17-binding.json</code><br><code>09ca153ad0123e61b8871536087bae9ba1158006045d0ee6f05a78988f19779d</code> |
| 30 / scroll-state | 5 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-scroll-state-navigation-state-result.json</code><br><code>da9895dcb6ccab4cd02c4d971958562062b1cc8dd195de9fb66146e15062cf25</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-scroll-state-private7a17-binding.json</code><br><code>37d66d12c89595d3cd78fb3e7eba4de263968d524d6fe7238cdf6acbf860a5dc</code> |
| 30 / widgets | 24 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-widgets-widgets-result.json</code><br><code>ee8ce05d8fd8cda9e669071b5d1d4d00280e1ae3ee3be632fad3a9039476e6a9</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-widgets-private7a17-binding.json</code><br><code>64bcc3e8ef0d9b5faad9e95c9db84b60834b806a6b12a1826f0f7ee0a7fee8ab</code> |
| 30 / certcontext | 6 PASS | <code>D/emulator-current61be-api30-popupfocus19cf-core-r1-certcontext-certificate-context-result.json</code><br><code>4bbf362ea927cad2a3aa02b80419fbdba7c9ed61ae49fc767881ffd5a45313ef</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-certcontext-private7a17-binding.json</code><br><code>9efc07a716ecdbd15ddb32bef62a1b18a0ee88ab1364fd4ec021eeda1c23bb95</code> |
| 30 / four-window | 28 PASS；320×180合成H.264 | <code>D/emulator-current61be-api30-popupfocus19cf-four-activepane-r1-four-window-four-window-result.json</code><br><code>44d469c0e2e51947ca78d3bec02cabc52e431bcc9b004e3cb8ce2dd0ed9e557e</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-four-activepane-r1-four-window-private7a17-binding.json</code><br><code>c82e21cc0d27ddb46be2c37fd12e03a49981ca78d7817204b6ef95cf01c1284f</code> |
| 30 / common | 8 PASS / 3 SKIP | <code>D/emulator-current61be-api30-popupfocus19cf-common-shellquote-r1-common-common-features-result.json</code><br><code>f4f6561bdcfc043f0d6a63680a1ea721342addc4f3626c99c78b5bc94cdc8b3f</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-common-shellquote-r1-common-private7a17-binding.json</code><br><code>f5bfcba757600648ccbc5ff9b87e20d99269ef332a4ae4ef350fd10aa4bf63d2</code><br>最外层 <code>Q/emulator-current61be-api30-popupfocus19cf-common-shellquote-r1-common-final-job-result.json</code><br><code>00fa8104adec6031bf2da443ce6b51c6e0e4fc2094ff8b3961e3675f8ec31acc</code> |
| Independent offline audit | 双OS keyhold r2与API30 navigation/four/common独立核验通过，common保留3 SKIP；41输入前后哈希不变 | <code>Q/popupfocus19cf-final-offline-independent-audit-r1.json</code><br><code>9cdd0cb8b1b2a01e070c7ec1da8254d5d15f6933f205439e1ec5fca0bee37149</code> | 仅所列范围；无新运行/实机/发布验收 |
| 28 / key-hold fresh r2 | 原报告PASS；真实时序有效、原址恢复、cleanup=[]；独立逐条件/Java float32时序复核通过 | <code>Q/emulator-popupfocus19cf-api28-realhold-r2-artifacts/result.json</code><br><code>4bcf5d927a4c972d825d6b25dc6b00bb55648760e7849490da4a165853e363dd</code> | <code>Q/emulator-popupfocus19cf-api28-realhold-r2-result.json</code><br><code>6a550ed61d63dcee38a60faac9413c184167d113d86d89e3f9590bd48da1adc2</code> |
| 30 / key-hold fresh r2 | 原报告PASS；真实时序有效、原址恢复、cleanup=[]；独立逐条件/Java float32时序复核通过 | <code>Q/emulator-popupfocus19cf-api30-realhold-r2-artifacts/result.json</code><br><code>2a91997acecee9a68c2972b1689bed95568a842fcf9f3711d8cf60028aff7b0a</code> | <code>Q/emulator-popupfocus19cf-api30-realhold-r2-result.json</code><br><code>d51666b6b9b1ebdae885efa45c3102149d484d98a71e69c04370a7d7c84309e0</code> |
| 30 / Popup TV + mouse/native | 6 + 5 PASS；物理Page/菜单均1379→2036→1379，父页/Main恢复；补充专项 | <code>D/emulator-popupfocus19cf-api30-tvpopup-mn-r1-result.json</code><br><code>78de081358821491d055ddf95d803f0c68937af094797372c0677d0f555545b9</code> | 报告内精确包/Main读回；release_acceptance=false |
| Host / Popup JVM原回归 | 67 assertions PASS / 10 negatives rejected；两份不重复累加 | <code>Q/candidate-popupfocus-window-r1-tests/host-run-w3s28l6b/host-result.json</code><br><code>339f43743adcb87d0d4c125f5fd68d99b881919532b85bcdb2625be383346d7d</code> | 实际方法与scheduler doubles，不代表Android |
| Host / 可移植Popup host | 67 assertions PASS / 10 negatives rejected；两份不重复累加 | <code>Q/popupfocus-window-promotion-r1/portable-host-validation/host-run-kq9gk0oz/host-result.json</code><br><code>b935353eda2be345a411422f1d19792550d457395399fe0f1b427b67819177cc</code> | 实际方法与scheduler doubles，不代表Android |
| 30 / stock SAF download r1 | 4 PASS；完整262144 bytes、原生取消/部分字节、两个自有文件移除、原生集合为空及主页恢复；cleanup=[] | <code>D/stock-api30-popupfocus19cf-download-r1-stock-download-result.json</code><br><code>4d7bc6b83ce14893e801996fc9562b5f9ea2964408fa4800158bc50e8c5765cb</code> | <code>Q/stock-api30-popupfocus19cf-download-r1-identity-result.json</code><br><code>f6a7bd599fe150c9479191c1169add868bd7a4675e190f0f07c1c2c6a679d57a</code><br>最外层 <code>Q/stock-api30-popupfocus19cf-download-r1final-job-result.json</code><br><code>c9541b2ea36c98caf5e96223bb2b6ba60ca4302026d33ac90eacf7c855a176a1</code> |
| 30 / stock SAF bookmarks independent r2 | 5 PASS；实际SAF导入/导出/重导入；两个自有文件移除、原生集合为空、主页恢复；cleanup=[]；未触发null重观察 | <code>D/stock-api30-popupfocus19cf-nullobs-r2-bookmarks-r1-stock-bookmarks-result.json</code><br><code>b11e1c6ffe5c09f1db265358818c056e1bf361d6af72bc527e4df60368541591</code> | <code>Q/stock-api30-popupfocus19cf-nullobs-r2-bookmarks-r1-identity-result.json</code><br><code>eed6701282f41c8372aa01bd33911c59452d8559e666686dedfbea7f01aff40b</code><br>最外层 <code>Q/stock-api30-popupfocus19cf-nullobs-r2-bookmarks-r1-null-observer-result.json</code><br><code>d8cd8ca7bb923c04cda1c15bf3a8670f26a0638c6c2b3b827956df279c1a4087</code> |
| 30 / failed stock bookmarks r1 exact cleanup | PASS_EXACT_R1_INPUT_REMOVED；仅一个canonical自有输入，1次删除/0 UI输入；输入与导出均缺席，原FAIL未变 | <code>Q/owned-stock-bookmarks19cf-failed-r1-cleanup-r1.json</code><br><code>1ed54283bcf75275eaed8f3d60c75e4bd2fe498afa4789fbf702b487152b14b6</code> | 报告内前后完整19cf/Main核验；独立清理，不升级原业务FAIL |
| 30 / controls chunk4 fresh r2 | 13 PASS / 1 SKIP；outer=PRIVATE_CANDIDATE_PASS_WITH_SKIPS，6输入exact；layout/selected=true，原地址恢复无字段 | <code>D/emulator-current61be-api30-popupfocus19cf-chunk4-r2-controls-browser-controls-result.json</code><br><code>2cacaff28c13bd856112f701b8185df0e3d512ca6437e8fa42cb1ecae22aeb55</code><br>compat <code>D/emulator-current61be-api30-popupfocus19cf-chunk4-r2-controls-window-compat.json</code><br><code>56ffef87075d163fc166da2f73676aba8c3de2144f9f4c2bb6216a243083d01a</code> | <code>Q/emulator-current61be-api30-popupfocus19cf-chunk4-r2-controls-final-job-result.json</code><br><code>400831a85ad46f2838627429afd22603e25d72063c142437a385d3b4d5d99d92</code><br>事后只读身份（UTF16） <code>Q/root19cf-api30-controls-chunk4-r2-post-identity-r1.json</code><br><code>04392a65b6c1c92990e135cacc2cb6b8b9e4de8a632e92197e0b1ed98f45edd6</code> |

以上Android任务的前后安装身份均为完整19cf；绑定验收的原始check/skip计数、原报告SHA及cleanup核验不省略。common两系统的原始8 PASS / 3 SKIP与最终PRIVATE_CANDIDATE_PASS_WITH_SKIPS一致，驱动各自验证原URL连续两次精确恢复。三项原SKIP为下载保存/完成、收藏SAF导出导入（各无隔离目的地/来源）与真实网站/Google登录及进程重启后持久性。独立stock下载4 PASS及收藏r2的5 PASS不回写这些原报告。

key-hold fresh r2校验原始真实时序、短按精确2px及释放停止、长按加速/释放停止和两种确认长按；Instrumentation会重启目标进程/任务，不能称为全程未重启。前后19cf/Main、原地址恢复与cleanup=[]已读回；独立离线审校严格按原13条件与Java float32规则复核通过。API28观察长按616ms，确认1500/1500ms；API30为609ms及1501/1501ms。独立报告同时核验API30 navigation/four/common，41输入哈希前后不变，无新运行或发布/实机验收；common保留3项跳过。早期该快照保留QA包；r91不证明全部临时资源清理。

四窗口只用320×180静音合成H.264。API30 Google配置为NOT_RUN / 冻结十job套件不含google-config：api30-private7a17-public-adapter-r1.py固定SUPPORTED并要求匹配compat.JOBS；API28冻结十一job另含google-config及minimum7。API30请求在任何设备命令前即被拒绝，不能当产品FAIL，也不能计作PASS。真实Google账号/OAuth/Drive、手机实际Wi-Fi、四路高清/DRM、真实网站WebView播放及特定用户TLS根因均未由这些合成测试覆盖。

### API30 controls chunk4 fresh r2独立结果

子报告PASS，compat为CHILD_COMPLETED，外层PRIVATE_CANDIDATE_PASS_WITH_SKIPS；13 checks / 1 SKIP，前后19cf/Main及事后forward0/reverse0另有身份记录。私有chunk4 driver只替换main.edit_field，公开源文件未改但public_main_run_unmodified=false；六个输入全部exact_final=true。原报告13条checks逐项为：

- native tab manager has a readable current selection and bounded tab count
- homepage columns change through native D-pad dialogs and restore their original setting
- two QA homepage shortcuts add and read back through native UI
- shortcut name and URL edit saves and reads back
- shortcut move-up/down changes visible order and returns it
- edited shortcut opens its actual local target
- fresh phone HTML loads, rejects unauthenticated action and pairs with the native session
- paired phone address opens the fixture and Page Down actually scrolls it
- paired phone Menu/Back reach the foreground native dialog
- paired phone text targets the focused native editor
- stopping the created phone session closes its listener
- no new browser crash record during native controls checks
- generated shortcuts delete and original labels/order remain identical

唯一SKIP为existing-tab switching（one tab或non-fixture tab；保留用户页），不计通过；common原有3 SKIP也保持。phone传输是ADB forward，不代表真实手机Wi-Fi验收；本次创建/移除forward各1次，owned_forward_removed=true。new_crash_records=0仅原脚本retained计数口径，不外推持续稳定、全面无崩溃或ANR。cleanup_errors字段不存在，不能写成[]；外层summary cleanup_error_count=0、cleanup_in_progress=false，original_layout_restored与original_tab_selection_restored均true。initial_address_reopened字段不存在，原生home基线不证明原地址恢复成功；UTF16事后身份只证明19cf/Main/映射0。原API30 r1中断及其限定清理、API28 strictchar r2 FAIL均保留。API30 mode原r1/r4 FAIL保留，独立r5已核验checked TV与3 tabs保持；稳定性终检真实partial，最终恢复、正式推广和实机均待。

### controls中断后的限定清理证据

| 范围 | 实际状态及边界 | 报告 / 完整SHA-256 |
| --- | --- | --- |
| API30 canonical closure-r2及独立身份 | PASS_SCOPED_EXACT_INTERRUPTED_FIXTURE_CLEANUP；2个自有入口先核验完整URL后删除，其他标签/顺序、当前主页/tab count不变；精确reverse移除，19cf/Main和forward/reverse均0；原controls不升级PASS | <code>Q/root19cf-api30-controls-interruption-recovery-closure-r2.json</code><br><code>7dcfabdb0dcb021366d8ec382108bde3241f6d5f18ee5b8356e4b21f866519ab</code><br><code>Q/root19cf-api30-controls-post-recovery-identity-r1.json</code>（UTF16 BOM，按原字节哈希）<br><code>04392a65b6c1c92990e135cacc2cb6b8b9e4de8a632e92197e0b1ed98f45edd6</code> |
| API30 owned fixed dump独立清理 | PASS_EXACT_INTERRUPTED_RUN_UI_DUMP_REMOVED；普通非symlink/native hierarchy、字节/mtime稳定后精确删除1次及缺席核验 | <code>Q/root19cf-api30-controls-owned-fixed-dump-cleanup-r1.json</code><br><code>41ffea1b41f4f59dc5ce0e864e136cdb024ecee3707e73d509dbedc9e399d81a</code> |

固定dump时间10:45:39 UTC在中断运行10:27:50—10:57:20 UTC之内，旧closure-r1的preexisting/predates归因错误，不作为最新结论；cleanup与closure-r2保留明确correction及原始source哈希链。原recovery-r3自身仍为FAIL_STOP_NO_RETRY，后续完成事项分别记录。原中断前地址及选中标签基线已丢失，恢复为UNKNOWN；手机会话未改，all_possible_temporary_resources_removed=NOT_ESTABLISHED。不能把限定清理称为测试PASS或全部资源均已清理。

### 保留的本候选早期失败

| 系统 / 原轮次 | 原状态与独立复测关系 | 原报告 / SHA-256 |
| --- | --- | --- |
| 28 / core-r1-navigation | 原 FAIL 保留；独立新轮另列 | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-navigation-private7a17-binding.json</code><br><code>8f3f2a95d347142d2ee0e4dd7da3b48a327aa126e3b4375572c74a6c38ec5d88</code> |
| 28 / core-r1-pointer | 原 FAIL 保留；独立新轮另列 | <code>Q/emulator-current61be-api28-popupfocus19cf-core-r1-pointer-private7a17-binding.json</code><br><code>db24c5b972e77ba821ea625910963b00de58881d64b50d7d4f96d02da962278f</code> |
| 30 / core-r1-navigation | 原 FAIL 保留；独立新轮另列 | <code>Q/emulator-current61be-api30-popupfocus19cf-core-r1-navigation-private7a17-binding.json</code><br><code>c702d3160713b63a515863b0fa0e50aa119e9a6e0943a481dfc628a14b244833</code> |
| 28 / key-hold r1 | 原 FAIL（路径alias/canonical）保留 | <code>Q/emulator-popupfocus19cf-api28-realhold-r1-result.json</code><br><code>17fad7ddfb265c1528ae9ebf861f9c1c38637492304f869350f01ea78104d3a0</code> |
| 30 / key-hold r1 | 原 FAIL（路径alias/canonical）保留 | <code>Q/emulator-popupfocus19cf-api30-realhold-r1-result.json</code><br><code>9cee5b0fb37f031b4b48569c4cfa581896cce54de2e1a4498bc664f866af692e</code> |
| 30 / stock bookmarks r1 | 原 FAIL / UNKNOWN_FOREGROUND_DURING_TRANSITION；未证明原现场为显式null，独立r2另列 | <code>D/stock-api30-popupfocus19cf-bookmarks-r1-stock-bookmarks-result.json</code><br><code>77415653e67c5c49664447d1bb7cf564b4c465e53219f8538c9a764045370530</code><br>最外层 <code>Q/stock-api30-popupfocus19cf-bookmarks-r1final-job-result.json</code><br><code>fbc8f10d31bc84f085703b6ae1f0965c7003e0bd591dff1ae692985a9fcfe120</code> |
| 30 / native mode r1 | 原FAIL / CLICKABLE_ENABLED_NATIVE_TARGET_REQUIRED；mode_select_attempts=0，未切模式；后续独立恢复不升级原报告 | <code>Q/root-native-mode-popupfocus19cf-api30-r1.json</code><br><code>14c4100f81148769c8304431d2cedfc9eff8cd95c4760584757586a7b57c8eee</code> |
| 30 / native mode rowguard-r4/api30-r2 | 原FAIL / EXACT_MAIN_BASE_OR_NATIVE_DIALOG_OWNER_REQUIRED；mode_select_attempts=0，独立关闭与r5另列 | <code>Q/root-native-mode-popupfocus19cf-rowguard-r4-api30-r2.json</code><br><code>17c1ecf7e28b13107b3db9bd2a6f26356a11ff13091584944fc1c1cec341398c</code> |

API28旧navigation属读取器证据缺失，旧pointer属传输失败；API30旧navigation业务15项通过后清理FAIL，失败同秒观察到5038服务新进程，重建来源未知，未确证因果；原报告不能改写为PASS。key-hold r1的host路径alias/canonical FAIL原样保留。stock收藏r1原现场未证明为显式null；后续只读null观测只约束新轮，不重新解释该原FAIL。独立r2实际5 PASS，本次owner读取未出现null类别、未触发追加观察，不证明复现r1 null。原r1单独精确清理已PASS：1次仅删除canonical自有输入、0 UI输入，输入/未生成导出均缺席，前后19cf/Main与原FAIL哈希未变；独立清理不升级原业务结果。

### controls原始失败与未完成运行

| 原轮次 | 原状态与真实覆盖 | 报告 / 完整SHA-256 |
| --- | --- | --- |
| API28 controls chunk4 r1 | FAIL / URL exact form differs；原3条check为2前置业务+1 finally清理，不是完整controls通过，另1 existing-tab switching SKIP；原因未定。cleanup_errors字段不存在，不能写成[]；布局/标签选择/原地址恢复true，前后19cf/Main | <code>D/emulator-current61be-api28-popupfocus19cf-chunk4-r1-controls-browser-controls-result.json</code><br><code>ed8c0c69e4a187cf82b8d76972aea918795e7971d1337a38b789f64650eaeb88</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-chunk4-r1-controls-private7a17-binding.json</code><br><code>55b62f746f252a154b2ad44f989030a1ce1c0eb68b6902d7b46a48f80d06369c</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-chunk4-r1-controls-final-job-result.json</code><br><code>d7e162022681637be85ce2b325600b805747c67b3970b3791ec73ffbfe2a76ba</code> |
| API28 controls strictchar r2 | FAIL / reorder QA shortcuts / Shortcut move-down order differs；5 checks=4业务+1 finally清理，另1 existing-tab switching SKIP；6字段179次完整表单回读均精确。cleanup_errors=["restore original tab selection"]；布局/原地址恢复true、原选中标签恢复未证实。post只读19cf/Main/映射0，不升级业务结果 | <code>D/emulator-current61be-api28-popupfocus19cf-strictchar-r2-controls-browser-controls-result.json</code><br><code>9b00c2bcf0f0cc8e8db4c488b1d381d7e001825b4190ff0ca414ac2d98154f2e</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-strictchar-r2-controls-final-job-result.json</code><br><code>7a6b9843e2ef8ca79f547af0ebddc736d857d7d29c2f0a735be9d2d848aa75fb</code><br>事后只读身份 <code>Q/root19cf-api28-controls-strictchar-r2-post-identity-r1.json</code><br><code>e1ce024d5914e9d73de6ddf0392b5d973ac3531d338722dee5b897c41843b6af</code> |
| API28 controls fullvisible r3 | FAIL / read original tabs / FULLVISIBLE_EXACT_CURRENT_MAIN_WINDOW_REQUIRED；0 checks / 0 SKIP，初始地址恢复true；无cleanup_errors/布局/选择恢复字段 | <code>D/emulator-current61be-api28-popupfocus19cf-fullvisible-r3-controls-browser-controls-result.json</code><br><code>0e14fe3fe732c53f0c7b410ca55abc2e1fce1672eee439d48e6f0b0a66b28eab</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-fullvisible-r3-controls-final-job-result.json</code><br><code>3ebf31fdbbb36eb2a7ea1102ffd88e3cbc00d7aa61649bd33aef5c5ebe64a9b7</code> |
| API28 controls fullvisible r4 | FAIL / read original tabs / FULLVISIBLE_UNIQUE_TITLE_LIST_AND_PANEL_REQUIRED；0 checks / 0 SKIP，初始地址恢复true；独立结构观察不升级业务结果 | <code>D/emulator-current61be-api28-popupfocus19cf-fullvisible-r4-controls-browser-controls-result.json</code><br><code>691a88c145a326951492eb87c931408275da44d8f506bc1be35142f6e679059e</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-fullvisible-r4-controls-final-job-result.json</code><br><code>194165638f406a3b7a68760952ab94ea7a586a3f5c6da32cb6c80c40ddc5f95e</code> |
| API28 controls fullvisible r5 | FAIL / add QA shortcuts / URL第33条expected[15,33]、actual[15,32]；3 checks=2业务+1清理 / 1 SKIP；布局/标签选择/原地址恢复true；六字段未全完成，未到phone | <code>D/emulator-current61be-api28-popupfocus19cf-fullvisible-r5-controls-browser-controls-result.json</code><br><code>e81a61bb77f35b985eecdd4a4238ddaa0bc6a805e8fdaffcc79cd758f04df677</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-fullvisible-r5-controls-final-job-result.json</code><br><code>cc2261be3aa80adeb038abdd640b0d7fe5bf5326c688af980c4193710fcb760a</code> |
| API28 controls fullvisible fresh UI r6 | FAIL / edit QA shortcut / FRESH_UI_BOUNDED_DUMP_STATUS_REQUIRED；3业务checks / 1 SKIP；前五字段exact，第六URL12条后第430次dump中止；429 snapshots/430 owned dumps已清理，但原四项cleanup错误、无outer after；限定Cancel/独立回读另列 | <code>D/emulator-current61be-api28-popupfocus19cf-fullvisible-r6-controls-browser-controls-result.json</code><br><code>fad007465b8fc94ae2c44d39299e9d7f87e1903b2ae24f195f8b0b3107252f82</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-fullvisible-r6-controls-final-job-result.json</code><br><code>645e8e0379cb71bce721e58cb8cb0db392d2543ab8643ceac94acdcb41998500</code> |
| API30 controls chunk4 r1 | INTERRUPTED_NO_FINAL_RESULT_NOT_PASS；宿主消失、host log 0字节，无child/final，compat及binding仍RUNNING，终止原因UNKNOWN；其初始计数不能当实际覆盖 | <code>D/emulator-current61be-api30-popupfocus19cf-chunk4-r1-controls-window-compat.json</code><br><code>68f8320d1307be1ac89c092313da81bb78090bbb2993e351331ca39a20a53a47</code><br><code>Q/emulator-current61be-api30-popupfocus19cf-chunk4-r1-controls-private7a17-binding.json</code><br><code>b6a6ddda2d81a20ecf8634236734b95a56f3605141c21476292cd90bddc0528c</code><br><code>Q/host-popupfocus19cf-api30-controls-r1.log</code><br><code>e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855</code> |
| API30 interruption recovery-r3原报告 | FAIL_STOP_NO_RETRY / OWNED_RUN_NOT_PRESENT_IN_INTERRUPTED_DUMP原样保留；all_owned_urls_verified_before_any_delete=true，两个确认删除操作已发；后续限定收尾见独立closure-r2，不升级原r3 | <code>Q/root19cf-api30-controls-interruption-recovery-r3.json</code><br><code>569691f6c72bb057eb9c2d3ff0cc204a2c571e52017f033c1113e34a986877d3</code> |

API28 fullvisible独立r3、r4均在read original tabs阶段FAIL / 0 checks / 0 SKIP：r3为FULLVISIBLE_EXACT_CURRENT_MAIN_WINDOW_REQUIRED，私有CRLF读取修正后的r4为FULLVISIBLE_UNIQUE_TITLE_LIST_AND_PANEL_REQUIRED。独立原生结构观察区分了未压缩parentPanel与压缩树parentPanel_count=0，不把观察通过改成controls通过。r3/r4仅initial_address_reopened=true，cleanup_errors及布局/选中恢复字段缺失，不能补成[]或全面恢复。r5采用压缩结构兼容读回后仍FAIL于add QA shortcuts / shortcut form: type and read back URL：前32条URL命令整表单精确，第33条expected_lengths=[15,33]、actual_lengths=[15,32]，actual_is_expected_prefix仍均true；无重试、无保存。原3 checks为tabs/列数两项业务加finally删除入口及标签顺序检查，另1 existing-tab SKIP；布局/原选中标签/原地址恢复字段均true，cleanup_errors字段不存在。六字段未全部完成，forward create/remove均0，未到phone、无crash-after结果，根因未知，不归为产品bug或测试false fail。独立r6实际结果另列，公开源码未改，历史FAIL各自保留。

API28私有chunk4 driver只替换main.edit_field，公开源码未变但public_main_run_unmodified=false；name15字精确，URL预期38字、2chunks后回读字段长度[15,4]，exact_final=false，不能由该现象直接归因产品。原forward create/remove均0，本轮未证明手机桥接覆盖。API30退出截图是原生root浏览工具、两个自有入口及reverse52555；完整功能与原基线恢复不由该截图建立。API30独立chunk4 r2结果另列，原r1中断不改写。

API28 strictchar r2保留原业务断言及清理，只替换main.edit_field，逐ASCII字符且每次输入前后精确核验整表单；公开源文件未改，public_main_run_unmodified=false。6字段全部exact_final=true，179次exact_form_reads的fields_exact全部为true，不能将输入精确等同于后续排序业务通过。原检查顺序的前4项为tabs可读、layout更改/恢复、add两个入口、edit，第5项是finally的生成入口删除及原标签顺序一致清理；共5而非完整13项controls。原selected恢复字段不存在，cleanup_errors明确为["restore original tab selection"]；布局/原地址true不补足该缺口。forward create/remove均0，本次无phone及crash-after结果；UTF16事后身份文件仅证明19cf/Main/forward0/reverse0，不作产品归因、全面恢复或总体PASS。

### API28 r6独立结果与限定恢复进度

API28 fullvisible fresh UI r6独立FAIL于edit QA shortcut / shortcut form: type and read back URL，error=FRESH_UI_BOUNDED_DUMP_STATUS_REQUIRED。原3条checks均为业务检查：tabs可读、layout更改/恢复、两个QA入口增加并回读，另1 existing-tab SKIP；不是r5的两业务加一清理。前五字段exact_final=true，第六URL仅发送12条命令，第11条后整表单仍精确，第12条后的第430次fresh UI dump状态stdout为空而停止，未保存该编辑、未重发输入。429份fresh snapshots已返回，430个本轮自有dump均已精确清理；但读取器进入永久failed锁，原finally四项清理均报错（入口/原顺序、layout、原选中tab、原地址），不能称完整恢复。外层仅before绑定19cf，最终绑定Refusal、无after字段，独立事后身份另列。未到phone、forward create/remove均0、无crash-after结果；r6不改写r5根因UNKNOWN，也不据此归因产品bug或测试false fail。

Root已对r6精确自有未保存编辑框执行一次Cancel；原cancel-r1报告仍STOP_RECOVERY_NOT_COMPLETE，停止点为额外要求base无EditText的过严后置检查，不覆盖该报告。独立fresh readback-r2为PASS_FRESH_FORMAT_AND_OWNED_FIXTURE_BASELINE：19cf/Main/base、NATIVE_HOME、3 tabs，0输入且自有dump清理核验true。随后独立scoped清理已PASS_EXACT_TWO_ROOT_SCOPED_SHORTCUTS_REMOVED：Root显式固定nonce/port，再次以原生edit核验两个完整URL并Cancel后，仅确认删除这两个入口。与该清理前的其余四入口标签/顺序、cursor模式（索引1）、layout4及3 tabs/selected2原文内存比对保持；Main/19cf/原生主页/0映射核验通过。原r6四入口原文基线及旧URL未留存，仍为UNKNOWN，不能声称已重开原地址或完整恢复原样。r7实际独立结果及r90中断/新r91限定结果另列；实机由后续独立原始报告判定，不重放输入或重跑凑PASS。

r6私有fresh UI驱动HOST r2独立201 checks PASS，冻结r5的437项未重跑也不重复累加；最初HOST r1因fixture编码被REFUSED，保留原报告，不计设备产品回归FAIL。驱动每次只读使用独立自有路径、一次dump、精确清理，不缓存/合并或读到成功；私有差异包含main.ui、本轮UI artifact cleanup与真实元数据，非UI业务及清理AST保留。HOST通过不替代r6设备验收，原r5实际失败是否陈旧读取仍UNKNOWN。

| 独立范围 | 实际结果及边界 | 原报告 / 完整SHA-256 |
| --- | --- | --- |
| r6私有driver / HOST r2 | 201 checks PASS / 非设备验收；r5原437项未重跑 | <code>Q/candidate-popupfocus19cf-controls-freshui-r6.py</code><br><code>99b20c38111d12337444acbb63b25cfadbe7d81bf29b3ac287175e3f2323e224</code><br><code>Q/candidate-popupfocus19cf-controls-freshui-r6-offline-r2.json</code><br><code>623dc49ce297bf46232d77539669e7faa512507a70e66e1c727bae36db00022c</code> |
| r6 HOST r1原拒绝 | REFUSED / FRESH_UI_XML_PARSE_FAILED；fixture编码边界，不计产品回归FAIL | <code>Q/candidate-popupfocus19cf-controls-freshui-r6-offline-r1.json</code><br><code>5daf92bd3040a0168aecad898faed07debab4c8a58aa232df5fb136ec2934f04</code> |
| Root单次Cancel原报告 | STOP_RECOVERY_NOT_COMPLETE；精确自有未保存框，1次Cancel、额外过严后置停；不覆盖 | <code>Q/root19cf-api28-r6-cancel-owned-form-r1.json</code><br><code>5a85295c6bad3e110d5064c2a0e0b7d167a332fbd02d473c973d404179fef57e</code> |
| Root独立fresh readback-r2 | PASS_FRESH_FORMAT_AND_OWNED_FIXTURE_BASELINE；19cf/Main/base、NATIVE_HOME、3tabs、0输入；只证明限定状态 | <code>Q/root19cf-api28-r6-cancel-form-readback-r2.json</code><br><code>db25488274323474c31e656364b77e8cfd43586c3c3cbcee006d9b28837488ee</code> |
| scoped清理preflight | PASS_PREFLIGHT_CANDIDATE_ONLY_NO_DELETE；371命令/28输入，2完整URL核验Cancel、0删除/29dump全清；候选发现不补证旧r6 nonce | <code>Q/root19cf-api28-r6-owned-cleanup-r1-preflight-r1.json</code><br><code>94ca3086310e2d6292d376225dfd9be9bcd894f17c790ff623937278a0a9ae1b</code> |
| scoped清理explicit execute | PASS_EXACT_TWO_ROOT_SCOPED_SHORTCUTS_REMOVED；587命令/46输入，仅2删除确认/2读回，47dump全清、cleanup=[]；当前其余入口/模式/layout/tabs保持，旧r6基线仍UNKNOWN | <code>Q/root19cf-api28-r6-owned-cleanup-r1-execute-r1.json</code><br><code>75f6f646b403e9bdbdd1be87c911d1946fb64b2ed818a58f46a2b8e6771d2ad6</code> |
| r7私有driver / HOST | 134 checks PASS；每UI最多4次fresh只读观察、输入/业务不重试；原r6 FAIL保留，独立设备结果另列 | <code>Q/candidate-popupfocus19cf-controls-freshui-r7.py</code><br><code>6b0d506660846a2b787c71aa1bc045f58dad370aff7b2ab180090f94e45e3478</code><br><code>Q/candidate-popupfocus19cf-controls-freshui-r7-offline-r1.json</code><br><code>b9e9094a8867cc62ae45780bdca7bc88e2ded14a728ab9436a2957f8c9b78752</code> |

scoped preflight为PASS_PREFLIGHT_CANDIDATE_ONLY_NO_DELETE / COMPLETE，371条设备命令、28次输入，两个完整URL只读核验后Cancel，0删除、29个自有dump已清理、application_data_writes=NONE；这是有原生导航输入的候选发现，不是0输入。随后显式nonce/port执行清理为PASS_EXACT_TWO_ROOT_SCOPED_SHORTCUTS_REMOVED / COMPLETE，587条设备命令、46次输入，两完整URL在任何删除前再次核验，仅2次删除确认且2次删除读回，47个本轮自有dump全清、cleanup_errors=[]。未输入文本/保存/打开URL/更改映射；应用数据写入仅两个限定入口删除。其余四入口标签/顺序及当前模式/layout/tabs保持，前后19cf/Main/base/0映射、原生主页及最终对话框关闭均核验。ownership_basis为ROOT_EXPLICIT_NONCE_PORT，旧artifact并未证明r6动态nonce；原r6完整状态、历史四入口原文相等及旧URL精确重开仍UNKNOWN，限定清理不升级原controls FAIL。

r7私有驱动HOST独立134 checks PASS，每次UI读取最多4次独立fresh只读观察；仅已知暂态且本次自有dump清理证实后追加观察，不缓存/合并XML、不重发输入或重试业务。四次观察耗尽后允许原finally独立fresh观察；所有权或清理失败仍永久锁。API28/API30冻结r6业务、输入、管理/标签及非UI清理AST复核全部true；继承r6的201项HOST未重跑、不重复累加。原r6 FAIL不重新分类；本项仅HOST，r7设备独立终态另列，HOST不替代设备验收。

### API30 native mode r1原始失败（未切换）

原结果FAIL；stage=CHECK_CURSOR_THEN_SELECT_TV_ONCE、error_code=CLICKABLE_ENABLED_NATIVE_TARGET_REQUIRED，mode_select_attempts=0；仅OPEN_TABS_BEFORE、CLOSE_TABS_BEFORE、OPEN_MENU_1，停在自有root菜单。cleanup_errors=[]且failure_state_not_automatically_repaired=true，不能据此宣称恢复TV。原FAIL保留；独立限定关闭、后续r4 FAIL及r5实际恢复逐项见下表，不作产品故障归因。

### 独立原生模式恢复、结构观察及稳定性终检

| 独立范围 | 实际结果及边界 | 原报告 / 完整SHA-256 |
| --- | --- | --- |
| API30 r1自有root菜单关闭 | PASS_EXACT_OWN_ROOT_MENU_CLOSED；1次仅关闭自己的root菜单，0模式选择；不是TV恢复或原FAIL升级 | <code>Q/root19cf-api30-r1-owned-root-menu-close-r2.json</code><br><code>26e86ae51a36cc358095d53e29d27a0fcd4470d355a01182d801f23435746cc0</code> |
| API30 r4模式框限定诊断关闭 | PASS_FRESH_CURSOR_DIALOG_CLOSED；1次仅关闭确认的cursor框，0模式选择；原r4 FAIL保留 | <code>Q/root19cf-api30-r4-readonly-dialog-diagnostic-r1.json</code><br><code>775658428b67b945dde0d0f5021cf9d7647b3dbb4cca988bcbcc8eb96e759c7b</code> |
| API30 rowguard-r5/api30-r3 | PASS_NATIVE_CHECKED_TV_SURFACE_AND_TABS_PRESERVED / COMPLETE；cursor→一次TV选择→重开checked tv，3 tabs/selected2保持，cleanup=[]，自有dump移除 | <code>Q/root-native-mode-popupfocus19cf-rowguard-r5-api30-r3.json</code><br><code>12c0c7662507b19c6114823dac7f98dc1df3181c0767dd3c6575ed8928c28db2</code> |
| API28未压缩原生tabs结构观察 | PASS_NATIVE_TAB_STRUCTURE_OBSERVED_AND_OWN_DIALOG_CLOSED；只观察并关闭自有框，不计controls业务通过 | <code>Q/root19cf-api28-fullvisible-r4-tab-structure-diagnostic-r1.json</code><br><code>ca29ce1021646ed7058bdfb384fc08ac07834efb47b8a946a17012bea5e906b3</code> |
| API28压缩原生tabs结构观察 | PASS_EXACT_COMPRESSED_STRUCTURE_OBSERVED_AND_OWN_DIALOG_CLOSED；parentPanel_count=0，完整3tabs/6rows；不升级r4 FAIL | <code>Q/root19cf-api28-fullvisible-r4-compressed-structure-diagnostic-r2.json</code><br><code>967cb9a21a85236b84f338c7d7c0717f06715cf5e2b63532f737fe78038a8ac5</code> |
| API30稳定性冻结baseline与实际终检 | COVERAGE_PARTIAL_OR_UNKNOWN；18752s，crash缓冲有限快照matching各0，events部分覆盖、matching=null；不作整体稳定PASS | <code>D/virtualpopupfocus19cf-stability-api30-final-r1-stability-final.json</code><br><code>8fb394a7ba729e7c0f9b25bb062611f18154fc9a17747a205d58ac464ed803e6</code><br>冻结baseline <code>D/virtualpopupfocus19cf-stability-api30-r1-stability-baseline.json</code><br><code>fd24abf63d77096cad2b648ee58505fe1778991d1d622e3b0328723bd0f8301a</code> |

API30 native mode原r1门禁FAIL / mode_select_attempts=0保留，随后仅限定关闭其自有root菜单；rowguard-r4/api30-r2又因EXACT_MAIN_BASE_OR_NATIVE_DIALOG_OWNER_REQUIRED为FAIL，选择次数仍0。Root独立诊断仅确认cursor模式对话框并关闭1次，既不是模式切换也不升级该FAIL。独立rowguard-r5/api30-r3实际结果PASS_NATIVE_CHECKED_TV_SURFACE_AND_TABS_PRESERVED / COMPLETE：原checked cursor，经1次TV选择后重新打开原生模式框核验checked tv，3个tab、原选中索引2、标签/顺序/选择及home/address均保持；cleanup_errors=[]、自有dump已移除，前后19cf/Main/映射0。本项已实际恢复该轮原TV模式，不据此宣称所有最终设备/临时资源恢复完成。

API30稳定性终检实际为COVERAGE_PARTIAL_OR_UNKNOWN，冻结baseline与终检设备秒区间1796027957—1796046709，共18752秒（5小时12分32秒），同boot、前后19cf绑定及终检后绑定核验通过。crash缓冲原解析coverage=BOUNDED_SNAPSHOT_COVERS_REQUESTED_START，am_crash/am_anr/AndroidRuntime_Process三个matching计数各0；events仅2000行，earliest=1796040102.356晚于起点，coverage=PARTIAL_EARLIEST_RECORD_AFTER_START，matching_record_counts和observed_matching_records均为null，不得当0或整段无ANR/崩溃。终检capture_start/end各为单进程Main/base点采样，PSS 99476→98433KB；只限主包进程，不包括隔离renderer/GPU，不能证明5小时无泄漏、进程从未重启或全部历史状态恢复。33条读取、0设备输入/写入、未清日志；保持真实partial，不以重跑凑PASS。

### API28 r7与恢复中断后的独立r91证据

API28 fullvisible fresh UI r7独立13 checks PASS / 1 SKIP，外层PRIVATE_CANDIDATE_PASS_WITH_SKIPS；六输入字段exact_final均true，原layout及选中tab恢复true。cleanup_errors和initial_address_reopened两字段原schema缺失，不补成[]或原URL已重开。fresh UI为917次读取、928次独立观察、11次DUMP_EMPTY_STATUS暂态、0耗尽，928个自有dump均清理核验。每次最多4个fresh只读观察，无缓存/合并XML、无重发输入或业务动作。phone仅ADB forward；new_crash_records=0仅原脚本retained计数范围，不外推真实Wi-Fi、ANR或持续稳定。

r7原始checks：

- native tab manager has a readable current selection and bounded tab count
- homepage columns change through native D-pad dialogs and restore their original setting
- two QA homepage shortcuts add and read back through native UI
- shortcut name and URL edit saves and reads back
- shortcut move-up/down changes visible order and returns it
- edited shortcut opens its actual local target
- fresh phone HTML loads, rejects unauthenticated action and pairs with the native session
- paired phone address opens the fixture and Page Down actually scrolls it
- paired phone Menu/Back reach the foreground native dialog
- paired phone text targets the focused native editor
- stopping the created phone session closes its listener
- no new browser crash record during native controls checks
- generated shortcuts delete and original labels/order remain identical

r7原始SKIP（不计PASS）：
- existing-tab switching skipped: one tab or a non-fixture tab; user pages preserved

| 实际独立范围 | 原文状态及边界 | 原报告 / 完整SHA-256 |
| --- | --- | --- |
| API28 fresh UI r7 | 13 checks PASS / 1 SKIP；6字段exact | <code>D/emulator-current61be-api28-popupfocus19cf-fullvisible-r7-controls-browser-controls-result.json</code><br><code>6f76e176c785b98e4967c068b7867d9d39c4e844d7c8110f807767a8f2a87110</code><br><code>Q/emulator-current61be-api28-popupfocus19cf-fullvisible-r7-controls-final-job-result.json</code><br><code>d5ddc950fa424aae1a216cd29cb3b71eb9c2df309a1e01f36d5bc31a79909774</code> |
| r90原sequence / plan / helper | STOP_RESTORATION_NOT_COMPLETE / LEG_9 / TimeoutExpired | <code>Q/root19cf-restoration-sequence-r90.json</code><br><code>e6aa8402f10998ae9de854ba8427c977467ad79bbba105bcc619702f430cdccf</code><br><code>Q/root19cf-restoration-offline-plans-r90.json</code><br><code>6715de7cc0d57c951cd73906d56a6362fb8dd3fc083fcc0f4c8f4a762f2ddbd3</code><br><code>Q/root19cf-restoration-sequence-r90.py</code><br><code>dbc5538d4ff431f6d1873fbc2f36462a93838ddc7e115ae5b6555d1484e566b2</code> |
| r90旧第九段 | RUNNING / LAUNCH_EXISTING_ORIGINAL；历史中断保留 | <code>D/virtual61be-api30-restore-original-r90.json</code><br><code>2f87125554dbf36e041418d1bdc0ce5f967e4ba36133e5af677e6395e2439252</code> |
| r90历史恢复段 1 | PASS / COMPLETE；19cf7db9→6d8ab0f1；1 install / 1 Main；0映射 | <code>D/emulator-popupfocus19cf-api30-restore-r90-replace-result.json</code><br><code>211d2c87103715a9e8c0c87f97295675d1e29337b4249b4c9a2b679905bc0966</code><br><code>Q/candidate-popupfocus19cf-bridge-r1.py</code><br><code>81698b8d1ef98150f953dfb3b5c28af7032497eafe40025ed50e942efe4b9488</code> |
| r90历史恢复段 2 | PASS / COMPLETE；19cf7db9→6d8ab0f1；1 install / 1 Main；0映射 | <code>D/emulator-popupfocus19cf-api28-restore-r90-replace-result.json</code><br><code>83dbe0fa33dd70e1a63512cfaa9a806363f4c936a37725b3467fcc66b65fcd9c</code><br><code>Q/candidate-popupfocus19cf-bridge-r1.py</code><br><code>81698b8d1ef98150f953dfb3b5c28af7032497eafe40025ed50e942efe4b9488</code> |
| r90历史恢复段 3 | PASS / COMPLETE；6d8ab0f1→973ea930；1 install / 1 Main；0映射 | <code>D/emulator-final6d8a-api30-restore-r90-replace-result.json</code><br><code>695c44997fd934324b3dd9426e78545f7450b52abfdc479cddc9b2aae0cae078</code><br><code>Q/candidate-final6d8a-bridge-r1.py</code><br><code>daa05b709a0c71326e0c1df79d32031c58767c84c9bd8b9f01129a13b3159c28</code> |
| r90历史恢复段 4 | PASS / COMPLETE；6d8ab0f1→973ea930；1 install / 1 Main；0映射 | <code>D/emulator-final6d8a-api28-restore-r90-replace-result.json</code><br><code>877f2282b6d80eea19a7a26c49c99717f16c78f6ec49d27c2ef15ffe3fff704f</code><br><code>Q/candidate-final6d8a-bridge-r1.py</code><br><code>daa05b709a0c71326e0c1df79d32031c58767c84c9bd8b9f01129a13b3159c28</code> |
| r90历史恢复段 5 | PASS / COMPLETE；973ea930→7a17f555；1 install / 1 Main；0映射 | <code>D/emulator-candidate973e-api30-restore-r90-replace-result.json</code><br><code>db7f153b10592d4c508057be67726630b299ce0133a999cfcf4e79b252a0c6b1</code><br><code>Q/candidate973e-lifecycle-r1.py</code><br><code>679b0236c73a5f9b9a6dbb5fe9602c17902b68bbd0519abda195cc3501011ac0</code> |
| r90历史恢复段 6 | PASS / COMPLETE；973ea930→7a17f555；1 install / 1 Main；0映射 | <code>D/emulator-candidate973e-api28-restore-r90-replace-result.json</code><br><code>2448fcf952fa7b05e2345b439fb77dc94fc5e19456a40b8f8d7002f8c5c79d97</code><br><code>Q/candidate973e-lifecycle-r1.py</code><br><code>679b0236c73a5f9b9a6dbb5fe9602c17902b68bbd0519abda195cc3501011ac0</code> |
| r90历史恢复段 7 | PASS / COMPLETE；7a17f555→61befb5d；1 install / 1 Main；0映射 | <code>D/emulator-current61be-api30-candidate7a-restore-r90-replace-result.json</code><br><code>5dd60c59b3091768547f424241fa64e57ed6ae8268125e7963332ab94c8c6ade</code><br><code>Q/api30-combined7a-install-restore-r1.py</code><br><code>d0e29c6ab8017772c95971980b639502430a1e63620b3be2f5dffeb6fe8972e8</code> |
| r90历史恢复段 8 | PASS / COMPLETE；7a17f555→61befb5d；1 install / 1 Main；0映射 | <code>D/emulator-current61be-api28-candidate7a-restore-r90-replace-result.json</code><br><code>924f774f421526d4459fc44b5af42ae7d459a36f2049af4a54388b8f8036ecd4</code><br><code>Q/api28-combined7a-install-restore-r1.py</code><br><code>6411dbdfb2cbaf8334c607658323a0464fbfc12f3192e3d03035abe28d5674fa</code> |
| 今早新boot r91 / helper | PASS_CURRENT_ORIGINAL_AVD61BE_MAIN_VERIFIED_AFTER_R90_STOP / COMPLETE；continuous_nine_leg_pass=false | <code>D/virtual61be-api30-restore-original-r91.json</code><br><code>fc31c38d59ba4c726a1f4db9fe80528fac746d6c56e397eb12251fdd841ac0f8</code><br><code>Q/restore-original-api30-61be-r91.py</code><br><code>9df191868a08f76d5dcc309a0d7e88b0bbbdabbe64aec6e69a2b5f431e8a04aa</code> |
| Root自有5038注册恢复 | 独立1 stop / 1 start；0 AVD重启/安装/设备输入 | <code>Q/root19cf-r91-owned5038-registration-recovery-r1.json</code><br><code>eb620ebc1125aabf27d164d532e9281f30de42358d0e62bb9d3fbb7fc7419132</code> |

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

## 1.3.4 历史候选 61befb5d（2026-11-29）

当时 dist/Z7X-Browser-v1.3.4.apk SHA-256 为 61befb5d6ca40513c2b32ca19bb675ac9b3e96a1f35be49045dbf7c2bb8a0601，1.3.4 / code 15、原签名。combined61be-local-promotion.json 为 PASS；accepted61be-api28-install-r1-accepted61be-install-result.json、accepted61be-api30-install-r1-accepted61be-install-result.json 和 accepted61be-physical-install-r1-accepted61be-install-result.json 均为 PASS：三设备各一次 install -r、读回 61be，app_data_cleared=false。旧 APK 备份不等于浏览器数据备份。

- 61be 合并 111b 的 onKeyPreIme 配置焦点修复，并在 nativeAccepted=true 时结束本次翻页，不再与 DOM 补差竞争；native=false 分支继续保留原目标、导航和请求校验。f22c 私有 trace 记录原生动画接受后、nativeY=29 时 DOM correction 回报 y=447，原生随后继续至 597，支持两条滚动路径竞争归因；但带日志单页诊断本身 PASS / y 0→597，可能改变时序，不证明全部历史超调的唯一根因或正式修复通过。
- emulator-final-61befb5d-quick-r1-sequence.json 为独立 PASS：scroll-state 5、quiet 1000ms 强诊断 5、Google 配置 7 checks；各阶段前后 61be、0 清理错误，无 resume / retry 或复用旧 PASS。强诊断三个一页动作最大和稳定位移均 597 / 621≈0.961 viewport、overshoot_failure=false，仅限受控 fixture。
- final61be-api30-config-r1-binding.json 与 final61be-physical-config-r1-binding.json 各 PASS / 7 checks，前后 61be、ime_shown_before_input_checks=true、cleanup_errors=[]、original_main_activity_restored=true。仅验证可见输入法下原生遥控配置和取消，未保存凭据或验证真实 OAuth / Drive。
- 滚动宿主原 179 + 新增异步 native=true 30 = 209 assertions PASS，移除 guard 负对照 PASS、8 组导出兼容。native-owner-public-host-dom-offline-result.json 为桌面 Chromium DOM 31 checks PASS、public_result=NOT_RUN；审计 build/qa/native-owner-public-host-backup/verification.json。默认 HTTP fixture 已本地 fulfill，初次旧 example iframe 可能触网，不宣称初次零网络；这些检查不替代真实设备 / 公开网站验收。
- preime111b-physical-config-r2-binding.json 补充为 PASS / 7 checks、IME=true、cleanup_errors=[]、Main 恢复、前后 111b。原物理 r1 的测试读取器退格字符 / 可见性门禁 FAIL 保留，不相互覆盖。
- API 30 的 stock-api30-61be-bookmarks-r1-stock-bookmarks-result.json 为 PASS / 5 checks：实际 stock SAF 导入、导出 JSON、重导入 / 删除及恢复，前后 dist / 安装哈希 61be、cleanup_errors=[]、两个自有文件删除、原生集合为空、home_verified=true。final61be-api30-readonly-r1-readonly-bindings.json 只读 PASS：61be、MainActivity、聚焦 base window、reverse mappings=0；窗口观察限聚焦窗口，无本轮 crash / ANR 计数，不外推投影仪 SAF。
- emulator-final-61befb5d-all11-r1-sequence.json 为 FAIL：navigation PASS / 15 checks；pointer FAIL / 0 checks，Cannot locate actual WebView bounds，后 9 项未执行。独立脱敏现场仍可见实际 WebView，尚不能认定产品故障；原 FAIL 保留。独立 tail9-r1 同样 FAIL：配置 7、tabs 8、certificate 6、scroll-state 5、four-window 28、widgets 24 checks PASS，controls 在 add QA shortcuts / Shortcut manager did not open 为 FAIL / 2 checks / 1 skip，并有 remove generated shortcuts and verify original order 清理错误；common / certificate-context 未运行。无旧 PASS 复用，不回写原 all11 PASS，controls 恢复尚未证明。
- 物理四窗口 r3 为 INTERNAL_FOURWINDOW_ERROR / FAIL / 1 check，slot 0 仅发出并核对 23 / 24 字符、未 submit；独立 r3-cleanup 为 CLEANUP_COMPLETE、Main 恢复、无新文本 / fixture URL 提交、前后 61be。r4-diagnostic1 为 FAIL / 3 checks：首窗精确 24 字符、本地播放通过；次窗在 3 字符后 UI XML ParseError，未提交，不是产品丢字证据。r4-cleanup-exact1 报告已 CLEANUP_COMPLETE、Main 恢复、cleanup_errors=[]。r5-parse1 仅在读取失败时重采只读 XML、不重发输入，四窗各 24 / 24 字符精确且各提交一次，前 9 checks PASS；随后 FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT / FAIL，前后 61be，final_activity_kind=multi、owned_fourwindow_may_remain=true，空 cleanup_errors 不证明恢复或四路推进通过。
- 下载 r1 / owner-r2 的 SAVE 前 FAIL 保留，r1 根因未知，r2 明确唯一 focus=null。独立 r1 / r2-presave-cleanup-1 均 CLEANUP_COMPLETE，save_actions=0、download_file_deletions=0、自有文件缺席、原生空集合 / 主页核验通过、前后 61be。stock-api30-61be-download-null-r3-stock-download-result.json 已 PASS / 4 checks：完整 262144 bytes、取消部分 5210112 bytes 及精确 fixture 前缀、移除记录后文件保留、最终两个自有文件删除 / 原生空集合 / 主页恢复，cleanup_errors=[]、前后 61be。两次唯一 null 各额外只读一次、0.25s 后确认 picker，不重发操作。final61be-api30-readonly-r2-readonly-bindings.json 为只读 PASS：61be、Main / 聚焦 base window、0 reverse mappings；窗口范围有限且未采集本轮 crash / ANR，不当作物理或真实站点下载通过。
- 独立 emulator-final-61befb5d-last2-r1-sequence.json 为 PASS_WITH_SKIPS：common 8 checks / 3 skips、certificate-context 6 checks / 0 skips；两项 exit 0 / accepted=true、子报告哈希记录、无 runner 清理或恢复错误，逐阶段前后 61be。跳过不算通过，不回写原 all11 / tail9 FAIL。
- pointer viewport-r1 为 FAIL / 0 checks，2 个 owned WebView 为相同有效矩形、无 foreign / alert，原 FAIL 保留。私有 viewport-r2 改为所有 owned bounds 有效且只有一个唯一矩形，仍拒绝不同矩形 / 无效值 / foreign / alert；124 项离线检查 PASS，8 项 pointer 断言 / 输入 / 恢复不变，公开视口观测规则此后已应用，宿主检查 PASS（final61be-public-pointer-r2-applied.json），仅 main.viewport_bounds 改动且其他 AST 不变。emulator-final61be-pointer-viewport-r2-pointer-wrapper-binding.json 现已 PASS / 8 checks，前后 dist / 安装 61be、Main 前台、cleanup_errors=[]、原模式恢复；不改写原 all11 FAIL。
- 物理 r5-cleanup-exact1 已 CLEANUP_COMPLETE / Main / cleanup_errors=[]、前后 61be；原 r5 超时保留。r6-metrics1 原报告仍为 FAIL / 9 checks、FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT，前后 61be、该报告最终 multi。离线时间线见 build/qa/fourwindow-r6-metrics-timeline.json：/3 先播放，到 PANE_2_PLAY 已 paused=true、time=7.276704；后 25s 同 time / advance，但 ticks +125、指标年龄 46–110ms，其余三窗 advance +24.91–25.18s，全部同 instance / muted / readyState=4。支持持续上报下的暂停现象，不确定暂停来源或 decoder 因果；新增观测不改原断言但可能扰动时序。后续旧现场诊断及 Main 恢复另行记录，不回写原 r6 FAIL。
- 2026-11-30 实机：projector-r6-existing-diagnostic-20261130-r1.json 为 DIAGNOSTIC_COMPLETE / 非发布验收，第四路原 paused=true，单次 Play 后约 10 秒 paused=false 但 advance=0，其他三路约 +10 秒，未恢复四路推进；html_get=0，跨 r6 实例连续性未证明，已回 Main / cleanup_errors=[] / 前后 61be。projector-accepted61be-fourwindow-r7-20261130-media1-projector-fourwindow-result.json 为 FAIL / FILL_PANES_ONLY / WRONG_PANE_ADDRESS_DIALOG，5 checks 仅覆盖进入及 0/1 两窗 local/play，最终 Main / cleanup_errors=[] / 前后 61be；进入标志不等于四窗通过，未进入媒体验收。native sidecar 仅 original catch 附近 515ms，不说明四路状态。现依用户要求延期实机，后续虚拟全矩阵测试进行中，完成后再集中实机；历史本地结果不算新矩阵通过。
- controls 独立 manager-r1 子报告 PASS / 13 checks / 1 skip，cleanup_in_progress=false、无 cleanup_errors 条目、原布局及标签选择恢复=true，前后 61be / Main；外层 wrapper 因额外要求 initial_address_reopened=true 仍 FAIL，原报告保留。独立 final61be-controls-offline-supplement-r1.json 为 PASS / 13 checks / 1 skip，冻结控制流证明未捕获可恢复 URL，但初始 addresses_count 未采集，不能区分零个或多个地址。独立 emulator-final61be-controls-finalhome-r1-result.json 已只读 PASS：0 key / 1 capture、4 个默认标签及顺序哈希与复测前一致、alert=0 / synthetic=0、前后 61be / Main；不证明完整 URL 或历史 r1 基线相同，不覆盖 tail9 原 FAIL。原物理 r6 FAIL 保留；后续旧现场诊断及 r7 已结束并回 Main，四路推进仍未通过，实机现依用户要求延期，待虚拟全矩阵完成后集中测试。
- 2026-11-30 本地收尾完成：build/qa/final61be-current-host-sweep-r1.json 为 PASS，分别为 JVM 619 项及独立 Protocol、scroll 209、find 79、Google 20 cases / 127 assertions、popup 20、pointer 9 checks；fourwindow-paging-current61be-native-owner-20261129.json 为 PASS / 31 checks + 4 dispatch + 5 negative controls，仅更新过时源码断言，仍为模拟 DOM / native movement。公开 manager 只读采集补丁 ca60a5ef 已应用、无私有 hook、4 cases 宿主 PASS。API 28 readonly-r1 与既有 API 30 readonly-r2 均 PASS / reverse=0；APK 未重建、ZIP 未重新打包，旧报告文件日期保留。以上不代表实机四路通过或通用稳定。
- 本轮尚未全通过；原 all11、tail9、物理四窗口及下载 r1 FAIL 保留，后续恢复与复测另记，不记整轮通过、全面稳定或真实账号通过。候选未发布；公网、真实手机 Wi-Fi、四路高清 / DRM、用户 TLS 根因及真实 B 站 WebView 播放仍需相应证据。

以下旧候选段落中的“当前”“待测”按其测试时点理解；后续结果以本节为准。

## 历史候选 115fb9（2026-11-29）

该历史阶段 dist/Z7X-Browser-v1.3.4.apk 的 SHA-256 为 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463，仍为 1.3.4 / code 15。

- build/qa/local-fixes-promotion-install-20261129.json 为 PASS，候选已推广到 dist，并以保留数据方式覆盖安装到 emulator-5584 / API 28 与 emulator-5586 / API 30，安装后 APK 均核验为 115f，app_data_cleared=false。推广与安装通过不代表功能通过。
- 115f 的 API 28 模拟器 11 jobs 同包序列 emulator-localfixes115f-1-3-4-sequence.json 为 FAIL，在第 6 项停止：navigation 15、pointer 8、google-config 7、tabs 8、certificate 6 checks 各自 PASS；scroll-state 为 FAIL / 3 checks，慢资源完成后 y 476→1044，原 emulator-localfixes115f-1-3-4-navigation-state-result.json 保留，后 5 项未运行。不记整轮 PASS，不继承 3a 的历史设备结果。
- 独立 API 30 的 localfixes115f-api30-config-google-config-result.json 为 FAIL / 2 checks，ID right retains input focus 失败：向右键使输入焦点移至底部按钮。localfixes115f-api30-config-binding.json 核验前后均为 115f，原报告 original_main_activity_restored=true、cleanup_errors=[]；原 FAIL 保留，不以历史配置或宿主通过覆盖，不代表真实 OAuth / Drive 验收。
- 投影仪重新连接后的 projector-localfixes-preflight-r1-projector-preflight-result.json 为只读 PASS / SDK 28，当时已装浏览器为 1.3.4 / code 15、SHA-256 3c5d109e0402803975031de994e0ddcae1d28bd20b4d00b1d60c6917189c1c9f；前台为 local.z7x.adb.MainActivity 辅助界面，预检未写设备状态。随后 projector-localfixes115f-update-20261129-projector-update-result.json 为 DEVICE_STATE / ADB_COMMAND_FAILED / FAIL，install_attempts=0，该次未备份、未安装、未清数据。独立 r2 报告 projector-localfixes115f-update-20261129-r2-projector-update-result.json 为 PASS：同签名旧 APK 备份核验通过，仅一次 install -r，安装后哈希由 3c5d 读回为 115f，app_data_cleared=false。原 r1 FAIL 保留；安装不代替功能复测，候选未发布。
- projector-idle-power-20261129-r1.json 为 AC 供电防休眠设置回读 PASS，仅将 global stay_on_while_plugged_in 0→1、system screen_off_timeout 300000→2147483647，mStayOn=true；sleep_timeout=-1 未改。无输入只读观察 projector-idle-power-observation-20261129-r1.json 已实际持续 390.2 秒并为 PASS，no_input_events_sent=true，14 次采样均 awake / stay_on / powered / same_boot=true；仅限该观察区间，厂商定时关机未验证，不保证永久不会关机。

- stock-api30-115f-bookmarks-r1-stock-bookmarks-result.json 为独立 115f / API 30 的 PASS / 5 checks：原生 SAF 导入、实际导出 JSON 校验和重新导入后删除测试收藏；前后已装 APK 均为 115f，cleanup_errors=[]，测试拥有的文件删除、原生集合为空、home_verified=true。原 3a 各次 FAIL 保留，不以此覆盖，不代表投影仪 SAF 验收。

- 投影仪原生 projector-localfixes115f-config-r1-google-config-result.json 为 FAIL / 2 checks；前后绑定 115f，cleanup_errors=[]、MainActivity 已恢复。ID 左右键均留在输入框，但 ID down 未到 secret；第一次 Back 只使对话框下移，第二次才取消，输入法参与仅为待验证推测。未填入或保存凭据，非真实 OAuth / Drive 验收；7 行水平焦点候选未证明解决此纵向问题。

- 115f / API 28 独立 tail-r1：four-window PASS / 28 checks，widgets PASS / 24 checks / 0 skips；browser-controls 在 add QA shortcuts 因 Native text entry read-back differs 为 FAIL / 3 checks / 1 skip，tail 序列 FAIL。独立 remaining-r1 common PASS / 8 checks / 3 skips、certificate-context PASS / 6 checks，序列 PASS_WITH_SKIPS。报告均以 emulator-localfixes115f-tail-r1- 或 emulator-localfixes115f-remaining-r1- 开头；不改写原 full11 FAIL。
- 115f 投影仪四窗口 r1 / r2 均在 FILL_PANES_ONLY 输入驱动阶段 FAIL / 1 check，分别 PANE_ADDRESS_EXACT_MATCH_FAILED、PACED_PANE_ADDRESS_PREFIX_MISMATCH；独立 cleanup 均 CLEANUP_COMPLETE、原 Main 恢复、前后 115f，r2 未提交 fixture URL。不记实机四窗口通过；r2 cleanup 的 IME=false 仅限清理时观察。
- 115f 投影仪 projector-localfixes115f-imehidden-r1-google-config-result.json 为收起输入法后的限定 PASS / 8 checks，cleanup_errors=[]、Main 恢复；原 visible-IME FAIL 保留，不相互覆盖。
- 私有 145f 配置 emulator-horizontalfocus145f-api30-r1-google-config-result.json 为 API 30 PASS / 7 checks，安装后与测试后绑定 145f、保留数据，未推广或改生产源。私有 111b 的 preime111b-api30-config-r1-google-config-result.json 为 PASS / 7 checks、cleanup_errors=[]、Main 恢复，但 IME bool=null，不代表 visible 覆盖；物理 r1 为 FAIL / 2 checks，测试正则退格字符导致 IME 可见性门禁无法判读，后续导航未验证。两设备当次已安装 111b，dist 仍 115f；原 r1 保留，独立修正读取器 r2 待实际结果。
- 本轮离线宿主 8 套、Google auth 20 cases / 127 assertions、four-window paging 31、popup 20、find 79、scroll 179 分别 PASS。api28-115f-navigation-diagnostic-r1-navigation-state-result.json 实际 FAIL / SINGLE_PAGE_OVERSHOOT，y 0→1044、viewport 621，位移约 1.68 viewport，前后 115f、cleanup_errors=[]。同步 mock 不否定真实竞态 / 超调；私有 f22c trace 候选待测，不记修复通过。

## 上一候选 3a3167（2026-11-29）

本节“当前”按 3a 测试时点理解；历史失败与补充记录不代表 115f 同包回归。

dist/Z7X-Browser-v1.3.4.apk 当前 SHA-256 为 3a31671ceb7377991280720d86633d7ec8818a3a117029d71a525f1b5b692885，仍为 1.3.4 / code 15。相对 c91 只修改 RemoteWebView.scrollPage 和新增 1 个请求状态字段，以 DOM CSS 基线、带方向固定目标补差、协调 native fallback 与旧导航 / 请求检查防止过期回调；scrollDocumentPage 未改。

- 两个模拟器保留数据覆盖安装与哈希读回 PASS，报告 build/device-checks/scrollfix-candidate-install-20261129.json；不等于模拟器功能或 API 30 兼容性通过。
- 3a 滚动修复对应源码的宿主 619 项和独立 PhoneRemoteServer 协议 PASS，日志 build/qa/host-scrollfix-20261129.log；滚动专项宿主 179 项、查找焦点专项宿主 79 项 PASS。
- 桌面 DOM 集成 31 项 PASS，报告 build/device-checks/scroll-page-signed-dom-20261129-qa2.json，public_result=NOT_RUN；不当作公开网页或设备渲染通过。
- 新包 build/device-checks/emulator-scrollfix-1.3.4-sequence.json 最终 FAIL：前 9 个任务均 exit 0 / accepted=true，分别为导航 15、光标 8、Google 配置 7、标签恢复 8、顶层证书 6、滚动状态 5、四窗口 24、网页控件 24、首页与手机控制 13 项 PASS。controls 另有标签切换 1 项 skip，不记通过；手机控制为 ADB forward，不是实际手机 Wi-Fi。各项数量独立记录，不合并或替代另一专项。
- 原第 10 项 common 缺 --disposable-fixture-history，参数退出 2、无检查与结果报告；第 11 项 TLS context 未启动。独立 tail2 补传参数后，emulator-scrollfix-tail2-1.3.4-common-features-result.json 完成初始未登录 1 项后因 Owned dialog changed during D-pad navigation 失败，cleanup_errors=[]，尾部序列仍 FAIL，context 未启动。原序列、尾部序列和失败报告全部保留。
- common 驱动已增加已知菜单 / 查找对话框转换的严格标题等待，15 项离线 mock PASS；未知、重复、混合标题或超时仍失败。不反推历史失败的唯一根因，后续设备补测单独记录。
- 新独立尾部 build/device-checks/emulator-scrollfix-tail3-1.3.4-sequence.json 为 PASS_WITH_SKIPS，前后核对安装哈希为 3a：common 8 项 PASS / 3 skip，TLS context 6 项 PASS / 0 skip，两 job 均 exit 0 / accepted=true，runner 摘要 cleanup_error_count=0、error_present=false。common 原报告 cleanup_errors=[]；context 原报告无此字段，普通浏览退出恢复由第 6 项验证。原 11 任务 FAIL 与 tail2 FAIL 不覆盖、不改写。
- tail3 common 仅受控 HTTP DOM 查找 / HttpOnly 会话，不含其跳过的下载保存、书签 SAF 及真实账号 / 重启会话；context 覆盖自签图片 / 脚本、原生弹窗、四窗口及普通浏览恢复，未独立隔离过期证书或定位用户原站故障。
- 同包滚动边界补充 build/device-checks/emulator-scrollfix-boundaries-1-3-4-r2-page-scroll-boundary-result.json 为 26 项 PASS、cleanup_errors=[]，覆盖非零起点、长短页边界、无需滚动页面、快速反向后稳定和立即导航后的旧回调隔离；快速批次最后方向为 NOT_ASSERTED，不声称每个输入事件的方向均得到确认。
- SAF provider 原失败保留：f8a19 私有 helper 已安装，浏览器前后核对 3a；前台观察已修为全量 window dump。isolated-api30-iconfix-3a31671-isolated-download-result.json 仅空集合基线 1 项后因自定义 QA root 未出现而 FAIL，完整 / 取消下载与书签均未通过。取消 picker 后，isolated-api30-iconfix-3a-5a1d-cleanup-saf-maintenance-cleanup-result.json 为 CLEANUP_COMPLETE、cleanup_verified=true、saf_workflow_verified=false；不能把清理记为流程 PASS。
- stock Downloads r1 为 CLICK_NOT_AVAILABLE，r2 在 SAF_WAIT_DOWNLOADS_TOOLBAR 为 STOCK_DOWNLOADS_TOOLBAR_NOT_STABLE，均在 SAVE 前 FAIL。两份独立 cleanup.json 均 CLEANUP_COMPLETE：精确文件缺席、原生收藏 / 下载为空、主页验证通过，原 FAIL 保留。r3 的 stock-api30-3a-download-r3-stock-download-result.json 为 PASS / 4 checks：完整 262144 bytes、取消后部分 5308416 bytes，完整字节 / 精确前缀及原生记录核对、移除记录后文件保留、最终仅精确清理两个自有文件、原生空集合 / 主页恢复，cleanup_errors=[]，前后安装哈希绑定 3a。该限定流程不覆盖自定义 provider 或真实网站下载。
- stock 收藏 r1 在 CREATE_EXCLUSIVE_OWNED_INPUT / SHELL_NOCLOBBER_NOT_PROVEN 拒绝，零创建、零收藏写入；r2 已独占创建并读回自有输入 JSON，后在 BROWSER_TOOLS_SELECT_KNOWN_ACTION / EXPECTED_OWNED_UI_TIMEOUT FAIL，尚未导入或写入收藏；stock-api30-3a-bookmarks-r2-cleanup.json 已为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页均已核验，原 FAIL 保留。私有驱动新增多列 noclobber 解析及上下边缘 2px 行滚动后充分可见才能点击，当前 16 组离线 host-only mock PASS、0 设备命令 / 0 网络请求；stock-api30-3a-bookmarks-r3-stock-bookmarks-result.json 为 FAIL / 1 check，输入独占创建与字节读回后在 BROWSER_TOOLS_SELECT_KNOWN_ACTION / BOOKMARK_KNOWN_ITEM_NOT_FULLY_VISIBLE 停止，原报告保留 failure_state_not_automatically_repaired=true。后续 stock-api30-3a-bookmarks-r3-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页四项均已核验，dist / 安装哈希前后绑定 3a；原 r3 FAIL 保留，收藏往返仍未完成，清理不作功能通过。
- stock 收藏 r4 的 stock-api30-3a-bookmarks-r4-stock-bookmarks-result.json 为 FAIL / 1 check，输入独占创建与字节读回后已到达 SAF_SELECT_EXACT_OWNED_JSON，因 CLICK_NOT_AVAILABLE 停止；独立 stock-api30-3a-bookmarks-r4-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页均已核验，dist / 安装哈希前后绑定 3a。原 r4 FAIL 保留，恢复不记为收藏往返通过。
- stock 收藏 r5 的 stock-api30-3a-bookmarks-r5-stock-bookmarks-result.json 为 FAIL / 1 check，阶段 SAF_SELECT_EXACT_OWNED_JSON、错误 IMPORT_BROWSER_RETURN_TIMEOUT，不仅据返回超时推断未导入或未写收藏。后续 stock-api30-3a-bookmarks-r5-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合及主页均已核验，dist / 安装哈希前后绑定 3a；原 r5 FAIL 保留，不记收藏往返通过。
- API 30 手机版 B 站 r2 普通启动报告为 OBSERVED_STABLE_NOT_PLAYBACK_PASS：15.08 秒前台稳定、地址核对、无新增 native / Java 崩溃，原移动设置与主页已恢复；media_playback=NOT_PROVEN，报告仍待目视渲染复核登记。桌面 r2 报告 FAIL，原因 UI_UNAVAILABLE_NO_RAW_OUTPUT 且原轮恢复失败；观察时新增崩溃为 0，不据此声称崩溃。独立 RESTORE_ONLY 报告恢复验证成功、pending=[]，原桌面及 observations-r2 序列 FAIL 保留。三份详情见 QA.md，不作为真实播放或 API 30 全面兼容通过。
- 本轮 FlClash 仅准备 / 只读门禁诊断，三份 prepare-flclash-profiles-3a 均 REFUSED，profile_actions_activated=0；未完成本轮订阅 CRUD、VPN / 节点验证或原卡集合 / 选中项的完整回读。部分准备发过 MENU，不描述为零输入；不把 57b5 历史成功移植到当前 3a。
- Google 修订 8c6318757714afcb7307bf9c8b09eafdd1b02da639fb30973832b04584cb11cb 仅为私有 staged 构建，只有 GoogleSyncActivity.class / classes.dex 相对 3a 变化，其余应用 class 相同，当前 dist 未推广。Google 宿主专项 20 个用例 / 127 个断言重跑 PASS，单独于原 619 项计数，不能代替配置 UI 设备复测、真实 OAuth 或 Drive 同步。公开源码扫描 112 文件 findings=[]、diff check PASS，仅为交付检查。
- 推广前的最终修订候选 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463 曾仅私有 staged，当时 dist 仍为 3a，并非 8c 已推广。三处源码 / class 变化为 GoogleSyncActivity（401）、MultiWindowActivity（重复分页）、WebPopupController（弹窗默认策略），payload 仅 classes.dex，其余应用 class 相同。新增独立宿主专项 PASS：四窗口 31+4、popup 20、Google 20 用例 / 127 断言、配置 focus 17 fixtures / 51 断言；基础 619 数值断言、独立 PhoneRemoteServer protocol、DOM 31 分别记录，不合并计数。后续推广 / 安装已通过，同包 11 jobs 已停止为 FAIL，见上方 115f 当前阶段，不继承 3a 设备通过。
- 新独占宿主直连状态探测为 2026-11-29 08:08:59 UTC（北京时间 16:08:59），源 1 HTTP 200、源 2 HTTP 404；仅当次状态，不公开地址或正文，不代表实际导入、CRUD、VPN 或节点连通。历史响应保留。 此处 2026-11-29 08:08:59 UTC 的结果来自主机直连诊断请求，显式设置 User-Agent 为 FlClash/v0.9.4；它仅记录该诊断请求的 HTTP 状态，不能证明官方 FlClash 客户端发送了相同请求头或发起了这些请求。

真实 OAuth / Drive、手机 Wi-Fi、四路高清 / DRM、用户网站 TLS 归因、SAF 收藏往返、本轮订阅 CRUD / VPN、B 站 WebView 播放与投影仪仍待验收；115f 已安装两台模拟器，但不能继承 3a 同包功能通过。API 30 / WebView 83 仅有上述限定下载通过、观察与失败，不能移植另一模拟器的结果。

补充专项须独立执行，不包含在原宿主 619 项中，也不声称由 test.ps1 自动覆盖。滚动专项调用实际 Java 方法共 179 项，查找焦点专项 79 项，遥控驱动离线自检 9 项；分别运行：

~~~powershell
python -X utf8 scripts/scroll-page-host-test.py
python -X utf8 scripts/find-dialog-host-test.py
python -X utf8 scripts/remote-navigation-smoke.py --host-self-test
~~~

## 上一候选 c91（2026-11-29）

本节“当前”按 c91 测试时点理解，不代表 3a3167。原失败与独立补充报告分列，不把后续通过反推为原失败由误选引起。

dist/Z7X-Browser-v1.3.4.apk 当前 SHA-256 为 c91ccc56cb4a84e643b11fe127152709a702eb227874e44a8566641bd4ba1617，仍为 1.3.4 / code 15。相对 57b5 仅修改网页查找框焦点路由及局部 48dp 按钮；未整体验收、未安装本轮投影仪、未发布。

- 当前源码宿主 619 项及独立 PhoneRemoteServer 协议 PASS，日志 build/qa/host-findfix-20261129.log；查找焦点专项宿主 79 项 PASS。
- Android 9 模拟器 common 8 项 PASS，报告 build/device-checks/emulator-findfix-1.3.4-common-features-result.json，cleanup_errors=[]。覆盖真实 DOM 查找计数、前后项、无匹配、关闭重开，及受控 HttpOnly 会话导航 / 刷新保留与退出失效；不代表真实账号登录或重启后会话。
- TLS context 6 项 PASS，报告 build/device-checks/emulator-findfix-1.3.4-certificate-context-result.json。自签图片、脚本、弹窗及四窗口拒绝后保持父页 / 其余窗口可用并恢复普通浏览；退出和恢复由第 6 项确认。此报告无 cleanup_errors 字段，不声称存在该字段；未独立隔离过期错误，也不定位原公网证书问题。
- 当前九任务报告 build/device-checks/emulator-findfix-1.3.4-sequence.json 最终 FAIL。Google 配置 7、标签页 8、顶层证书 6、导航 15 项均 exit 0 / accepted=true；pointer 退出 1，后续 scroll-state、four-window、widgets、controls 四任务未启动。Google 仅配置 UI / 取消，未授权或调用 Drive。
- pointer 原报告 build/device-checks/emulator-findfix-pointer-1.3.4-remote-navigation-result.json 保留 5 项已完成检查，随后菜单 Page Down 在播放中断言失败：实际 y=150，未达到最低滚动增量 248.4；整体为 FAIL，不能记为光标 8 项通过。原模式最终恢复，恢复共尝试 2 次；未重试整轮或覆盖原失败证据。
- 独立 observed 驱动报告 build/device-checks/emulator-findfix-pointer-observed-1.3.4-remote-navigation-result.json 为 8 项 PASS、原模式恢复、无清理错误；原 FAIL 保留，后续成功不证明原轮误选。
- 独立 tail 的 build/device-checks/emulator-findfix-tail-1.3.4-navigation-state-result.json 为滚动状态 5 项 PASS。四窗口 24 项功能检查完成后，ADB daemon 断线导致 reverse 与 UI dump 清理 2 项失败，emulator-findfix-tail-1.3.4-four-window-result.json 的 passed=false，tail 序列 FAIL；widgets / controls 未启动。
- 下载取消 / 完成与书签 SAF 导入导出尚未完成：首次驱动失败，预检无法显示隔离提供器根目录。API 30 / WebView 83 已建立，尚无新环境兼容性通过结论。

上一候选的完整九任务、真实订阅 CRUD / VPN、源 2 当次 HTTP 404 与 B 站 WebView 失败记录如下保留，不能作为 c91 同包证据。真实 Google OAuth / Drive、手机 Wi-Fi、四路高清、用户原网站 TLS 根因、SAF 文件流程及 B 站 WebView 播放均尚未证明，缺口简表见 QA.md。本轮继续本地测试，投影仪复测另行进行。

## 上一候选 57b5 的执行记录（2026-11-28—29；不代表 c91 复测）

本节“当前源码”“当前候选”“最新候选”均按当时 57b5 测试时点理解；原报告名保留，历史通过结果不移植到 c91。

最新候选 `dist/Z7X-Browser-v1.3.4.apk` SHA-256 为 `57b5e0e712a1cf7797e6df8b92893e69eae55167fd8d1751f2af3b7682a8b8bb`，已覆盖安装模拟器；同包 Google 配置 7 项、标签页 8 项、证书拒绝 / 恢复 6 项、导航 15 项、光标 8 项、滚动状态 5 项、四窗口 24 项、网页控件 24 项、常用控制分段 7+6 项、默认封面 4 项及真实按住测试 PASS。`emulator-complete-1.3.4-sequence.json` 的 9 个任务均退出 0、序列结果 PASS，controls 保留分段恢复记录；尚未安装投影仪，不是账号、真实网络或实机整体验收。当前源码 `scripts/test.ps1 -Offline` 的 619 项及 PhoneRemoteServer 协议 PASS，日志为 `build/qa/host-google-final-tests.log`；桌面 DOM / Java / JavaScript 桥接 31 项 PASS，报告为 `build/device-checks/navigation-google-final.json`。宿主与桌面结果不代替设备测试。

当前源码在 fresh 桌面 Chrome 的公开 B 站视频观察到播放时间 4.097→4.892 秒，播放期间滚动 468→2022；桌面版与手机版 B 站首页均 HTTP 200，焦点可达视频卡片。报告同为 `navigation-google-final.json`。这是桌面 Chrome 中的页面与导航检查，不是模拟器或投影仪 WebView 的播放、账号或 DRM 验收。

当前 57b5 候选的 `emulator-complete-1.3.4-google-config-result.json` 为 7 项 PASS、无清理错误。通过真实菜单进入配置，验证输入框和按钮上下焦点可达、左右键保留编辑光标、Back 取消且返回主 Activity；没有保存凭据、发起授权或云端请求。测试检出并覆盖 `GoogleSyncActivity.configure` 单行输入吞下方向键的修复；真实 OAuth / Drive 仍待用户配置后验证。

当前 57b5 候选的 `emulator-complete-1.3.4-certificate-result.json` 为 6 项 PASS、无清理错误。确认模拟器使用系统网络、无 VPN / 全局代理后，以自有 localhost TLS fixture 验证主 WebView 顶层拒绝自签及“过期且自签”证书，服务器未收到 HTTP 请求，提示含主机 / 原因 / 设备时间且只有确认按钮，无绕过入口；关闭提示后普通 HTTP 浏览恢复。未安装 CA、放宽校验或改动网络 / 时间设置。过期类别未与自签隔离，不能据此推断用户原网站证书问题已解决；四窗口、弹窗及 TLS 子资源仅静态核对取消处理，未做本轮设备回归。

当前 57b5 导航 15 项、光标 8 项分别记录于 `emulator-complete-nav-1.3.4-remote-navigation-result.json` 与 `emulator-complete-pointer-1.3.4-remote-navigation-result.json`，含三模式切换及进程重启后的模式保留、实际视频全屏退出滚动、2px 精移、四边 16 CSS px 按钮点击、播放中边缘及嵌套滚动。滚动状态 5 项报告为 `emulator-complete-1.3.4-navigation-state-result.json`，覆盖新文档、fragment、302 fragment、慢资源前滚动及加载中 Back。VPN 面板状态匹配检查不代表真实代理连通。

当前 57b5 四窗口 `emulator-complete-1.3.4-four-window-result.json` 的 `passed=true`、24 项通过：四个 320×180 静音合成 H.264 视频独立推进，暂停及恢复进度、切窗保留滚动、关闭一窗后三路继续播放、父子 `window.opener` 和返回单页通过。此报告使用 `passed` 字段，不因缺少 `result` 字段而当作失败；素材不代表四路高清、有声多路混音或 DRM 平台。

当前 57b5 网页控件 `emulator-complete-1.3.4-widgets-result.json` 为 24 项 PASS、`skipped=[]`，结束恢复 cursor。普通页、模态层、同源 iframe 与 Shadow DOM 的文本、选择和滑块控制通过；测试以页面自身状态核对 DOM、input/change，以及实际视频的播放、暂停、±10 秒跳转、静音和进度编辑。受控 fixture 通过不等于所有网站、跨域 iframe 或 DRM 控件可用。

当前 57b5 常用控制报告 `emulator-complete-1.3.4-browser-controls-result.json` 为 13 项 PASS、无清理错误，按同包分段 7+6 完成。首页段已验证布局、快捷入口增删改排与打开实际目标，恢复原布局、原标签选择与 URL 后驱动中断；原报告保存在 `emulator-complete-1.3.4-browser-controls-before-phone-scroll-fix.json`。修复列表滚动观察后，`--resume-phone` 严格核对安装 APK SHA 与前段检查及清理，保留 `resumed_from`，再验证配对、未认证拒绝、地址打开与翻页、Menu/Back、原生输入、停止 listener 及无新增崩溃；日志为 `emulator-complete-controls-phone.log`。这不是单次无中断整轮；ADB forward 不代表真实手机 Wi-Fi。脚本跳过 existing-tab switching，标签页由独立专项 8 项验证。

当前 57b5 默认封面报告 `video-poster-result.json` 为 4 项 PASS：四个未设 poster 的视频加载、JavaScript 完成、浏览器存活且无新增崩溃。不等于真实平台播放或 DRM 验收。

当前 57b5 的真实 v4 按住报告 `emulator-5584-hold-20261129-092631/result.json` 为 `passed=true`：短按精移 2px，长按实际 617ms，timing_valid / accelerated / release_stops 均为 true；中心键无重复 / 带重复两例实际持有 1501 / 1502ms，UP 后根菜单稳定 411 / 412ms，fixture 点击前后均为 0、未误入子组，BACK 清理通过。

当前 57b5 最初无 VPN 公开网页轮以 `emulator-complete-1.3.4-public-sites-visual-review.json` 记录截图目视复核并保留原始报告：B 站移动首页、example.com 文档示例页已渲染；Google 等待 8 秒仍加载，彼时未确认通过。后续 FlClash VPN 轮已目视确认 Google 首页、example.com 和 B 站移动首页及视频详情加载；移动播放按钮仅打开 App 推广层，未证明播放。未见证书对话框不等于真实登录、全部视频平台或原证书故障已解决。

当前 57b5 B 站桌面视频在普通启动与只读 instrumentation 各一次均出现 `Chrome_InProcGp` 原生 SIGSEGV；普通启动 15 秒内退出、新增崩溃 1，报告为 `emulator-bilibili-normal-launch.json`。环境为 API 28 / WebView 66 / SwiftShader；不能仅据 GPU 线程栈认定环境根因，也不能归因观察 runner。已还原移动版设置，真实播放与根因定位仍未完成，受控 fixture 通过不覆盖此失败。

前一候选 `5c6e10330ae7904018550a1d0666b2f1163e33e2122b2078d00adf788448a439` 实际通过常用控制 13、导航 15、光标 8、滚动状态 5、四窗口 24、网页控件 24、默认封面 4 项及 hold v4；常用控制基线全部恢复且无 cleanup error，但跳过的 tab switching 不算通过。更早 e02f 候选及其 `emulator-final-1.3.4-widgets-result.json` 也仅作前轮证据。四窗口素材为 320×180 静音合成 H.264，常用控制只用模拟器和 ADB forward，分别不代表四路高清或真实手机 Wi-Fi 验收。

前一候选 5c6e 的 hold v4 严格通过报告为 `emulator-5584-hold-20261129-010420/result.json`：方向键时序有效、28 次采样，2px 精移、松开停止及加速通过；中心键实际持有 1502 / 1500ms，UP 后根菜单稳定 414 / 410ms，无误点击或误入子组，BACK 清理通过。中间构建 4666 的滚动状态 5 项和 hold v4 也通过，均不当最新候选结果。v3 旧 Accessibility root 误判属于驱动诊断。

前轮额外导航 observed 复测在 7 项后因 UI dump 非零退出、stderr 为空中断，cursor 首次清理恢复成功；不记整轮 PASS，不覆盖该候选诊断轮 15 项通过。驱动只读 UI 最多重试 3 次，不重放按键。标签页前两次驱动问题均已恢复；改用原生 ListView 观察定位后检出 5c6e 的真实缺陷：A 页从 1027 切回 0。中间 fb62 恢复到 2049，而基线是 1018，不能算通过。

最新候选针对标签恢复保留不可变坐标与 pending，于 commit / finish 恢复，并绑定 WebView、Tab、generation、ticket；用户输入、显式导航、首页、stash、Back、reload 取消恢复，第二次 onPageStarted 取消旧 pending，URL 匹配阻止过期恢复。另修复 `RemoteWebView.scrollPage/scrollDocumentPage` 的 `JSON.stringify` 双重编码：原生 JSONObject 解析失败可能触发后备或重试而重复翻页，现改为 JavaScript 直接返回对象。标签页驱动要求同文档及 y 稳定 1.2 秒、离开前复核不可变基线，恢复容差仍为 ±8；当前 57b5 的标签专项 8 项已通过。

当前 57b5 候选的 `emulator-complete-1.3.4-tabs-result.json` 为整轮 8 项 PASS：切换保留独立滚动位置、关闭 / 重开及无新增崩溃通过，原有 3 个 live tabs 的数量、顺序与选择已恢复，无清理错误；最近关闭槽按测试声明变为 QA 页。上一候选 `1d8b56eddab0ab33486c885cc0dc1eb42a97c7b80bad82efe34f2d6eb848769b` 的 8 项结果归档为 `emulator-previous-1d8-tabs-result.json`，仅作前轮证据。

导航修复使显式导航仅在新文档 commit / finish 时复位滚动；用户交互或历史导航取消复位，移除 `loadUrl` 前归零以保留历史位置。四窗口滚动快照由 generation 和 ticket 保护，导航、输入和关闭会取消旧恢复。已关闭 WebView 原生整页焦点染色，自绘 TV 焦点框与光标保留。

保留 `MainActivity.editShortcut` 原生单行输入上下键修复：标题向下到网址，网址向上回标题、向下到保存，底部按钮向上回网址，左右继续移动文本光标；当前 57b5 常用控制首页段已覆盖编辑、保存与读回。

历史诊断保留：overlay 旧轮清理失败、旧环境 shared_prefs 权限 / XML 异常和重复 /video metrics 串扰已备份并隔离，之后仅清空本模拟器浏览器包。前轮干净环境模式保存及导航重跑通过，不当最新候选结果，也不把旧异常测试数据判为产品保存缺陷。

用户已确认投影仪关闭，本轮只测试本地模拟器。最新候选尚未安装投影仪，真机结果待验证。此前四窗口驱动 URL 输入错位已加逐字输入及提交前精确核对，前轮本地通过不替代最新候选及真机回归；最终 APK 的完整真机复测另行进行。

2026-11-29 08:15（北京时间），以 `FlClash/v0.9.4` 对两源各做一次严格 TLS 请求且不跟随重定向：订阅 1 为 HTTP 200，解析为 18 个 Trojan 节点、0 重复名、3 个策略组、0 未解析组引用；订阅 2 本次为 HTTP 404。只报告当次响应与安全统计，不公开名称、地址或正文，不泛称订阅无效。结构检查不代替 Mihomo 核心接受、选用和节点连通。 08:15 的检查同样是主机请求，显式指定 FlClash/v0.9.4 User-Agent；并非观测到的官方客户端请求。

本轮另用真实 Java `SubscriptionLink` 对两条私有地址、三种深链协议做 6 次离线往返，原始路径及查询参数逐字保留，全部通过；未发现浏览器编码改坏两条地址的证据。该离线项自身不是 FlClash 导入、选用或 VPN 连通验收，私有输入及探针不进入源码发布。

历史记录：2026-11-28，本地 FlClash 0.9.4 完成订阅 1 handoff 和 Confirm 后，核心拒绝当时配置的重复代理名称；精确 `ClashMeta/1.18` 与 `FlClash/v0.9.4` UA 的两份 HTTP 200 响应分别 40 / 21 节点、各 1 处重名。后续单次精确 FlClash UA 请求为 HTTP 500；订阅 2 的实际客户端与两种精确 UA 均有 404 记录。各轮响应并列保留，不能据此称当前仍被重名阻止或订阅无效；没有自动去重或修改节点与路由。
这些带 UA 的主机探测发生在不同时间；响应差异不能证明是 User-Agent 导致。官方 FlClash 客户端实际订阅请求使用的 User-Agent 仍未核实。


后续模拟器 FlClash 0.9.4 以独立 QA 配置完成源 1 真实导入、单配置 Sync 两次、改名后恢复及删除；只读 `last_update_date` 增加 238，编辑后 URL 与其余字段保留。原卡片集合与选中项最终恢复，未改原 profile；相对时间显示变化仅在只读基线比较时替换该一行，复现原完整 hash。长按卡片变成选中而未开菜单，此路径 FAIL；选中后 MENU 未打开菜单，后续断言 NOT_REACHED，不代表所有 D-pad 操作都不可用。

`flclash-vpn-20261129.json` 记录浏览器 UID 的只读观察：启动前 transport_vpn / validated 均 false，启动后均 true，并实际渲染 Google、example 与 B 站移动首页。STOP 公开 action 的 `am start -W` 超时，不能把调用返回记为停止成功；随后独立 observer 确认 transport_vpn=false，再恢复原选中项并删除 QA 配置。全部节点、真实登录 / 视频与投影仪仍未验收，未提供凭据的 Google OAuth 也不能推断通过。完整状态与历史记录见 [`QA.md`](QA.md)。

本轮源 2 的 `flclash-source-two-20261129.json` 已记录真实客户端提交：核对原始 URL 精确填入原生 Import from link 后，实际 FlClash 显示 HTTP 404，未接受导入、未新增 profile。关闭错误弹窗后核验原配置集合和选中项不变、QA 配置缺席，未启动源 2 VPN。此项被当次 HTTP 404 阻塞，不泛称用户地址无效，也不记源 2 更新、编辑、删除或节点连通通过。 实际 FlClash 请求头未采集，因此其 User-Agent 未知。

在项目目录运行：

```powershell
python scripts/bootstrap.py
powershell -ExecutionPolicy Bypass -File scripts/test.ps1
```

测试脚本使用项目内 `.toolchain/jdk`，不依赖系统 `JAVA_HOME`。依赖已缓存时可完全离线执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/test.ps1 -Offline
```

正常输出包含：

```text
UrlUtils: 56 checks passed
BrowserTabs: 16 checks passed
HomeShortcuts: 44 checks passed
GoogleBookmarkSync: 5 checks passed
PhoneRemoteServerProtocolTest PASS: HTTP, pairing, auth, origin, bounds, callback, rate limit, close
BrowserStore: 435 checks passed
ProxyProfileStore: 36 checks passed
SubscriptionLink: 29 checks passed
```

## 范围

- BrowserTabsTest：首次安装时干净创建空白标签、标签恢复与选中项边界、损坏数据副本保留、标签数上限与非法 URL 写入拦截。
- HomeShortcutsTest：默认入口、添加 / 编辑 / 删除 / 排序、8 项上限、异常偏好恢复，以及从网页标题生成不超长、不拆分 Unicode 字符的快捷入口名称。
- GoogleBookmarkSyncTest：云端快照名称校验、旧版副本兼容、并发安装的收藏合并与无效数据拒绝。

- `UrlUtilsTest`：中文搜索、域名与国际化域名、局域网 IP/端口、IPv6、输入归一化、危险协议转搜索、无效地址和显示域名。
- `BrowserStoreTest`：收藏新增/更新/删除、标题长度、历史保留上限、收藏满额不淘汰、合并超额时不写入、一次完整合并写入、重复项、备份往返、损坏数据原文及恢复副本保留、不兼容数据版本只读、并发新增与导入不丢失数据。
- `ProxyProfileStoreTest`：跨实例持久化、配置名称和订阅地址修改、索引备份与损坏恢复、孤立 YAML 找回、无索引时的恢复，以及无法恢复时保留并拒绝覆盖损坏索引。
- `SubscriptionLinkTest`：HTTP/HTTPS 和 Clash 深链规范化，token、加号和百分号编码保留，IPv6、错误地址及不含私有地址的错误消息；Clash 配置基本结构、HTML 和错误 JSON 响应拦截。
- `PhoneRemoteServerProtocolTest`：实际本机 HTTP 请求、配对与认证、Origin、参数边界、回调结果、速率限制和服务关闭；单独输出 PASS，不把它强行计入 621 项数字检查。

这些检查在 JVM 中执行，使用 `tests/store-stubs` 下的最小 Android `Context` / `SharedPreferences` 替身。替身不在 `app/src`，不进入 APK；生产应用仍使用 Android 系统 `SharedPreferences` 和 `org.json`。测试输出位于忽略提交的 `build/host-tests`。

以上数字检查合计 621 项，另有 PhoneRemoteServer 协议检查。宿主机测试不验证 WebView 绘制、遥控器按键路由、软键盘、视频、真实代理网络或特定固件。设备与模拟器验证见 `QA.md`。

## 网页与设备回归

```powershell
python scripts/navigation-browser-test.py --output navigation-local.json
python scripts/widgets-smoke.py --serial emulator-5584 --output-prefix widgets-
python scripts/remote-navigation-smoke.py --serial emulator-5584
python scripts/navigation-state-smoke.py --serial emulator-5584 --output-prefix navigation-state-
python scripts/browser-controls-smoke.py --serial emulator-5584 --output-prefix browser-controls-
python scripts/google-config-smoke.py --serial emulator-5584 --output-prefix google-config-
python scripts/certificate-smoke.py --serial emulator-5584 --output-prefix certificate-
python scripts/tabs-smoke.py --serial emulator-5584 --disposable-fixture-tabs --output-prefix tabs-
python scripts/proxy-profile-ui-smoke.py --serial emulator-5584
```

- DOM 与桥接：31 项，覆盖动态卡片、遮挡、iframe、开放 Shadow DOM、嵌套滚动、播放器截获滚轮、播放中滚动、原生编辑桥、禁用选项、负数小数滑块、透明模态框、焦点尺寸、ARIA 控件及真实 Java / JavaScript 滚动结果 JSON 回归。`--public` 另外检查公开 B 站页面，报告会单列未观察到播放的情况。
- 控件回归：用实际方向键操作 Android 对话框，通过网页自己的 HTTP 状态报告核对 DOM 值、input/change、视频时间和 paused/muted；不使用 DevTools 或私有 JavaScript 桥。
- 普通弹窗与分页：保留用户手势触发的父子页通信、关闭 / 返回上层、分页协调与生命周期回归。四窗口功能及其验收入口在 1.3.7 退役；旧四路脚本与既有报告只适用于对应历史版本，不作为当前候选的必跑或可用性承诺。
- 遥控导航：检查 TV、光标、翻页模式、视频播放中滚动、全屏退出及原生菜单焦点。`adb input keyevent --longpress` 在 Android 9 不能可靠表达持续按住，不能单独证明长按加速；持续 DOWN / UP 使用下述独立 instrumentation runner。互斥的 `--only-pointer` / `--skip-pointer` 分别只跑光标或跳过光标；任一子集都不能单独当作完整遥控回归。
- 导航滚动状态：`navigation-state-smoke.py` 使用 ADB reverse 与受控本地页面，5 项覆盖 fragment、302 到 fragment、慢资源完成前滚动和加载中 Back 的位置保留；不注入 JavaScript，不读写私有应用文件，不使用 root。支持 `--serial`（默认 `emulator-5584`）、`--physical-device` 和 `--output-prefix`。
- 浏览器常用控制：`browser-controls-smoke.py` 检查首页快捷入口、布局、原生控制和经 ADB forward 的手机控制协议流程。需显式 `--serial`，实体设备还需 `--physical-device`，仅从首页或 localhost fixture 开始，不替换已有公开网页；支持 `--output-prefix`，保留原有快捷入口、布局与手机会话。当前 57b5 按上述严格恢复流程分段 7+6 项通过，非单次无中断整轮。为避免无法安全恢复的最近关闭状态，不创建或关闭标签页；跳过的 tab switching 须独立专项验证，不据此宣称真实手机或 Wi-Fi 已验证。
- Google 配置：`google-config-smoke.py` 仅接受实际模拟器，通过真实菜单验证配置对话框的 D-pad 路由与取消返回；不输入或保存值、不登录、不撤销授权、不发送网络请求，不保留账号或输入内容。
- 证书：`certificate-smoke.py` 仅接受实际模拟器，需从首页或 localhost fixture、系统网络且无 VPN / 全局代理开始；只验证主 WebView 顶层本地自签及“过期且自签”拒绝与 HTTP 恢复，不安装 CA 或更改网络 / 时间设置。需要 Python `cryptography`，不使用真实订阅或公共网站证书来替代受控 fixture。
- 原生标签生命周期：`tabs-smoke.py` 仅接受实际模拟器，需显式 `--disposable-fixture-tabs`，原有标签必须为 localhost fixture 或空白新标签。新增两个 QA 页验证独立滚动、切换、关闭及重开，结束恢复原 live tabs 的数量、顺序和选择；最近关闭槽会按声明变为 QA 页，不运行于实体设备。
- 代理配置 UI：13 项本地合成订阅流程，含重复导入、冷启动、选择保留、失败回滚、有效编辑更新、客户端交付和删除。FlClash 进入前台不能单独证明导入或 VPN 连通。

控件、遥控、导航滚动状态及浏览器常用控制脚本仅在显式提供 `--physical-device` 时操作实体设备；不请求 root 或修改实体设备私有应用文件。代理合成 UI、Google 配置、证书及原生标签生命周期脚本仅供符合各自前提的模拟器运行。设备检查需串行，避免按键相互干扰。结果和截图保存在忽略目录 `build/device-checks/`，当前实际执行结果见 `QA.md`。

## 真实按住时长的独立 instrumentation QA

源码与 fixture 位于 `tests/android-hold/`，构建脚本为 `scripts/build-key-hold-qa.py`。它复用既有发布签名，并核对目标 APK 证书，不要求目标应用可调试，不使用 root，也不修改生产代码或系统。QA APK 只保存在忽略的 `build/key-hold-qa/`，不得提交或发布。

```powershell
python scripts/build-key-hold-qa.py --target-apk dist/Z7X-Browser-v1.3.4.apk
```

runner 发送一次真实方向键 DOWN，以 `SystemClock.sleep` 保持，再发送 UP；比较短按 2 物理像素、长按早期和后期速度，并检查松开后位置、滚动与运动状态不再变化。触边会标为不确定或失败，不能当作加速通过。before / after / settled 截图与 JSON 写入目标应用 externalFilesDir，仅在受控 fixture 标记和光标模式确认后操作。

instrumentation 会重启目标进程并重置 Activity 任务；执行前保存当前网页工作、记录原模式并切换光标，完成后恢复。`fixture_ack=true` 与 `fixture_url` 必填；其他 extras、服务和执行命令以 [`tests/android-hold/README.md`](../tests/android-hold/README.md) 为准。该 runner 验证受控页面上的按住行为，不代替真实网站、视频、浮层或 VPN 验收。

## 固定测试依赖

`scripts/test.ps1` 首次运行会从 Maven Central 获取 JSON-java `20240303`，写入 `.toolchain/libraries/json-test.jar`。之后每次运行均验证 SHA-256，不执行未经校验的缓存。

```text
Source: https://repo.maven.apache.org/maven2/org/json/json/20240303/json-20240303.jar
SHA-256: 3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed
```

该 JAR 仅服务宿主机测试，不是浏览器运行时依赖。测试脚本不会修改构建依赖或应用源码。
