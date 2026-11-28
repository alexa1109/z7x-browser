# 验证记录与 Z7X 验收清单

2026 年 11 月 28 日的 1.2.2 本地回归使用 Android 9 / API 28 / x86_64 模拟器 `emulator-5584`（WebView 66，1280 × 720）。浏览器与代理管理器 v1.2.2 安装、启动通过；宿主机 589 项测试、桌面 Chromium DOM 16 项、TV 遥控模拟 5 项通过。全新桌面 Chrome 会话检查了 B 站桌面版与移动版：两页均可加载、焦点可达视频卡片并滚动；桌面版实际打开并播放视频，播放期间遥控滚动后仍继续播放。代理管理器通过系统文件选择器导入本地测试 YAML，强停后重启仍显示 1 个配置；删除后再次重启恢复空列表。AndroidRuntime 崩溃日志没有新异常。投影仪当前关闭，本版尚未做真机测试；本轮未验证真实订阅凭据、FlClash VPN 连通、Google OAuth 或投影仪固件行为。

2026 年 11 月 28 日的 1.2.1 既有检查使用 Android 9 / API 28 / x86_64 模拟器（WebView 66，1280 × 720）。浏览器与代理管理器签名构建、安装和启动通过；宿主机当时 556 项测试、桌面 DOM 导航 16 项和 TV 遥控器 5 项通过。已验证首页快捷入口增删与网格布局，并使用用户提供的远程订阅完成管理器导入、更新和删除。尚未完成 Google Cloud 真实账号授权或 Drive 往返。FlClash 深链可打开其主界面，但首次启动提示曾挡住订阅确认页，因此 FlClash 最终导入确认与 VPN 连通尚未验证。管理器中的更新和删除只作用于本地暂存副本；FlClash 内配置需在 FlClash 中单独维护。

以下为历史 Android API 28 / API 30 模拟器记录，最初执行日期为 2026 年 11 月 20 日；它们不代表 1.2.2 的全部功能或投影仪真机验收。

## 验证范围

本次开发环境为 Windows，使用官方 Android API 28（Android 9）和 API 30（Android 11）x86_64 模拟器进行运行检查。模拟器使用机器已有的 WHPX 加速，没有安装新的系统组件。未连接极米 Z7X 真机，尚未获得其 Android / GMUI / WebView / CPU ABI 读数。

最低 Android 5.0 是构建下限，实际运行测试覆盖 Android 9 与 Android 11；**不能表述为已经通过 Z7X 真机或所有 Android 版本测试**。两份模拟器使用不同版本的 Chromium WebView，分别覆盖应用代理不支持与支持的路径。

## 历史检查

- Windows 宿主机自动化测试通过：`UrlUtils`、`BrowserTabs`、`HomeShortcuts`、`GoogleBookmarkSync`、`BrowserStore` 与 `ProxyProfileStore`，共 589 项。桌面 Chromium 本地 DOM 导航另通过 16 项；Android 9 模拟器 TV 遥控脚本通过 5 项；另见本页顶部的 B 站公开页面与代理配置重启回归。准确范围见 [`TESTS.md`](TESTS.md)。这些测试不代替真实固件验收。
- Android 9 模拟器实际添加并删除了首页快捷入口；5 个入口的最后一项保持四列网格宽度。首页管理支持编辑、排序和删除；模型层的增删改排与持久化另由主机测试覆盖。
- 远程 Clash / Mihomo 订阅在 TV 管理器模拟器中完成导入、重新更新和删除。此项只验证管理器取得并保存配置副本；没有将该结果推断为 FlClash 已导入、VPN 已启动或流量已走代理。
- Android API 28 模拟器完成浏览器 APK 安装、启动、主页与兼容信息页面检查。通用 Android API 28 环境能够启动，不证明极米固件、原配遥控器或 DRM 平台已经通过验证。
- API 28 还完成受控 HTTP / JavaScript 网页加载和覆盖安装后收藏保留检查。其 Chromium 66 内核不支持应用代理，程序正确识别并提示系统 VPN。
- 历史 API 30 / Chromium 83 测试验证了 HTTP 代理绝对 URL 请求及源站标记、SOCKS5 握手和网页加载、关闭代理端口后源站无直连请求。目标使用可直接到达且不是回环地址的 `10.0.2.2:8765`。该组结果使用 2026-11-20 的 v1.0.0 构建，不代表本次版本完整回归。
- 历史 API 30 还测试了遥控方向键、短按确认触发网页 JavaScript、长按确认打开菜单及 schema 2 数据保护。原始结果与边界见 [`runtime-api30-results.json`](runtime-api30-results.json) 和 [`RUNTIME-TESTS.md`](RUNTIME-TESTS.md)。
- 两份 FlClash 官方 APK 已完成完整文件 SHA-256 复核、`aapt` manifest / ABI 检查及 `apksigner` 签名检查。两包均为 `com.follow.clash` / `0.9.4`，`minSdk 24`、`targetSdk 37`，具有电视启动入口；各自只包含文件名指示的 ARM ABI。两包均通过 APK v2 签名验证，签名证书 SHA-256 相同：`2859e236b6c1c6073773752678c52e8e902a9503ae9beed6729ca999c376841c`。

没有对 FlClash 的 VPN / TUN、实际订阅节点、HTTPS CONNECT 隧道、特定 DRM 视频及 Z7X 固件进行运行验收。后续补充这些项目或更高 API 版本时，应按实际日志更新记录，不能从 HTTP 代理测试推导全部网络场景通过。

## 已检查的设计与兼容条件

| 项目 | 检查结论 |
| --- | --- |
| 浏览器包名 / 版本 | `com.lantern.tvbrowser` / `1.2.2` |
| 浏览器 SDK 配置 | `minSdk 21`、`targetSdk 35` |
| 电视入口 | manifest 同时声明普通启动入口与 Leanback 启动入口；触屏不是必要硬件 |
| 显示方向 | 横屏设计 |
| 网页内核 | Android System WebView / Chromium；不捆绑完整 Chrome |
| 代理能力检测 | 依 WebView 的 `PROXY_OVERRIDE` 能力检查，不能仅凭 Android 版本保证支持 |
| 无应用代理能力 | 提示改用系统 VPN；不静默降为直连 |
| 本机数据 | 收藏 / 历史 / 设置保存在应用私有数据中；收藏 JSON 备份不包括 Cookie、密码和订阅 |
| 证书与外部协议 | 不忽略 TLS 证书错误；特殊协议不自动跳转外部应用 |
| 网页弹窗 | `window.open` 暂不支持；会提示并保留当前页面 |
| 代理 VPN | 由使用者另外安装的 FlClash 或兼容 Android VPN 客户端提供；本项目不捆绑 VPN 核心 |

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
| Z7X 安装与启动 | 待真机验证 | 未连接设备 |
| 原配遥控器完整操作 | 待真机验证 | 含长按确认打开菜单 |
| 普通网页 / 中文输入 / 缩放 | 待真机验证 | 依 WebView 与输入法 |
| HTML5 视频与全屏 | 待真机验证 | 依解码器与网站 |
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
