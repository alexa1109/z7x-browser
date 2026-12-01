# 真实订阅实机验证方案

2026-11-28。此文和随附工具是待执行方案，不代表已经在投影仪完成测试。订阅由本机忽略文件 `build/private/subscriptions.json` 提供，当前结构为包含两条 `{name, url}` 的数组。公共代码和文档不放真实地址、令牌、节点或导出的配置。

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

`scripts/private-proxy-device.py` 默认只读取本机私有输入并输出离线预览，不调用 adb、不请求订阅、不改变设备。下列两条检查已经离线执行，未操作任何设备：

```powershell
python scripts/private-proxy-device.py --self-test
python scripts/private-proxy-device.py plan
```

4 项合成检查通过：URL 编码往返、远端 shell 引号保留参数、唯一可见按钮定位，以及缺少按钮时拒绝点击。离线预览确认私有文件中有两条记录，只输出条目数量和序号。没有重复运行 619 项主机检查或 13 项模拟器回归。

每个实际操作都必须同时给 `--serial` 和 `--execute`。省略 `--execute` 时，任何 action 都仅预览。工具不要求 root、不改第三方数据库，不自动同意系统 VPN 授权，不读取 logcat，不输出原始 intent、UI 文本、订阅地址或异常详情。深链通过 adb shell 的标准输入传递，避免令牌出现在本机子进程命令行中；子进程输出始终在内存捕获，不直接打印。

UI 选择只接受操作者给出的精确标签，且必须唯一、启用、至少有 32 像素可见高度；否则停止，不猜坐标。导航只支持显式给出的遥控键；当焦点进入系统或其他应用时停止，交由操作者处理。Flutter 页面一直没有 idle 或语义未暴露时，应在屏幕观察后手动使用遥控器，不以盲点坐标或修改客户端数据替代验证。

## 实机逐步操作

以下命令只是方案示例，目前未执行。先在本机设定设备序列号变量；不要把订阅地址作为命令行参数，也不要把私有 JSON 内容打印到终端。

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

6. 第 2 条订阅按相同步骤独立验证。先确保切换到它并观察客户端选中状态，再启动或维持 VPN；仅因为原 VPN 仍连接不能认定第 2 条已经使用。比较两条订阅时，记录各自的序号和人工确认结果，不公开 URL、节点名或配置文件。

7. 删除回归只对明确新建的临时副本执行；先切回原本要保留的配置，再删除临时副本并确认其他记录仍在。不要删除用户原配置来测试。需要验证管理器的本地删除时，仍应明确这不会删除 FlClash 中已导入的副本或停止 VPN。

## 结果记录

实机验收记录放入忽略目录 `build/private/`，按第 1 / 2 条分别记录：

- 客户端与管理器版本；时间；导入完成、选用核对、系统授权、浏览器 VPN、网站访问、原记录更新的实际结果。
- 已观察到的事实、未完成的步骤，以及失败发生在哪一步。
- 最后保留的配置序号与连接状态。

工具输出中的 `client_import_confirmed`、`client_selection_verified`、`vpn_activation_verified`、`site_access_verified` 默认均为 false；这些字段刻意不因发送命令或点击按钮自动转真。最终报告应依据实机观察单独填写。

FlClash 上游会记录收到的完整深链，系统启动记录也可能包含 URI。此工具不读取这些日志；不要把完整 logcat、activity intent、UI XML、导出的 YAML 或含订阅的截图加入公共报告。工具为定位 UI 创建的设备临时 XML 在 finally 中删除，不保存到主机；若进程或设备中断，应单独清理残留的 `.lantern-private-*.xml`。
