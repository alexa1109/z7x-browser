# 版本记录

## 1.3.7 — 2026-12-02 · PARTIAL_WITH_RETAINED_FAILURES

- 移除四窗口生产功能、入口、Activity / Manifest、交接状态及手机专用路由；普通标签、网页弹窗、共享设置及分页保留。普通弹窗合计最多四页不是四路同屏承诺。
- 保留生产、独立 framework / native 四路 FAIL。证据指向设备原生媒体 / codec 资源路径，未确认具体原因；native 对照为 framework 后同次启动，最终释放与 fresh 不能覆盖 render / stopFailed。
- 冻结原签名 1.3.7 / code 18 候选：140270 bytes，APK SHA-256 `2a1b15bad2661ccd5eeec878ec05b99841d7162e37dd9e0dd76af0397d8e620d`。安装 pull 身份已核对；原构建进程 exit=null / UNKNOWN，不用日志成功或产物推定 exit 0。
- 最终宿主统一入口（8 Java 主类 / 6 Python 生命周期组）、native-entry 12 和 phone-only 14 均 exit 0 / PASS。普通标签生产生命周期专项覆盖 7 个实际方法、9 场景 / 50 检查 / 8 个实际源码负对照；共享分页保留独立宿主回归。
- 19 次正式设备尝试为 13 PASS / 6 FAIL / 185 条检查；14 个最新环境 / 任务范围为 13 PASS / 1 FAIL / 166 条检查。模拟器 r5 widgets 24 / remote 22 / full-controls 13 PASS，full-controls 另有 SKIP 1；仅统计记录，不等于全部覆盖。
- 实机完整控制 r1 FAIL 保留；后续 phone-only 6 和 remote 22 PASS 不覆盖该失败。phone-only 采用 ADB forward，七步清理通过且原生初始地址两次精确回读；不代表真实手机 Wi-Fi 或原滚动 / 历史恢复。
- 实机四个 QA 包清理后均不存在；五个定向 UI 路径本来已不存在，不称为五次删除。两条关机命令未证实生效，sleep 输入后状态不可读，不宣称已关屏、睡眠或完整关机。
- 历史 19 份原始报告缺口中精确恢复 2 份并经独立 SHA / JSON / 源切片复核，当前剩余 17 份未找到。旧版 FAIL / UNKNOWN 和原时点 19 份记录保持不变。
- 保留真实账号、真实手机 Wi-Fi、全部订阅节点 / 自然更新周期、公共站点、DRM、高码率与长期稳定边界。本版是部分验收冻结，不是全面稳定或稳定 Release。本文仅记录本轮验收 / 冻结，上传与恢复另以实际收据确认。

## 1.3.6 — 2026-12-01 · IN_PROGRESS_WITH_KNOWN_FAILURE

- 本轮候选为 1.3.6 / versionCode 17。补充主页面与弹窗全屏归属、旧回调隔离、异常路径资源清理，以及进入四窗口前释放单窗口、返回后恢复标签页的处理。5 个生产宿主回归组和 9 项基础回归均 PASS；原签名生产 APK 已构建、实机安装并 pull 回核对哈希，完整生产实机验收仍待确认。
- 独立 framework WebView 短素材 `physical-short-r2` 的 1 / 2 / 3 路阶段 PASS，四路阶段一路错误 3、暂停且零推进；暂停全部、恢复单路及释放元素通过，随后在 fresh 点击前发生驱动 ERROR。原始总态为 ERROR，已记录的四路媒体 FAIL 不因后续驱动错误而作废，也不能将各阶段合为整套 PASS。
- 长素材无循环 `physical-long-r3` 为 `driver_result=PASS`、`media_result=FAIL`，初始单路就零帧、未就绪；前置单路媒体条件未满足，不作为独立四路重现或已排除循环边界的证据。
- 旧 native vendor-r1 的单路、三路阶段 PASS，四路 FAIL、释放未完成，fresh 跳过；首路输入 PTS 已到 8 秒循环边界，旧探针不能隔离循环与 GL 消费因素。旧 Google 名称 create 失败仅说明该次显式创建失败，不证明所有软件 AVC 解码器均不存在。
- native 工具新增自定义长素材、无循环、EOF / seek 与独立 GL 诊断及受限 codec 清单；32 项离线自测及隔离 QA APK 构建通过，均不是实机媒体通过结论。
- 新启动后 framework 长素材无循环 `physical-long-cold-r4` 完整 10 阶段为 driver PASS / media FAIL；1 / 2 / 3 路 PASS，四路仅流 2 错误 3、暂停且停在 167 帧，其余三路推进，seek / wrap 为 0。健康 view 0 的恢复单路 / 同 view fresh 和重建单 view fresh 均 PASS，清理错误为 0；不证明故障 view 2 已恢复。
- 随后同一次启动、framework fresh 成功后运行增强 native `native-vendor-long-cold-r2`：单路 / 三路 PASS，四路 FAIL；旧 id 1 在 render 报 `illegal_state` 且 `stopFailed=true`，其他三路真实输出 / GL 消费仍推进。全部实例最终 released，fresh id 4 PASS；保留停止异常，不用 released 标记覆盖它。无循环、未到 EOF、seek 为 0；该次 video/avc 解码查询仅暴露 1 个 vendor decoder，未暴露 Google 名称，不外推其他格式或所有软件 codec。
- 复现范围收窄到设备原生媒体 / codec 路径，WebView、浏览器布局与短素材循环非必要条件；native 对照非独立冷启动，不推断固定硬件三路、唯一芯片故障或系统无错误。完整生产实机回归仍未通过，交付进度见下方凌晨续记，所有旧失败和未知项保留。
- 2026-12-02 凌晨补记：生产入口两份 r1 原始 FAIL 因调度区间可能重叠，解释为 `UNKNOWN_ORCHESTRATION_CONTAMINATED`，不归因产品、入口或媒体；独立串行 r2 为 FAIL / 16 项检查，释放通过、清理错误 0，仍非整套 PASS。
- 后续单路与新进程启动单路均 FAIL；正式新进程单路末态为 pending / error 0 / ready 1、时间与解码帧均 0、缓冲 0–8 秒。尾部 PID 及 clients=0 均在 finally 清理后观察，不能代表失败瞬间。force-stop 清除四个登记 client 未恢复媒体，不作为正常释放 PASS 或根因证明。
- 同夜新增 onDestroy 清理顺序修复，Main / Popup 宿主 17 场景 / 259 检查、14 个负对照与独立 Java 编译通过；该时点源码尚未提交、未进入旧 144366-byte APK。旧构建、安装、实机失败与新增宿主结果分别绑定，不相互继承。
- 修复分支 `repair/1.3.6-lifecycle-20261201` 的 `8e78920` 已推送并核对远端；主检查点及最终增量已备份和读回核验，原始证据与 Git 历史以 DPAPI CurrentUser 加密保存，依赖原 Windows 用户。未发布稳定 Release，未删除本地项目。
- 投影仪 00:34 已确认关屏待机；00:36 只读查询不可用，不据此认定完整断电或重新唤醒。未记录 Windows 已关机或项目已删除。
- 统一宿主入口 `scripts/test.ps1 -Offline -Python python` 在缓存依赖后串行运行 8 个 Java 测试主类与 Main / Multi 视频、handoff、Multi 失败、RemoteWebView、popup paging 共 6 组生命周期测试。入口扩充不等于今日 APK 或设备验收通过，分组范围仍独立记载。
- 2026-12-02 上午，新候选纳入 Main onDestroy 与 RemoteWebView onPause / onDetachedFromWindow 的异常清理、super 调用及重入保护。1.3.6 / code 17 原签名构建通过，144366 bytes，SHA-256 `2d3a1130e2f2417c9dffd02566372c02ef741717656c404c4bf4c494a50b5f68`；APK CRC / 原证书校验通过，不含测试伪件。昨夜旧 APK 身份和实机 FAIL 原样保留，不转移成新包已实测。
- 新统一入口真实执行 PASS，前后源码哈希一致；独立 Remote 生命周期 8 场景 / 423 检查、14 个负对照及独立编译 PASS。新 APK 已安装到 API 28 / WebView 66.0.3359.158 模拟器，pull 回哈希与新候选一致；该身份结论不等于媒体播放通过。
- 单路驱动补充启动后、video 观测结束 / 失败且 cleanup 前的 PID 采样；原 pid_after 保留并标注阶段。18 项宿主检查、8 个 mock 场景、4 个 mutation 负对照及 AST / JS / diff 检查通过，未据此倒推旧报告或宣称实机通过。
- 新 APK 的 API 28 模拟器 `single-r1` 单路短基线 PASS，时间 / WebKit 解码帧增长均经独立复核；测试期 PID 3224 与 finally 清理后 PID 5753 分开，不用清理后进程代替播放证据。
- 同模拟器 `entry-r1` 的入口播放→同时四窗→正常原生退出→同 PID Main 恢复及回放路线 33 项 PASS；四路公共检查点各推进超过 0.5 秒，入口 / 返回分别增长 10 / 11 帧，标记与滚动位置恢复，未使用 fallback / 默认最终 force-stop。四路公共窗口未保存各路解码帧增量，`codec_release_verified=false`；仅限 320×180 本地静音 H.264 短测，不代表投影仪、高码率、DRM 或长稳通过，旧实机 FAIL 保留。
- 新 APK 投影仪安装后 pull 回完整哈希一致；本次新启动、API 28 / WebView 66 环境的 `physical-single-r1` 受控单路短基线 2 项 PASS，时间 / WebKit 解码帧共增长 0.849882 秒 / 14 帧，持续区间 0.480003 秒 / 6 帧。原模式恢复、无清理错误，测试 PID 15497 与 cleanup PID 20573 分开记录；不代表四窗、codec 回收、高码率、DRM 或长稳通过。
- 实机 `physical-entry-r1` 正式 FAIL / exit 1，19 条已完成检查含退出恢复项；共同四路推进未通过，`/3` 错误 3、暂停且停在 312 帧，另三路随后各约 +1 秒 / +12 帧。正常原生退出、同 PID 20573 Main 标记 / scroll180 恢复及返回回放 +10 帧通过，未使用 force-stop；这些分项不升级整套结果。回放后观察到 1 个 AVC client 不能证明泄漏或全部回收，logcat 返回 1、状态 UNKNOWN；新 APK / 新启动环境与昨夜不同，不作生命周期修复的因果归因。

本轮范围与报告 SHA-256 见 [1.3.6 QA](docs/QA.md#fix-136-20261201) 和 [测试证据](docs/TESTS.md#fix-136-20261201)。以下历史记录完整保留。

## 1.3.5 — 2026-12-01 · PARTIAL_WITH_KNOWN_FAILURE

- 浏览器版本更新为 1.3.5 / versionCode 16。修复四窗口全屏归属生命周期：关闭全屏所属页面时先释放全屏；忽略旧页面隐藏回调；清理前先撤销旧会话状态，防止回调重入影响新会话。
- 最后宿主汇总 r2 为 15 个检查组 PASS；首轮 13 组报告保留。基础数字检查仍为 621 项，PhoneRemoteServer 协议独立通过。全屏生命周期 7 场景 / 21 断言、导航驱动自测 12 项、媒体 fixture 自测 51 项、全屏驱动自测 28 项，32 份公开 Python 源码编译检查未写 pyc，33 份生产源码前后哈希一致；不同范围不重复累加。
- 全屏归属专项：模拟器 r2 与实机 r1 各 12 项 PASS，均返回主浏览器、`cleanup_errors=[]`，未更改导航模式；使用 div 全屏，不验证视频解码。模拟器首次 r1 在 4 项后 FAIL 的原始记录保留。
- 实机四窗口逐路模式 37 项 PASS，明确 `simultaneous_video_tested=false`。同时模式在 13 项后 FAIL，一路完整缓冲 `[0,8]` 后出现媒体 `errorCode=3` 并暂停；不升级为四路同时通过。
- MainActivity / RemoteWebView 单页四视频 r2 仍 FAIL：服务器记录四次 206、每次准备体长 170250 bytes，所有 play promise fulfilled、缓冲 `[0,8]`，加入第四源后原第三个视频错误 3 并暂停，其他三路继续。此对照只排除对四窗口布局的依赖；r1 组件名保护 ERROR、未播放的记录保留。
- 直接 framework WebView 临时 QA 有效 r2 同样 FAIL，未使用项目类或焦点注入：第四源加入后 id2 错误 3 并暂停，id0/1 最终观察区间也停止推进、ready2，id3 time0 / ready1 / promise pending / buffer `[0,6.159]`。四次 206 仅记录准备体长 170250，不证明完整送达。首轮 QA 缺少非 null 默认 poster 导致 provider NPE 的 ERROR 与诊断保留；只补缓存 Bitmap poster，HTML 与原断言未改，QA 随后卸载并读回缺失。
- 系统 AVC 元数据报告普通解码器最大实例数 4，仅为能力声明；根因尚未确认，不能断言硬件仅支持三路，也不把 Range 当成已证实根因。
- 模拟器导航 r2 独立重跑 22 项 PASS、原导航模式恢复；r1 在 13 项后 FAIL 的记录保留。实机完整导航本轮在 6 项后因视频零进度 FAIL，原模式恢复，reverse / UI dump 两项清理错误保留。
- 模拟器与实机已安装浏览器、管理器均精确匹配对应 dist APK。实机运行 / 清理首轮因截图传输前缀被 PNG 门禁拒绝而 FAIL，同时管理器处于 stopped、周期任务缺席；r2 正常启动管理器后观察到持久化和 6 小时周期参数，公开 HTTPS 正文、前台、图像审阅及已知设备临时资源清理限定 PASS。未自然等待 6 小时，未证明 stopped / force-stop 期间或重启后的自动调度；r2 不覆盖导航 FAIL。
- 当前仍有验收阻断，不宣称全面稳定或全部完成。验收记录冻结时，最终上传与本地项目清理未执行，后续状态以外部收据为准。

产物哈希、报告终态与完整证据见 [1.3.5 QA](docs/QA.md#fix-135-20261201) 和 [测试记录](docs/TESTS.md#fix-135-20261201)。以下 1.3.4 及更早记录保留原有范围、失败与未知项。

## 1.3.4 — 2026-11-28—30

### 候选 19cf7db9：弹窗工具翻页焦点与独立验证记录

- 保留原120ms延迟，在弹窗工具翻页回调中再次校验当前页面、页面代数、附着、可见及窗口焦点，再请求焦点，仅页面实际聚焦时翻页，避免关闭/切页期间向旧页面或失去窗口焦点的页面发送动作。
- Android API 28 / 30 的导航、光标、标签、顶层证书、滚动状态、网页控件、证书上下文、四窗口及common各有独立通过证据；common每个系统仍有3项跳过。四窗口只验证320×180静音合成H.264；不代表四路高清、DRM或真实视频网站。API28 Google配置为7项通过；API30 google-config不在冻结套件范围，未运行。
- 两系统key-hold fresh r2的真实时序、短按2px、长按加速/释放停止、两种确认长按及原地址恢复均通过，独立逐条件及Java float32时序复核也通过。Instrumentation会重启目标进程/任务，不能写为全程未重启。Popup host两份报告各为67 assertions及10个负对照，分开记录，不重复累加，也不代替Android渲染。
- API30 stock SAF下载独立通过4项，完成文件262144 bytes，原生取消及部分文件校验、两个自有文件移除、原生集合为空、主页及原包/Main恢复均核验。该专项不改变common原有SKIP。
- API30 stock收藏独立r2通过5项：实际SAF导入、导出JSON核验及实际导出文件重导入，两个自有文件移除、原生集合为空、主页及前后19cf/Main恢复均通过，cleanup=[]。本次未触发null追加观察，不证明复现r1的null；r1原FAIL保留，其单独清理只删除一个精确canonical自有输入文件，1次删除、0 UI输入，前后包/Main与文件缺席已核验。
- controls的API28 chunk4 r1为FAIL：原3条check只有2条前置业务检查及1条清理检查，另1 SKIP，URL精确回读不符、原因未定。API30 chunk4 r1宿主中断，0字节host log且无child/final，compat仍为RUNNING，终止原因UNKNOWN，不计PASS；API30独立chunk4 fresh r2结果另列，原中断不升级。
- API28 controls strictchar r2独立FAIL于reorder / Shortcut move-down order differs：5 checks为4业务（tabs可读、layout更改/恢复、add两入口、edit）加1 finally清理检查，另1 existing-tab switching SKIP；6字段179次完整表单回读均精确。cleanup_errors=["restore original tab selection"]，布局/原地址恢复true但原选中标签恢复未证实；事后仅19cf/Main/映射0身份核验通过，本次无phone或crash-after结果，不作产品归因或总体PASS。API30独立chunk4 fresh r2结果另列。
- API30 controls chunk4 fresh r2独立13 PASS / 1 SKIP，outer=PRIVATE_CANDIDATE_PASS_WITH_SKIPS；6输入全部exact，原生入口增/改/排序/打开、ADB-forward手机HTML鉴权/配对、地址与翻页、Menu/Back、文本及停止listener等原13项通过。new_crash_records=0仅原脚本retained计数范围；cleanup_errors字段不存在（不是[]），summary cleanup_error_count=0、cleanup_in_progress=false，布局/原选中标签恢复true；initial_address_reopened缺失，原生home基线不证明原地址恢复。事后19cf/Main/映射0；旧r1中断、API28 FAIL及common原3 SKIP均保留。API30 mode独立r5已核验TV恢复，原r1/r4 FAIL保留；稳定性终检partial；恢复中断/新boot及推广/实机边界另列。
- API30 native mode原r1门禁FAIL / mode_select_attempts=0保留，随后仅限定关闭其自有root菜单；rowguard-r4/api30-r2又因EXACT_MAIN_BASE_OR_NATIVE_DIALOG_OWNER_REQUIRED为FAIL，选择次数仍0。Root独立诊断仅确认cursor模式对话框并关闭1次，既不是模式切换也不升级该FAIL。独立rowguard-r5/api30-r3实际结果PASS_NATIVE_CHECKED_TV_SURFACE_AND_TABS_PRESERVED / COMPLETE：原checked cursor，经1次TV选择后重新打开原生模式框核验checked tv，3个tab、原选中索引2、标签/顺序/选择及home/address均保持；cleanup_errors=[]、自有dump已移除，前后19cf/Main/映射0。本项已实际恢复该轮原TV模式，不据此宣称所有最终设备/临时资源恢复完成。
- API28 fullvisible独立r3、r4均在read original tabs阶段FAIL / 0 checks / 0 SKIP：r3为FULLVISIBLE_EXACT_CURRENT_MAIN_WINDOW_REQUIRED，私有CRLF读取修正后的r4为FULLVISIBLE_UNIQUE_TITLE_LIST_AND_PANEL_REQUIRED。独立原生结构观察区分了未压缩parentPanel与压缩树parentPanel_count=0，不把观察通过改成controls通过。r3/r4仅initial_address_reopened=true，cleanup_errors及布局/选中恢复字段缺失，不能补成[]或全面恢复。r5采用压缩结构兼容读回后仍FAIL于add QA shortcuts / shortcut form: type and read back URL：前32条URL命令整表单精确，第33条expected_lengths=[15,33]、actual_lengths=[15,32]，actual_is_expected_prefix仍均true；无重试、无保存。原3 checks为tabs/列数两项业务加finally删除入口及标签顺序检查，另1 existing-tab SKIP；布局/原选中标签/原地址恢复字段均true，cleanup_errors字段不存在。六字段未全部完成，forward create/remove均0，未到phone、无crash-after结果，根因未知，不归为产品bug或测试false fail。独立r6实际结果另列，公开源码未改，历史FAIL各自保留。
- API28 fullvisible fresh UI r6独立FAIL于edit QA shortcut / shortcut form: type and read back URL，error=FRESH_UI_BOUNDED_DUMP_STATUS_REQUIRED。原3条checks均为业务检查：tabs可读、layout更改/恢复、两个QA入口增加并回读，另1 existing-tab SKIP；不是r5的两业务加一清理。前五字段exact_final=true，第六URL仅发送12条命令，第11条后整表单仍精确，第12条后的第430次fresh UI dump状态stdout为空而停止，未保存该编辑、未重发输入。429份fresh snapshots已返回，430个本轮自有dump均已精确清理；但读取器进入永久failed锁，原finally四项清理均报错（入口/原顺序、layout、原选中tab、原地址），不能称完整恢复。外层仅before绑定19cf，最终绑定Refusal、无after字段，独立事后身份另列。未到phone、forward create/remove均0、无crash-after结果；r6不改写r5根因UNKNOWN，也不据此归因产品bug或测试false fail。
- Root已对r6精确自有未保存编辑框执行一次Cancel；原cancel-r1报告仍STOP_RECOVERY_NOT_COMPLETE，停止点为额外要求base无EditText的过严后置检查，不覆盖该报告。独立fresh readback-r2为PASS_FRESH_FORMAT_AND_OWNED_FIXTURE_BASELINE：19cf/Main/base、NATIVE_HOME、3 tabs，0输入且自有dump清理核验true。随后独立scoped清理已PASS_EXACT_TWO_ROOT_SCOPED_SHORTCUTS_REMOVED：Root显式固定nonce/port，再次以原生edit核验两个完整URL并Cancel后，仅确认删除这两个入口。与该清理前的其余四入口标签/顺序、cursor模式（索引1）、layout4及3 tabs/selected2原文内存比对保持；Main/19cf/原生主页/0映射核验通过。原r6四入口原文基线及旧URL未留存，仍为UNKNOWN，不能声称已重开原地址或完整恢复原样。r7实际独立结果及r90中断/新r91限定结果另列；实机由后续独立原始报告判定，不重放输入或重跑凑PASS。
- API28 fullvisible fresh UI r7独立13 checks PASS / 1 SKIP，外层PRIVATE_CANDIDATE_PASS_WITH_SKIPS；六输入字段exact_final均true，原layout及选中tab恢复true。cleanup_errors和initial_address_reopened两字段原schema缺失，不补成[]或原URL已重开。fresh UI为917次读取、928次独立观察、11次DUMP_EMPTY_STATUS暂态、0耗尽，928个自有dump均清理核验。每次最多4个fresh只读观察，无缓存/合并XML、无重发输入或业务动作。phone仅ADB forward；new_crash_records=0仅原脚本retained计数范围，不外推真实Wi-Fi、ANR或持续稳定。
- Root r90原报告仍STOP_RESTORATION_NOT_COMPLETE / LEG_9 / TimeoutExpired；前八段各独立PASS / COMPLETE，分别核验1 install / 1 Main、冻结目标包及forward/reverse映射0。旧第九段子报告仍RUNNING / LAUNCH_EXISTING_ORIGINAL，不补成昨夜成功。2026-12-01重新启动后的r91独立PASS_CURRENT_ORIGINAL_AVD61BE_MAIN_VERIFIED_AFTER_R90_STOP / COMPLETE：仅核验当前原AVD z7x-qa-api30-20261129、boot完成、Main前后原61be完整包哈希、Main/base及0映射；本次AVD launch=1、Main launch=1。期间Root另显式执行一次自有5038 daemon stop/start用于服务注册恢复；该独立收据不含重启AVD、安装或设备输入，不能称零daemon恢复。continuous_nine_leg_pass=false；不能补证昨夜Main、全部历史数据/临时资源或旧r6丢失基线恢复。
- API30稳定性终检实际为COVERAGE_PARTIAL_OR_UNKNOWN，冻结baseline与终检设备秒区间1796027957—1796046709，共18752秒（5小时12分32秒），同boot、前后19cf绑定及终检后绑定核验通过。crash缓冲原解析coverage=BOUNDED_SNAPSHOT_COVERS_REQUESTED_START，am_crash/am_anr/AndroidRuntime_Process三个matching计数各0；events仅2000行，earliest=1796040102.356晚于起点，coverage=PARTIAL_EARLIEST_RECORD_AFTER_START，matching_record_counts和observed_matching_records均为null，不得当0或整段无ANR/崩溃。终检capture_start/end各为单进程Main/base点采样，PSS 99476→98433KB；只限主包进程，不包括隔离renderer/GPU，不能证明5小时无泄漏、进程从未重启或全部历史状态恢复。33条读取、0设备输入/写入、未清日志；保持真实partial，不以重跑凑PASS。
- API30中断后的closure-r2仅为限定清理通过：两个自有入口在任何删除前均核验完整URL、其他入口标签/顺序不变，精确reverse与自有dump分别移除、19cf/Main及映射为0再验。原recovery-r3的FAIL保留，原地址/选中标签基线丢失为UNKNOWN，全部可能临时资源清理未证实；旧closure-r1的时间归因由新报告明确纠正，不能引用为当前结论。
- <!-- 19CF-CHANGELOG-STATUS -->最终文档证据冻结UTC 2026-12-01T00:55:36Z：实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。r90原STOP/RUNNING与今早r91当前新boot限定PASS分别保留；本轮仅逐份记录实机原始终态，不汇总为实机整体PASS，不外推四窗口、真实账号、DRM、真实手机Wi-Fi或持续稳定。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。<!-- /19CF-CHANGELOG-STATUS -->

详细边界与剩余项见[QA记录](docs/QA.md#popupfocus19cf-20261130)，原始报告及完整SHA-256见[测试记录](docs/TESTS.md#popupfocus19cf-20261130)。

- 最终文档证据冻结UTC 2026-12-01T00:55:36Z：实机报告1：result="STOP_PROJECTOR_CONNECTION_NOT_CONFIRMED_NOT_DEPLOYED"；stage="COMPLETE"。r90原STOP/RUNNING与今早r91当前新boot限定PASS分别保留；本轮仅逐份记录实机原始终态，不汇总为实机整体PASS，不外推四窗口、真实账号、DRM、真实手机Wi-Fi或持续稳定。各轮独立结果不合并成无中断全套PASS。全部历史FAIL、SKIP和中断保留，r5根因与旧r6原文/旧URL仍UNKNOWN；稳定性5小时12分32秒仍COVERAGE_PARTIAL_OR_UNKNOWN，events匹配计数为null，不是0，不能据此宣称全面稳定。
- 交付须另核：APK与已测候选19cf完整SHA-256相同；产品源码逐路径原始字节对应app25/shared1清单；源码ZIP精确115项、CRC无错且解包字节与交付源码一致；SHA256SUMS保留原403字节前缀后仅追加APK/源码两项；两份artifact sidecar单独核验。源码推广、正式HOST及打包的实际结论以Root各自独立原始收据为准；本次文档证据冻结不代替这些校验，不预写其PASS或ZIP自身哈希。

### 历史候选 61befb5d：原生翻页归属与可见输入法配置复测

- 当时 APK SHA-256 为 61befb5d6ca40513c2b32ca19bb675ac9b3e96a1f35be49045dbf7c2bb8a0601，仍为 1.3.4 / code 15、原签名。combined61be-local-promotion.json 为 PASS；API 28 / API 30 模拟器及投影仪的 accepted61be-*-install-r1-accepted61be-install-result.json 均 PASS，各一次 install -r、读回 61be、app_data_cleared=false。备份旧 APK 不等于备份浏览器数据。
- 保留 111b 配置输入框 onKeyPreIme 焦点修复；RemoteWebView 在 nativeAccepted=true 后立即返回，避免已接受的原生动画与 DOM 目标补差竞争，false 分支校验仍保留。私有 f22c trace 曾在 nativeY=29 时执行 DOM correction 到 447，而原生随后至 597；该次诊断自身 PASS，日志可能改变时序，属于归因证据及局限，不能单独当正式修复通过。
- API 28 emulator-final-61befb5d-quick-r1-sequence.json 三阶段 PASS：原 scroll-state 5、quiet 1000ms 强诊断 5、Google 配置 7 checks，逐阶段前后 61be、0 清理错误，无恢复 / 复用。强诊断三次一页动作均最大及稳定 597 / 621≈0.961 viewport、无 overshoot。
- final61be-api30-config-r1-binding.json 和 final61be-physical-config-r1-binding.json 各 PASS / 7 checks，IME=true、cleanup_errors=[]、Main 恢复、前后 61be。111b 独立物理 r2 同样 PASS / 7 checks 且 IME=true；原物理 r1 读取器门禁 FAIL 保留。配置通过不表示真实 OAuth / Drive 通过。
- 滚动专项宿主从原 179 增加异步 native=true 30 至 209 assertions PASS，负对照及 8 组导出兼容通过；桌面 DOM 31 checks PASS，报告 native-owner-public-host-dom-offline-result.json、public_result=NOT_RUN。默认 HTTP fixture 已本地 fulfill，初次旧 example iframe 可能触网，不宣称初次零网络；宿主不能代替设备与真实网站。
- API 30 stock-api30-61be-bookmarks-r1-stock-bookmarks-result.json 为 PASS / 5 checks：实际 stock SAF 往返、两个自有文件删除、原生空集合及主页恢复，前后 61be、cleanup_errors=[]；final61be-api30-readonly-r1-readonly-bindings.json 只读 PASS，61be / Main / 聚焦 base window / 0 reverse mappings，不含本轮 crash / ANR 计数或物理 SAF 结论。
- API 28 all11-r1 为 FAIL：navigation 15 checks PASS，pointer 因 Cannot locate actual WebView bounds 为 FAIL / 0 checks，后 9 项未跑；独立脱敏现场能见真实 WebView，尚不能归因产品。独立 tail9-r1 亦 FAIL：配置 7、tabs 8、certificate 6、scroll-state 5、four-window 28、widgets 24 PASS；controls 在 add QA shortcuts / Shortcut manager did not open 为 FAIL / 2 checks / 1 skip，含移除生成快捷项 / 原顺序核验清理错误，后两项未跑。原失败保留，不合并为完整一轮通过。
- 物理四窗口 r3 在地址 23 / 24 字符、未提交时 INTERNAL error，原 FAIL 保留；独立 cleanup 已 CLEANUP_COMPLETE、Main 恢复且无新输入 / URL 提交。r4 首窗精确 24 字符及本地播放通过，次窗 3 字符后 UI XML ParseError，独立精确恢复已 CLEANUP_COMPLETE / Main。r5 仅对 XML 读取重采、不重发输入，四窗均 24 / 24 精确、各提交一次，前 9 checks PASS 后因 FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT 为 FAIL；前后 61be、最终仍 multi，空 cleanup_errors 不表示已恢复或四路同时推进通过。
- API 30 下载 r1 / owner-r2 的 SAVE 前 FAIL 保留，r1 根因未知、r2 明确唯一 focus=null；两份独立 presave-cleanup-1 均 CLEANUP_COMPLETE，零 SAVE / 零下载文件删除、自有文件缺席 / 原生空集合 / 主页均核验、前后 61be。独立 null-r3 已 PASS / 4 checks：完整 262144 bytes、取消部分 5210112 bytes、精确 fixture 字节及记录移除不删文件、最终两个自有文件移除与原生空集合 / 主页恢复，cleanup_errors=[]。两次 null 各只追加一次只读观察、0.25s 后到 picker，不重发操作。readonly API30 r2 为 PASS：61be / Main / 聚焦 base window / 0 reverse mappings，范围不含本轮 crash / ANR 或物理下载。
- 独立 last2-r1 为 PASS_WITH_SKIPS，common 8 checks / 3 skips、certificate-context 6 / 0，前后 61be、子报告哈希记录、无 runner 清理 / 恢复错误；不改写原 all11 / tail9 FAIL。pointer viewport-r1 因 2 个 owned WebView 同矩形而拒绝，原 FAIL 保留；私有 r2 唯一有效矩形规则 124 项离线检查通过，8 项 pointer 断言不变、公开视口观测规则此后已应用，宿主检查 PASS（final61be-public-pointer-r2-applied.json），仅 main.viewport_bounds 改动且其他 AST 不变；设备独立 r2 已 PASS / 8 checks，前后 61be、Main / 原模式恢复、cleanup_errors=[]。
- 物理 r5 精确恢复已 CLEANUP_COMPLETE、Main / 前后 61be / cleanup_errors=[]；原四路推进超时保留。仅添加观测的 r6 原报告仍 FAIL / 9 checks / FOUR_MUTED_VIDEOS_ADVANCE_TIMEOUT，/3 在 PANE_2_PLAY 已 paused=true、随后 time=7.276704 固定而 ticks +125、指标年龄 46–110ms；其余三窗 advance 增加约 25s、同 instance / muted / readyState=4。时间线为 build/qa/fourwindow-r6-metrics-timeline.json，只支持持续上报下的暂停现象，不锁定发起者或解码器原因；该 r6 报告最终 multi，后续诊断及 Main 恢复另行记录，不回写原 FAIL。
- 2026-11-30 旧现场重接诊断 projector-r6-existing-diagnostic-20261130-r1.json 已 DIAGNOSTIC_COMPLETE / 非发布验收，第四路单次 Play 后约 10 秒 paused=false 但 advance=0，其余三路约 +10 秒，未恢复四路推进；已回 Main / cleanup_errors=[] / 前后 61be，跨 r6 实例连续性未证明。r7-20261130-media1 为 FAIL / FILL_PANES_ONLY / WRONG_PANE_ADDRESS_DIALOG，仅 5 checks（进入、0/1 两窗 local/play），最终 Main / cleanup_errors=[] / 前后 61be；进入标志不是四窗通过，未进入媒体验收，native sidecar 仅 original catch 附近 515ms、不能说明四路状态。现依用户要求延期实机，后续虚拟全矩阵进行中，完成后再集中实机；不将历史本地结果计为新矩阵通过。
- controls 独立 manager-r1 子报告 PASS / 13 checks / 1 skip，cleanup_in_progress=false、无 cleanup_errors 条目、原布局及标签选择恢复=true，前后 61be / Main；外层 wrapper 因额外要求 initial_address_reopened=true 仍 FAIL，原报告保留。final61be-controls-offline-supplement-r1.json 独立 PASS / 13 checks / 1 skip，冻结控制流证明未捕获可恢复 URL，但初始 addresses_count 未采集，不能区分零个或多个地址。独立 finalhome-r1-result.json 已只读 PASS：0 key / 1 capture、4 个默认标签及顺序哈希与复测前一致、alert=0 / synthetic=0、前后 61be / Main；不证明完整 URL 或历史 r1 基线相同，原 tail9 FAIL 保留。原物理 r6 FAIL 保留；后续旧现场诊断及 r7 已结束并回 Main，四路推进仍未通过，实机现依用户要求延期，待虚拟全矩阵完成后集中测试。
- 2026-11-30 本地收尾完成：final61be-current-host-sweep-r1.json 为 PASS，JVM 619 项及独立 Protocol、scroll 209、find 79、Google 20 cases / 127 assertions、popup 20、pointer 9 checks 分别记录；fourwindow-paging-current61be-native-owner-20261129.json 为 PASS / 31 checks + 4 dispatch + 5 negative controls，仅更新过时源码断言，仍为模拟 DOM / native movement。公开 manager 只读采集补丁 ca60a5ef 已应用、无私有 hook、4 cases 宿主 PASS；API 28 readonly-r1 与既有 API 30 readonly-r2 均 PASS / reverse=0。APK 未重建、ZIP 未重新打包，旧报告文件日期保留，本地通过不代表通用稳定或完整发布验收。
- 本轮尚未全通过，不宣称全面稳定，原 all11 / tail9 / 物理四窗口 / 下载 r1 失败保留，恢复与独立复测另记，候选未发布。以下旧阶段“当前”“待测”按当时理解，历史 FAIL 原样保留；真实账号、手机 Wi-Fi、四路高清 / DRM、用户 TLS 根因与真实 B 站 WebView 播放仍需独立验收。

### 历史候选 115fb9：三项修订推广与模拟器安装

- 该历史阶段 dist/Z7X-Browser-v1.3.4.apk SHA-256 为 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463，仍为 1.3.4 / code 15。build/qa/local-fixes-promotion-install-20261129.json 为 PASS，已推广 dist，并保留数据覆盖安装到 emulator-5584 / API 28 与 emulator-5586 / API 30，安装后哈希均为 115f，app_data_cleared=false。
- 115f 的 API 28 模拟器 11 jobs 同包序列已为 FAIL：前 5 项 navigation 15、pointer 8、google-config 7、tabs 8、certificate 6 checks 各自 PASS；第 6 项 scroll-state 为 FAIL / 3 checks，慢资源完成后 y 476→1044，原报告保留，后 5 项未运行。安装及单项通过不代替整轮通过，不继承 3a 设备结果。
- 115f 独立 API 30 Google 配置为 FAIL / 2 checks，向右键使 ID 输入焦点逃逸到底部按钮；localfixes115f-api30-config-binding.json 已核验前后115f，原 MainActivity 已恢复、cleanup_errors=[]。原 FAIL 保留，不覆盖为历史配置或授权宿主测试通过。
- 投影仪只读 preflight r1 为 PASS / SDK 28，当时已装浏览器为 1.3.4 / code 15、SHA-256 3c5d109e0402803975031de994e0ddcae1d28bd20b4d00b1d60c6917189c1c9f，前台为 local.z7x.adb.MainActivity 辅助界面。后续 projector-localfixes115f-update-20261129-projector-update-result.json 在 DEVICE_STATE 因 ADB_COMMAND_FAILED 为 FAIL，install_attempts=0，未备份、未安装、未清数据。独立 r2 报告 projector-localfixes115f-update-20261129-r2-projector-update-result.json 为 PASS：同签名旧 APK 备份核验通过，仅一次 install -r，安装后哈希由 3c5d 读回为 115f，app_data_cleared=false。保留原 r1 FAIL；安装不代替实机功能验收，当前候选未发布。
- 按用户要求调整投影仪 AC 供电防休眠：仅将 global stay_on_while_plugged_in 0→1、system screen_off_timeout 300000→2147483647，设置回读 PASS、mStayOn=true；sleep_timeout=-1 未改。projector-idle-power-observation-20261129-r1.json 实际持续 390.2 秒后为 PASS，no_input_events_sent=true，14 次采样均 awake / stay_on / powered / same_boot=true；仅限本次观察区间，厂商定时关机未验证，不保证永久不会关机。

- 独立 115f / API 30 收藏往返 stock-api30-115f-bookmarks-r1-stock-bookmarks-result.json 为 PASS / 5 checks，前后安装绑定 115f、cleanup_errors=[]；完成原生 SAF 导入、实际导出 JSON 校验及重导入后删除测试收藏，测试拥有文件已删除、原生集合为空、home_verified=true。3a 历次 FAIL 原样保留，不代替投影仪 SAF 验收。

- 投影仪原生 Google 配置 projector-localfixes115f-config-r1-google-config-result.json 为 FAIL / 2 checks，前后绑定 115f、cleanup_errors=[]、MainActivity 已恢复。ID 左右均保留焦点，但下键未到 secret；首次 Back 只使对话框下移，第二次才取消。输入法干预待验证，水平焦点候选未证明解决此纵向问题，未输入或保存凭据。

- 115f / API 28 独立 tail-r1 四窗口 PASS / 28 checks、widgets PASS / 24 checks；controls 因原生输入回读不符为 FAIL / 3 checks / 1 skip，tail 序列 FAIL。独立 remaining-r1 common PASS / 8 checks / 3 skips、certificate-context PASS / 6 checks，序列 PASS_WITH_SKIPS；原 full11 FAIL 保留。
- 115f 投影仪四窗口 r1 / r2 在地址输入驱动阶段分别 PANE_ADDRESS_EXACT_MATCH_FAILED、PACED_PANE_ADDRESS_PREFIX_MISMATCH，均 FAIL / 1 check；独立 cleanup 均 CLEANUP_COMPLETE、Main 恢复、前后 115f，r2 未提交 fixture URL。未证明实机四窗口通过。IME-hidden 配置诊断 PASS / 8 checks，原 visible-IME FAIL 保留；清理时的 IME 状态不外推到输入时。
- 私有 145f 候选 API 30 配置 PASS / 7 checks，未推广；私有 111b 候选 API 30 配置 PASS / 7 checks，但 IME bool=null，未证明 visible 覆盖。111b 物理 r1 在 2 checks 后因测试读取器正则含退格字符而在可见性门禁 FAIL，不能据此判断真实 IME 状态或产品导航失败；cleanup=[]、Main 恢复。两设备当次已装 111b，dist 仍 115f，生产源码未改；独立 r2 测试读取器修正后待实际结果，原 r1 失败保留。
- 本轮宿主 8 套与独立 Google auth 20 cases / 127 assertions、four-window paging 31、popup 20、find 79、scroll 179 均 PASS，分开计数。真实 115f / API 28 单页诊断仍 FAIL / SINGLE_PAGE_OVERSHOOT，y 0→1044、viewport 621、约 1.68 viewport；同步宿主 mock 不能否定该真实超调。私有 f22c trace 候选待测，未宣称修复通过。

### 上一候选 3a3167：页面滚动固定目标补差

本节“当前”按 3a 测试时点理解；历史失败与补充结果保留，不代表 115f 同包回归。

- 当前 APK SHA-256 为 3a31671ceb7377991280720d86633d7ec8818a3a117029d71a525f1b5b692885，仍为 1.3.4 / code 15。相对 c91 只修改 RemoteWebView.scrollPage 与新增 1 个请求状态字段：DOM CSS 基线、带方向固定目标补差、协调 native fallback、旧导航 / 请求检查；scrollDocumentPage 未改。
- 两模拟器保留数据覆盖安装与已装 APK 哈希读回通过；3a 滚动修复对应源码的宿主 619 项、独立 PhoneRemoteServer 协议、滚动专项宿主 179 项、查找焦点宿主 79 项和桌面 DOM 集成 31 项通过。DOM 报告 scroll-page-signed-dom-20261129-qa2.json 的公开网页部分未运行，不代替设备或真实网站验收。
- 同包前 9 个模拟器任务分别通过导航 15、光标 8、Google 配置 UI 7、标签恢复 8、顶层证书 6、滚动状态 5、四窗口 24、网页控件 24、首页与手机控制 13 项；controls 另跳过标签切换 1 项，手机控制仍为 ADB forward。原 11 任务序列最终 FAIL：第 10 项 common 漏传必要参数，检查未运行；第 11 项 TLS context 未启动，不把前 9 项写成整轮通过。
- 独立 tail2 的 common 仅完成初始未登录 1 项后菜单导航失败，cleanup_errors=[]，尾部序列 FAIL，context 未启动。驱动已补已知菜单转换的严格标题等待，15 项离线 mock PASS。后续同包 tail3 为 PASS_WITH_SKIPS：common 8 项 PASS / 3 skip、TLS context 6 项 PASS / 0 skip，前后核对 3a，两 job 均无 runner 清理 / 错误标记。原 11 任务 FAIL、tail2 FAIL 及原报告均保留，不据补测认定原失败唯一根因；common 跳过的 SAF 和真实账号不算通过。
- 滚动边界独立补充 26 项 PASS、cleanup_errors=[]，覆盖非零起点、长短页边界、快速反向后稳定与立即导航后的旧回调隔离；快速批次最后方向未作断言。各专项数量独立记录，不混合成另一测试总数。
- Google 修订 8c6318 仅私有 staged，当前 dist 仍为 3a；构建差异限于 GoogleSyncActivity.class / classes.dex，其余应用 class 相同。Google 宿主专项 20 用例 / 127 断言重跑通过，单独于原宿主 619 项记录，不表示真实账号登录或 Drive 同步成功。公开源码扫描 112 文件 findings=[]、diff check PASS，不当作功能验收。
- SAF provider 新轮在空集合基线 1 项后，因 stock picker 未显示自定义 QA root 而 FAIL，完整 / 取消下载和书签未通过；前后 3a 哈希一致。已取消 picker 并精确清理该会话，CLEANUP_COMPLETE、cleanup_verified=true、saf_workflow_verified=false。前台 helper 已修为全量 window dump，原准备失败不记生产故障。独立 stock Downloads r1 / r2 仍保留 SAVE 前 FAIL，两轮精确恢复均 CLEANUP_COMPLETE、文件缺席 / 原生空集合 / 主页已验证；r3 同包 PASS / 4 checks，完整 262144 bytes、取消部分 5308416 bytes 及其精确 fixture 前缀、移除记录后文件不变、最终仅删除两个自有文件 / 空集合 / 主页恢复均通过，3a 前后绑定通过。
- 独立 stock 收藏 r1 因 shell 选项解析拒绝，零文件创建、零收藏写入；r2 在自有输入独占创建 / 字节读回后因菜单目标超时 FAIL，尚未导入或写收藏，独立 cleanup 已为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合与主页已核验，原 FAIL 保留。驱动已补多列 shell 输出及上下边缘 2px 行的充分可见检查，当前 16 组离线 host-only mock PASS、0 设备命令 / 0 网络请求；r3 原报告已确认 FAIL / 1 check，在 BROWSER_TOOLS_SELECT_KNOWN_ACTION 因 BOOKMARK_KNOWN_ITEM_NOT_FULLY_VISIBLE 停止并保留未自动恢复标志。后续独立 stock-api30-3a-bookmarks-r3-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合与主页均核验，dist / 安装哈希前后绑定 3a；原 r3 FAIL 保留，收藏往返仍未完成，不能把清理记为功能通过。
- 独立 stock 收藏 r4 到达 SAF_SELECT_EXACT_OWNED_JSON 后因 CLICK_NOT_AVAILABLE FAIL，仅输入独占创建 / 字节读回 1 项完成；后续 stock-api30-3a-bookmarks-r4-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合与主页均核验，dist / 安装哈希前后绑定 3a。原 r4 FAIL 保留，不把恢复写成收藏往返通过。
- 独立 stock 收藏 r5 原报告为 FAIL / 1 check、SAF_SELECT_EXACT_OWNED_JSON / IMPORT_BROWSER_RETURN_TIMEOUT，不仅据返回超时推断未导入或未写收藏。后续 stock-api30-3a-bookmarks-r5-cleanup.json 为 CLEANUP_COMPLETE，精确输入移除、导出缺席、原生空集合与主页均核验，dist / 安装哈希前后绑定 3a；原 r5 FAIL 保留，恢复不作收藏往返通过。
- API 30 手机版 B 站普通启动观察 15.08 秒前台稳定、地址匹配且无新增 native / Java 崩溃，恢复原移动模式与主页；原报告仍待目视复核登记、播放未证明。桌面版 r2 因 UI_UNAVAILABLE_NO_RAW_OUTPUT 及原轮恢复失败而 FAIL，观察时新增崩溃为 0；独立 RESTORE_ONLY 已验证恢复、无 pending，原桌面及序列 FAIL 保留，不记桌面兼容或播放通过。
- 推广前的最终修订候选 115fb9d750d92dbbda50a33238195b753dc8e098faef47588638aeed16664463 曾仅私有 staged，当时 dist 仍为 3a，并非将 8c 提升。相对 3a 三处源码 / class 变化仅为 GoogleSyncActivity 的 401 处理、MultiWindowActivity 的重复翻页及 WebPopupController 的弹窗默认策略，payload 仅 classes.dex，其余应用 class 相同。独立宿主专项四窗 31+4、popup 20、Google 20 用例 / 127 断言、配置焦点 17 fixtures / 51 断言 PASS；基础 619 数值断言、独立 PhoneRemoteServer protocol、DOM 31 分别记录，不能代替 115f 同包功能回归；后续已通过的推广 / 安装及已停止为 FAIL 的 11 jobs 见上方当前阶段。
- 本轮 FlClash 仅准备 / 只读门禁诊断、三份 REFUSED 且 profile_actions_activated=0；未做新的订阅 CRUD、VPN / 节点功能验收，也未完成原配置完整回读，历史成功单列。2026-11-29 08:08:59 UTC（北京时间 16:08:59）新独占宿主直连探测源 1 HTTP 200、源 2 HTTP 404，仅当次状态，不等同导入或 VPN。真实 OAuth、手机 Wi-Fi、四路高清、用户网站 TLS 根因、SAF 收藏往返、B 站播放及投影仪仍待验收，当前包未发布。

### 上一候选 c91：查找焦点修复与定向验证

以下“当前”按 c91 测试时点理解；原失败与补充记录保留，不代表 3a3167 复测。

- 当前 APK SHA-256 为 c91ccc56cb4a84e643b11fe127152709a702eb227874e44a8566641bd4ba1617，仍为 1.3.4 / code 15。相对 57b5 仅修复网页查找框输入与前后查找按钮的上下焦点路由，并调整局部按钮至 48dp。
- 当前源码宿主 619 项、独立 PhoneRemoteServer 协议及查找焦点专项宿主 79 项 PASS；新包 Android 9 模拟器查找 / 受控会话 8 项和 TLS 扩展上下文 6 项 PASS。仅覆盖受控 fixture，真实账号、原公网证书故障仍未验收。
- c91 核心九任务序列最终 FAIL：Google 配置 7、标签页 8、顶层证书拒绝 / 恢复 6、导航 15 项均 exit 0 / accepted=true；pointer 完成 5 项检查后，播放中菜单 Page Down 实际 y=150，未达到最低滚动增量 248.4，阶段退出 1。后续 scroll-state、four-window、widgets、controls 四任务未启动；原始报告保留，不将旧九任务 PASS 复制到新包。
- c91 独立 observed 驱动的光标 8 项通过、无清理错误；不覆盖原 FAIL，不归因原轮误选。独立 tail 滚动状态 5 项通过；四窗口 24 项功能完成后因 ADB daemon 断线产生 2 项清理失败，passed=false、tail 序列 FAIL，widgets / controls 未启动。
- SAF 下载与书签导入导出测试尚未完成；API 30 / WebView 83 仅建立测试环境，未给出兼容性通过结论。投影仪已关闭，本轮先完成本地模拟测试，当前包尚未做本轮实机测试或发布。报告名和覆盖限制见 docs/QA.md 与 docs/TESTS.md。

### 上一候选 57b5 的变更与执行记录

以下“当前”“最新候选”按 57b5 测试时点理解。完整九任务、源 1 CRUD / VPN、源 2 当次 HTTP 404 与 B 站 WebView 失败均为上一候选证据，不代表 c91 复测。

- 新安装默认光标模式，升级保留已有导航选择；TV 焦点作为兼容选项保留，不承诺全部网站适配。短按方向键精细移动 2 个物理像素，长按加速，指针热点可抵达页面边缘并继续滚动。
- 网络分组统一为“FlClash · 订阅与 VPN”，订阅与连接在 FlClash 中管理；旧版本地副本管理器及 HTTP/SOCKS 设置收进高级选项，原有应用代理配置保留。
- 增加证书失败诊断，继续阻止无效证书；公开 HTTPS 页面正常显示不代表用户最初证书故障已查明或消除。
- 增加只用于受控 fixture 的同签名 instrumentation QA runner，以真实 DOWN / 等待 / UP 检查加速与松键停止，不向生产应用增加测试接口，QA APK 不发布。
- 显式导航只在新文档 commit / finish 时复位滚动，用户交互或历史导航取消复位；移除 `loadUrl` 前归零，保留历史位置。四窗口滚动快照由 generation 与 ticket 保护，导航、输入和关闭取消旧恢复；关闭 WebView 原生整页焦点染色，保留自绘 TV 框与光标。
- 修复 `MainActivity.editShortcut` 原生单行输入吞上下方向键：标题向下到网址，网址向上回标题、向下到保存，底部按钮向上回网址，左右键保留文本光标移动。
- 修复 `GoogleSyncActivity.configure` 的客户端 ID 单行输入吞下方向键：显式路由输入框与底部按钮的上下焦点，左右键继续编辑光标。最新候选模拟器原生配置 7 项 PASS、无清理错误；没有保存凭据或发起授权，真实 Google OAuth / Drive 尚未测试。
- 最新候选 APK SHA-256 为 `57b5e0e712a1cf7797e6df8b92893e69eae55167fd8d1751f2af3b7682a8b8bb`，仍为 1.3.4 / code 15，已覆盖安装模拟器；Google 配置 7 项、标签页 8 项、证书拒绝 / 恢复 6 项、导航 15 项、光标 8 项、滚动状态 5 项、四窗口 24 项、网页控件 24 项、常用控制分段 7+6 项、默认封面 4 项及真实按住测试通过。序列 9 个任务均退出 0、结果 PASS，controls 保留分段恢复记录；不代表真实网络、账号与投影仪整体验收。
- 标签页专项检出前一候选 5c6e 的真实滚动恢复缺陷（A 页 1027 切回 0）。最新候选使用不可变坐标与 pending，在 commit / finish 恢复，绑定 WebView、Tab、generation、ticket；输入、显式导航、首页、stash、Back、reload 或第二次 onPageStarted 取消旧恢复，URL 匹配防止过期结果。
- 修复 `RemoteWebView.scrollPage/scrollDocumentPage` 返回 `JSON.stringify` 导致双重编码，原生解析失败可能后备或重试而重复翻页；改为 JavaScript 直接返回对象。标签页测试增加同文档及 y 稳定 1.2 秒、离开前复核不可变基线，恢复容差仍为 ±8；当前 57b5 标签专项 8 项通过。
- 前一候选 `5c6e10330ae7904018550a1d0666b2f1163e33e2122b2078d00adf788448a439` 的常用控制 13、导航 15、光标 8、滚动状态 5、四窗口 24、控件 24、默认封面 4 项及 hold v4 通过，仅作前轮证据；常用控制基线已恢复，跳过的 tab switching 不算通过。更早 e02f 结果同样不作最新候选凭据。320×180 静音合成视频和 ADB forward 控制分别不代表四路高清及真实手机 Wi-Fi。
- 当前源码离线宿主 619 项及 PhoneRemoteServer 协议 PASS，日志为 `build/qa/host-google-final-tests.log`；桌面 DOM / Java / JavaScript 桥接 31 项 PASS，含滚动 JSON 回归，报告为 `build/device-checks/navigation-google-final.json`。fresh 桌面 Chrome 的真实 B 站视频时间 4.097→4.892 秒，播放期间滚动 468→2022；桌面版与手机版首页 HTTP 200、焦点可达视频卡片。以上不代替模拟器或投影仪 WebView 的播放、登录与 DRM 验收。
- 当前 57b5 候选标签页整轮 8 项 PASS，切换及关闭 / 重开通过，原有 3 个 live tabs 的数量、顺序和选择恢复且无清理错误；最近关闭槽按测试声明变为 QA 页。上一候选 `1d8b56eddab0ab33486c885cc0dc1eb42a97c7b80bad82efe34f2d6eb848769b` 的 8 项另作前轮证据，不替代当前同包报告。
- 当前候选证书拒绝 / 浏览恢复 6 项 PASS：主 WebView 顶层拒绝自签及“过期且自签”证书，未到达 HTTP、无绕过按钮，确认后普通 HTTP 恢复。未更改信任、时间、VPN 或代理；过期类别未独立隔离，四窗口、弹窗及 TLS 子资源未做本轮设备回归，不代表用户原网站证书问题已解决。
- 当前候选导航 15 项、光标 8 项和滚动状态 5 项通过，覆盖三模式及重启保留、四边小按钮、视频播放中边缘 / 嵌套滚动、退出真实全屏后翻页和历史位置。四窗口 24 项通过，四个 320×180 静音合成视频独立推进，暂停 / 保留进度、切窗、关闭一窗后三路继续及父子弹窗通信通过；不外推四路高清或 DRM 能力。
- 当前候选网页控件 24 项通过、无跳过，结束恢复 cursor。受控普通页、模态层、同源 iframe 与 Shadow DOM 的输入、选择、滑块及实际视频播放 / 暂停 / ±10 秒 / 静音 / 进度编辑通过，不代表全部网站、跨域 iframe 或 DRM 控件适配。
- 当前候选常用控制按同包分段 7+6=13 项通过、无清理错误：先完成首页布局与快捷入口增删改排并恢复基线，驱动中断后保留原报告；严格核对安装 APK SHA 与前段清理后恢复 phone 6 项。配对、地址翻页、Menu/Back、输入、停止 listener 及无新增崩溃通过。`resumed_from` 记录分段，不是单次无中断整轮；ADB forward 不代表真实手机 Wi-Fi，脚本跳过的标签切换由独立 8 项专项验证。默认封面另有 4 项通过。
- 当前候选真实按住 v4 通过：短按 2px，方向长按实际 617ms、时序有效 / 加速 / 松开停止均通过；中心键两例持有 1501 / 1502ms，UP 后根菜单稳定 411 / 412ms，fixture 无误点击、未误入子组。初轮 Google 等待 8 秒未确认渲染，后续 FlClash VPN 轮已目视确认 Google、example 与 B 站移动首页及视频详情加载；移动播放按钮仅打开 App 推广层，未证明播放。未见证书对话框不代表账号或原证书故障已解决。
- 保留前轮 UI dump 中断、hold v3 旧 Accessibility root、overlay 清理及异常测试数据诊断；只读 UI 最多重试 3 次，不重放按键，不把驱动问题归因产品。后续原生 ListView 观察检出的标签恢复产品缺陷另行修复与验收。
- 用户已确认投影仪关闭，本轮只做本地模拟器测试；当前候选 SHA 对应 APK 尚未安装投影仪。此前四窗口超时截图显示驱动 URL 输入数字错位，已加原生逐字输入和提交前精确核对；本地通过不能替代实机复验。本版不标记整体验收通过。
- 2026-11-29 08:15（北京时间）各源单次严格 TLS 请求：订阅 1 为 HTTP 200、18 个 Trojan 节点、0 重复名及 0 未解析组引用，订阅 2 本次为 HTTP 404。真实 Java 对两条地址、三种深链协议共 6 次往返通过，路径和查询参数逐字保留；不公开私有输入或响应正文。历史重名拒绝及 HTTP 500 分开保留，不泛称订阅无效。
- 源 2 后续核对原始 URL 并通过 FlClash 原生 Import from link 实际提交，客户端显示 HTTP 404、未新增 profile；关闭错误弹窗后原配置集合、选中项与 QA 缺席核验通过，未启动其 VPN。按当次 HTTP 404 阻塞记录，不泛称用户地址无效，亦不记源 2 后续 CRUD 或节点连通通过。
- 后续 FlClash 0.9.4 源 1 独立 QA 配置真实导入、单配置 Sync 两次、改名后恢复和删除通过；只读更新时间增加 238，URL 与其余字段保留。浏览器 UID 启动前 VPN / validated 均 false、启动后均 true，公共首页实际渲染。STOP action 等待超时后由独立 observer 确认 transport=false，原选中项及原卡集合恢复、QA 删除。长按卡片实际选中而未开菜单，此路径 FAIL；MENU 路径后续断言 NOT_REACHED。全部节点、Google OAuth 与投影仪仍待验收。
- 当前 57b5 的 B 站桌面视频普通启动与 instrumentation 各一次均发生 `Chrome_InProcGp` 原生 SIGSEGV，普通启动 15 秒内退出并新增崩溃 1，不能归因观察 runner，根因尚未定位。已还原移动版设置；受控视频通过不代表该真实站点兼容。

以下为历史版本变更与当时状态，不能视作 1.3.4 重新通过的测试结果。

## 1.3.0 — 2026-11-28

- 增加 2×2 四窗口网页，同一进程内独立保留网页、历史、滚动和视频状态；窗口菜单支持地址、导航模式及关闭。
- 用户手势触发的网页弹窗保留父子通信，普通浏览父页加子窗最多四页；四窗口模式使用空位，自动弹窗被阻止。
- TV 焦点框改为带深色衬边的圆角薄荷色；扩展 ARIA、动态卡片、模态框和禁用控件处理。
- 网页文本、密码、多行输入、单/多选、滑块和视频增加原生遥控面板；应用修改派发 input/change，导航和控件失效后拒绝旧请求。
- 增加前后退与刷新按钮、工具菜单分组、紧凑工具栏及导航按钮显隐；首页快捷入口支持长按编辑和两至四列布局。
- 增加投影仪本机局域网手机遥控：页面内配对后可发送方向键、翻页、输入文字和打开网址，无需额外电脑中转。
- 订阅支持 Clash 深链、重复地址更新原条目、选择状态持久化、错误响应拦截和失败回滚；明确区分本地配置、客户端交付和实际 VPN 状态。
- Google 配置、授权取消和退出流程避免异步状态竞态；提供中文 Cloud 配置步骤，范围仍为手动合并灯塔收藏。
- 本次构建、模拟器、真实网页及投影仪的实际测试范围见 `docs/QA.md`，代理专项见 `docs/PROXY-1.3.0-QA.md`。

## 1.2.2 — 2026-11-28

- 修复代理订阅管理器启动时未读取新存储、导致已导入配置显示为空的问题。
- 为代理索引保留上一版备份；索引损坏时恢复备份并找回未登记的 YAML，同时保留损坏原件；没有可恢复数据时明确报错并阻止覆盖。
- 增加代理存储跨实例、备份恢复、孤立配置恢复与损坏索引保护测试。

## 1.2.1 — 2026-11-28

- 首页快捷入口支持添加、编辑、删除和排序；网页菜单增加当前页快捷添加，并为超长或含换行的网页标题生成安全预填名称。
- Android 9 / WebView 66 模拟器、TV 遥控操作和代理订阅管理回归结果见 `docs/QA.md`；投影仪真机与 Google OAuth 仍待验证。

## 1.2.0 — 2026-11-28

- 增加最多 8 个标签页、标签恢复与关闭后重开、页内查找、下载管理和可选搜索引擎。
- 增强 TV 焦点、方向键、光标和翻页交互；对暂不支持的弹出窗口明确提示并保留当前页面。
- 增加 Google 设备授权登录和 Google Drive `appDataFolder` 收藏合并同步；需要配置自己的 Google OAuth 客户端，不包含 Chrome 账号同步。
- 增加独立灯塔代理 TV 配置管理器，支持 URL / 文件导入、更新和删除；FlClash 负责实际 VPN。
- Android 9 / WebView 66 模拟器安装与启动通过；真实 Google 授权和投影仪安装尚未验证。

## 1.1.1 — 2026-11-28

- TV 模式扩展自定义卡片、ARIA 控件、负 tabindex 的语义控件、同源 iframe 和开放 Shadow DOM；忽略透明或被遮挡的控件，弹出层出现后重新选择可见焦点。
- 方向导航先选择屏幕内控件，再逐段滚动，避免直接跳过大段内容；纯文字页面也可滚动。
- 修复短按方向键时光标或翻页没有响应；边缘滚动优先处理指针所在的滚动区域，到边界后继续滚动外层页面。
- 播放器消耗滚轮事件时仍可通过遥控器滚动。增加菜单翻页、Page / 频道翻页；视频全屏支持长按下键退出并向下翻页。
- 修复 Android 9 / WebView 66 模拟器中网页菜单显示后窗口未获得焦点、按键被丢弃的问题；长按确认和三种操作模式均通过原生菜单验证。
- 代理界面显示本浏览器实际 VPN 状态；内核不支持时禁用新启用应用代理，避免把已安装 FlClash 误认为代理已连通。
- 本版完成 Android 9 / WebView 66 模拟器和桌面端网页回归；不代表在任意投影仪固件上通过。

## 1.1.0 — 2026-11-27

- 网页默认 TV 焦点模式：方向键选择链接、按钮、输入框、复选框等控件；确认键通过原生触摸激活控件；原生绿色焦点框配合网页焦点样式，屏幕外目标自动滚动。
- 可在菜单切换并保存 TV / 光标 / 翻页模式，长按确认保留为菜单入口。
- 修正部分旧 WebView 在原生点击后回到首个链接、导致下一次方向导航选错位置的行为。
- 增加 Windows 局域网画面发送端，支持有线网卡电脑；最高 720p、约 6 帧/秒，仅画面，不传声音。用户点击开始后才读取主屏幕，停止后关闭服务。
- 局域网接收支持临时全屏、隐藏光标、返回退出和断开提示；保留视频封面闪退修复与原生 Miracast / AirPlay 入口。

## 1.0.2 — 2026-11-27

- 主页与浏览工具增加“电脑投屏”，调用极米系统接收端，分别提供 Windows Miracast、Mac / 手机接收入口和连接说明。
- Miracast 开启前说明电脑硬件要求和投影仪可能暂时断开原有 Wi-Fi；退出后可恢复局域网连接。
- 不包含自研 Chromecast 接收协议，不把打开接收端等同于电脑画面传输已完成。

## 1.0.1 — 2026-11-27

- 为视频元素提供非空默认封面，修复部分极米 WebView 66 缺失系统封面资源时触发的空指针闪退。
- 此修复在浏览器应用层完成，不替换系统 WebView。

## 1.0.0 — 2026-11-20

- 面向投影仪的原生横屏界面，普通 Android 和电视启动入口。
- 使用设备的 Chromium WebView；不依赖 Google Play 服务。
- 遥控器移动光标、短按点击、长按菜单、边缘滚动和翻页模式。
- 网址 / 中文搜索、桌面网页模式、全屏浏览、HTML5 视频全屏、文字与页面缩放。
- 本机收藏、有限浏览历史、Cookie 清理、系统文件选择器上传 / 下载和收藏备份。
- 单独配置 HTTP / SOCKS 应用代理，探测内核能力，保留系统 VPN 模式。
- 网络切换重建网页上下文、取消旧下载，代理设置错误不自动回退直连。
- 版本化本机数据、导入先验证完整合并结果、超出收藏容量拒绝写入、损坏数据保留恢复副本、高版本数据保护。
- 独立提供未修改的官方 FlClash 安装包、对应源码获取说明及许可证；不含订阅或节点。

本版本的实际构建及测试范围以 `docs/QA.md` 为准。
