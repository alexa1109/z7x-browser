# 真实订阅实机验证方案

本方案始于 2026-11-28，当时尚未执行投影仪验证、私有输入有两条。2026-12-01 先验证三条历史输入，随后按用户要求删除“我的订阅”（当时历史标识 2）并新增来源。最新独立报告确认两应用均删除旧项，当前远程保留项为历史标识 1、3、4，另有本地卡片；标识用于关联证据，不是当前列表位置。私有输入仍由本机忽略文件 `build/private/subscriptions.json` 提供，公共代码和文档不放真实地址、令牌、节点或导出的配置。

管理器远程本地副本的定时更新周期为 6 小时；FlClash 内的 profile 是独立副本，其更新设置、实际下载及选用状态必须在 FlClash 中另行核验。不能以管理器任务已注册或本地副本更新代替客户端更新成功。

本轮已安装产物身份报告确认浏览器 1.3.4、管理器 1.3.1 的 SHA-256 均与 `dist` 对应 APK 匹配。独立浏览器导航重跑为 15 项 PASS、原操作模式已恢复，崩溃记录前后均为 0；这些浏览器专项及安装身份不等于真实订阅导入、VPN 或定时下载通过。报告路径、完整哈希及原导航失败保留情况见 [本轮测试证据](TESTS.md#physical-retest-20261201)。

实机完整四窗口套件已记录 FAIL（`passed=false`），失败前 11 项检查通过。该套件使用本地 320×180 静音合成 H.264，第四路媒体未推进，另一路转为暂停；根因未确定，不据此推断硬件解码上限。这一失败保留，也不能因本地素材不依赖真实订阅而推定代理网络结果；四窗口其余交互及真实订阅须按各自报告验收。

独立逐路播放 `sequential-r1` 同样 FAIL，失败前 5 项检查通过，第一路 `/0` 媒体时间及推进均为 0、`readyState=1`、`paused=false`。清理浏览器进程后的独立 `sequential-cold-r2` 仍在前 5 项通过后出现相同首路零进度并 FAIL；冷启动复现，原因未定，停止重复视频测试，不宣称逐路播放专项通过。

## 2026-12-01 删除及新增后的复验

新增来源已在管理器保存并精确读回。FlClash 三条远程项均来源精确，自动更新开启、360 分钟，保存后重开仍一致；共 4 张配置卡片（含本地项），旧“我的订阅”不存在。更新后三条远程卡片各自唯一并均显示“刚刚”；报告记录指定配置按精确卡片选中。管理器本轮手动更新尝试 3、成功 3、失败 0。

保留三源的设备 HTTPS 探测均为 `http_response` / HTTP 200，公共诊断端点为 204。随后独立强制管理器任务被接受，active/ready→waiting，前后均为持久化、6 小时周期、网络类型 1；最新成功时间前进、最新错误时间未变，历史成功计数 3→3、错误计数 1→1，YAML 数量 4→4、集合哈希未变。历史错误条目保留，聚合快照不作逐条归因。

本轮没有完整等待 6 小时自然定时触发，也未证明 FlClash 进程被终止或强停后还能自动刷新；后台限制可能阻止执行，应恢复客户端运行并核对更新时间。管理器周期任务与 FlClash 更新各自独立。HTTP 200、卡片时间和手动成功统计不等于所有节点、浏览器、视频或长期稳定均通过。独立公开 HTTPS 示例页已通过正文文本及主 agent 图像审阅、无可见证书警告；设备报告确认临时 QA 卸载、包与已知测试文件不存在、三项生产应用保留。

本轮分项验收结论为 **PARTIAL_WITH_KNOWN_FAILURE**；上述已验证范围与所有失败分别保留。源码包及实际发布、下载与外部交付状态须由相应收据确认，本记录不声称已上传。报告路径与 SHA-256 见 [本轮测试证据](TESTS.md#physical-retest-20261201)。

## 2026-12-01 删除前订阅历史

删除前，FlClash 当时三条配置均已保存自动更新开启、360 分钟并重开确认；名称、来源与密码保持。触发同步后仅历史索引 1、3 从“1 小时前”变“刚刚”，索引 2 仍为“3 天前”。设备探测中公共诊断端点返回 204，索引 1、3 返回 200；索引 2 经 VPN 为 TLS 握手连接关闭，底层 Wi-Fi 为 DNS 解析异常。状态码不代表 Clash 内容校验、节点和浏览器均可用，失败根因也未确定。

管理器首次强制更新命令被接受，任务从 active/ready 变 waiting；前后均有持久化 6 小时周期、网络类型 1 的任务。成功历史计数由 1 变 2、错误计数仍为 1，但最新成功及错误时间均前进；YAML 数量均为 4、集合哈希未变。聚合历史不能对应当前每条订阅，既不能把任务结束当全部成功，也不能据哈希未变归因到某一条。完整报告校验值见 [本轮测试证据](TESTS.md#physical-retest-20261201)。

以上全部是删除前观测。后续删除、新增及保留项复验已另列上节，不用当前结果改写本节失败，也不将删除前索引 1、2、3 误作当前清单。

## 接口与自动化边界

| 步骤 | FlClash 当前实现 | 可以自动化的部分 | 必须独立确认的结果 |
| --- | --- | --- | --- |
| 交付订阅 | `clash` / `clashmeta` / `flclash` 的 `install-config?url=...` | 发送深链到已安装客户端 | 确实进入目标客户端的添加配置确认页 |
| 确认导入 | `Application._initLink` 先显示包含订阅地址的确认对话框，确认后调用 `addProfileFromLink` | 私有工具仅在标题、精确订阅和唯一按钮均匹配时点指定按钮 | 下载与客户端内核校验成功，出现目标 profile；仅点确认不能算导入成功 |
| 选用配置 | `ProfilesView` 卡片 `onPressed` 才写 `currentProfileIdProvider` | 识别唯一且可见的语义标签后点击，或逐步发送遥控方向键 | 客户端选中标识及当前配置名称正确；管理器本地圆点不能代替客户端选中状态 |
| 启动 VPN | 对外 `com.follow.clash.action.START`，不接收目标 profile ID | 已核实选中项后发送 START；版本不支持时打开客户端 | 首次系统 VPN 授权、实际 VPN transport、浏览器网络和目标网站分别核验 |
| 更新已有订阅 | 卡片菜单 Sync / 仪表盘 Update 调用内部 `updateProfile`；更新当前配置后触发应用配置 | 在实际可见、无歧义的更新按钮上操作，检查更新时间及结果 | 客户端自身更新成功，选中项仍正确，更新后网站访问正常 |
| 删除已有订阅 | 卡片菜单 Delete 调用内部 `deleteProfile` | 仅针对明确创建的测试副本，经界面确认操作 | 目标副本已消失，其他配置保留；删除管理器副本不等于删除客户端 profile |

没有发现可由外部指定 profile ID 的选用、更新或删除 intent / deep link。START 只启动客户端已选中的配置。已有选中项时，新导入不会自动替换它；重复发送相同 URL 也走创建 profile 路径，不能用重复导入来验收“原订阅已更新”。

源码核对基于上游 `chen08209/FlClash` 的提交 `deba70d80d2af509171f9c6465de9d14719f0399`：

- `lib/application.dart`（本机研究副本 `build/research/flclash-link.txt`）：深链确认后才调用添加操作。
- `lib/common/link.dart`：只提取 install-config 的 URL。
- `lib/providers/actions/profiles.dart`：新增、首次选中、更新后的配置应用、删除均属应用内部 action。
- `lib/views/profiles/profiles.dart`：选用卡片、Sync 和 Delete 菜单。
- `lib/views/dashboard/widgets/profiles.dart`：当前配置的 Update 按钮。
- `android/app/src/main/AndroidManifest.xml`、`QuickActionActivity.kt`、`ServiceState.kt`：公开 START / STOP / TOGGLE 操作及启动逻辑。

安装版本仍应按公开 action 是否可解析和实际界面核验，不能把当前上游源码功能直接当作任何旧 APK 都支持。

## 私有输入工具

`scripts/private-proxy-device.py` 默认只读取本机私有输入并输出离线预览，不调用 adb、不请求订阅、不改变设备。下列离线检查不操作设备：

```powershell
python scripts/private-proxy-device.py --self-test
python scripts/private-proxy-device.py plan
```

2026-12-01 离线自测为 11 项 PASS，覆盖 URL 编码往返、远端 shell 参数保护、唯一可见按钮定位及拒绝分支等；当时删除前私有清单为三条，仅对外记录条目数量和序号。此前 2026-11-28 的 4 项自测和两条输入也是历史状态，均不代表当前有效数量。当前宿主基础检查为 621 项及独立协议 PASS，与本工具自测分开计数。

每个实际操作都必须同时给 `--serial` 和 `--execute`。省略 `--execute` 时，任何 action 都仅预览。工具不要求 root、不改第三方数据库，不自动同意系统 VPN 授权，不读取 logcat，不输出原始 intent、UI 文本、订阅地址或异常详情。深链通过 adb shell 的标准输入传递，避免令牌出现在本机子进程命令行中；子进程输出始终在内存捕获，不直接打印。

UI 选择只接受操作者给出的精确标签，且必须唯一、启用、至少有 32 像素可见高度；否则停止，不猜坐标。点击前还须复核当前前台应用。导航只支持显式给出的遥控键；当焦点进入系统或其他应用时停止，交由操作者处理。Flutter 页面一直没有 idle 或语义未暴露时，应在屏幕观察后手动使用遥控器，不以盲点坐标或修改客户端数据替代验证。

### 临时 QA 输入与只读调度快照

`manager-import --text-input accessibility` 可使用临时 QA 工具精确填入管理器的“添加订阅”对话框。工具要求 Android API 26 及以上；只接受管理器包名、精确原生标题和两个可见、可编辑、初始为空的输入框，写入后逐项精确读回。私有值经 ADB 标准输入传输，不进入主机命令行；确认输入不等于下载或导入成功。

同签名的只读调度快照要求显式确认参数，仅返回任务 17034 的持久化/周期/网络属性、历史成功及错误条目的计数和最大时间、当前 YAML 数量与集合聚合 SHA-256，不输出地址、条目 ID 或文件名。它不运行任务或修改配置。Android 9 启动 instrumentation 会重启目标管理器，须先等活跃任务结束，再采集快照，避免采样中断任务。历史偏好记录可能包含已删除订阅；聚合哈希只能比较整个集合，不能归因到每条订阅。

2026-12-01 模拟器分别通过输入 10 项和快照 6 项检查：合成名称/地址精确读回，错误界面拒绝，取消及卸载；调度快照确认拒绝缺失确认参数并只读观察到持久化、6 小时周期、需网络的任务，未触发下载。临时 QA 包须在测试结束后卸载，不纳入发布 APK 或公开交付。具体模式、构建与清理步骤见 [QA 工具说明](../tests/android-proxy-input/README.md)。这些结果不代表实机订阅、菜单长按、VPN 或定时下载已通过。

## 实机逐步操作

以下命令为操作示例；是否已执行及结果以对应日期的实机报告为准。执行前重新确认当前保留清单和当轮序号，不沿用删除前索引定位待操作项。先在本机设定设备序列号变量；不要把订阅地址作为命令行参数，也不要把私有 JSON 内容打印到终端。

```powershell
$deviceSerial = '填写投影仪的ADB序列号'
python scripts/private-proxy-device.py handoff --subscription 1 --serial $deviceSerial --execute
```

1. 在投影仪观察“添加配置”对话框；不要截图含完整地址的页面。确认确是第 1 条订阅后，按实际可见标签确认。例如按钮显示“确定”时：

```powershell
python scripts/private-proxy-device.py confirm-import --subscription 1 --label '确定' --serial $deviceSerial --execute
```

工具只记录确认点击已发送，仍需等待导入完成。如果按钮名称或标题不同，会停止；此时按真实界面操作。电脑已核实 HTTP 200 / Clash YAML 只能证明之前的一次电脑请求成功，不保证客户端版本的 User-Agent、网络和内核校验也相同。

2. 在客户端配置列表找到新 profile，使用遥控方向键与确定键选用。名称会由订阅响应的 Content-Disposition 或 host 决定，不能假设管理器名称会传给客户端。可见语义标签足够精确时可用：

```powershell
$profileLabel = '填写屏幕上目标配置的实际标签'
python scripts/private-proxy-device.py tap --label $profileLabel --serial $deviceSerial --execute
```

若卡片语义包含额外内容导致无法唯一定位，改为逐步导航并观察焦点。例如仅在当前页面与焦点已确认时：

```powershell
python scripts/private-proxy-device.py keys --keys DOWN --serial $deviceSerial --execute
python scripts/private-proxy-device.py keys --keys CENTER --serial $deviceSerial --execute
```

应实际看到客户端的选中标识和当前配置名称。工具不会把点击卡片自动记录成“选中验证成功”。

3. 确认选中项后，才请求 START；参数表示操作者已核对选中状态，不是程序自动验证：

```powershell
python scripts/private-proxy-device.py start-vpn --subscription 1 --selected-confirmed --serial $deviceSerial --execute
```

若系统出现 VPN 授权页，在投影仪手动授权。若版本没有公开 START，工具停止，请用客户端的连接按钮。

4. 打开管理器读取当前应用网络状态：

```powershell
python scripts/private-proxy-device.py open-manager --serial $deviceSerial --execute
python scripts/private-proxy-device.py status --serial $deviceSerial --execute
```

结果 `manager_current_network_uses_vpn=true` 只代表管理器当前网络使用 VPN。还需在灯塔浏览器的代理页确认浏览器自身的网络状态，并实际访问目标站点；应用排除列表可能让管理器和浏览器走不同网络。不要把 ping、单个内置延迟或 VPN transport 单独当作 Google 网页、账号登录、视频播放均已通过。

5. 回到 FlClash 已选配置，点击其更新按钮，或在该卡片菜单选择 Sync / 同步。工具的 `tap --label '更新'` 只能在该按钮确实可见且唯一时使用；有歧义会停止。记录原 profile 仍在、更新时间前进、无错误、当前选中项正确，以及更新后的真实站点访问。不要重新发送深链来代替这一步。

6. 其余实际保留的订阅按相同步骤分别独立验证。每次先重新核对当轮序号，切换到目标订阅并观察客户端选中状态，再启动或维持 VPN；仅因为原 VPN 仍连接不能认定目标订阅已经使用。比较时记录各自的当轮序号和人工确认结果，不公开 URL、节点名或配置文件。

7. 删除回归只对明确新建的临时副本执行；先切回原本要保留的配置，再删除临时副本并确认其他记录仍在。不要删除用户原配置来测试。需要验证管理器的本地删除时，仍应明确这不会删除 FlClash 中已导入的副本或停止 VPN。

## 结果记录

实机验收记录放入忽略目录 `build/private/`，按每条实际保留订阅的当轮序号分别记录；历史索引与删除后索引不可混用：

- 客户端与管理器版本；时间；导入完成、选用核对、系统授权、浏览器 VPN、网站访问、原记录更新的实际结果。
- 已观察到的事实、未完成的步骤，以及失败发生在哪一步。
- 最后保留的配置序号与连接状态。

工具输出中的 `client_import_confirmed`、`client_selection_verified`、`vpn_activation_verified`、`site_access_verified` 默认均为 false；这些字段刻意不因发送命令或点击按钮自动转真。最终报告应依据实机观察单独填写。

FlClash 上游会记录收到的完整深链，系统启动记录也可能包含 URI。此工具不读取这些日志；不要把完整 logcat、activity intent、UI XML、导出的 YAML 或含订阅的截图加入公共报告。工具为定位 UI 创建的设备临时 XML 在 finally 中删除，不保存到主机；若进程或设备中断，应单独清理残留的 `.lantern-private-*.xml`。
