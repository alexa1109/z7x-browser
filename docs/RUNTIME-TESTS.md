# 运行测试记录

历史测试日期：2026-11-20。使用项目自带脚本构建的签名发布 1.0.0 APK；未使用调试包代替交付包。本文记录的是旧版本 API 28 / API 30 模拟器测试，不代表 1.2.0 的功能回归或投影仪验收。

## 最终安装包

- 文件：`dist/Z7X-Browser-v1.0.0.apk`
- 大小：70,494 字节。
- SHA-256：`deabe4bc05e59c4ac621aeae6302aef9ab85b9e8d35a5ac5c66197ae34d4124b`
- 最后构建：2026-11-20 23:23:49，包含本次冻结的全部 Java 源码与许可说明资源；再次构建得到相同 SHA-256。
- `apksigner verify --verbose --print-certs`：v1、v2、v3 均通过；`zipalign -c -p 4` 通过。
- 发布证书 SHA-256：`906d1c954d7d193a083486ec8126e01b4cd8e9d9a43bcaa678b846fa5cb2e463`。
- 最新 APK 在下列两台项目专用模拟器上 `adb install -r` 均成功。Android 11 最终冷启动成功，`am start -W` 返回 `Status: ok`，耗时 306 ms。

## 测试环境

工具、镜像、AVD、日志均位于项目 `.toolchain/`。镜像与模拟器来自 Google 官方仓库，并按官方 XML 公布的 SHA-1 校验。

| 环境 | Android / API | 原厂镜像内 WebView | 屏幕与输入 |
| --- | --- | --- | --- |
| Google AOSP 默认 x86_64 镜像 | Android 9 / API 28 | Chromium 66.0.3359.158 | 1280 × 720，D-pad |
| Google AOSP 默认 x86_64 镜像 | Android 11 / API 30 | Chromium 83.0.4103.120 | 1280 × 720，D-pad |

模拟器以 `-no-window -no-audio -gpu swiftshader` 运行，使用本机原已安装的 WHPX；没有安装系统驱动或修改全局配置。纯软件 CPU 模式在此主机上以访问冲突退出，故未用它作为测试证据。

## Android 11：应用代理与遥控器

完整机器结果：`runtime-api30-results.json`。可复现脚本：`scripts/proxy-runtime-smoke.py --serial emulator-5582`，仅允许以 `emulator-` 开头的隔离模拟器序列号。

测试启动本机 HTTP 目标站、HTTP 代理、SOCKS5 代理三项短时服务。目标地址为 `http://10.0.2.2:8765/…`，而非 Chromium 默认可能绕过代理的回环地址。代理监听通过 `adb reverse` 映射到模拟器回环端口。

1. **HTTP 代理通过**：代理实际收到绝对 URL `http://10.0.2.2:8765/http-proxy`；目标站同时记录到代理添加的验证标记。
2. **HTTP 代理失败时不直连**：切换到无监听的端口后打开唯一测试路径；观察窗口内目标站没有该路径的请求。
3. **SOCKS5 代理通过**：记录到目的 `10.0.2.2:8765` 的 SOCKS5 握手，且目标页成功请求。
4. **SOCKS5 代理失败时不直连**：无监听代理端口下，目标站没有对应唯一测试路径的请求。
5. **方向键与短按确认通过**：D-pad 右键后短按确认，网页按钮执行 JavaScript 并将页面内容更新为 `CENTER_CLICKED`。
6. **长按确认通过**：长按确认打开浏览工具菜单。
7. **未来数据版本保护通过**：在这台可丢弃模拟器的私有测试数据中设置 schema 2，启动后显示数据版本保护，硬件菜单键不能打开编辑工具。
8. **未见致命异常**：本轮 `AndroidRuntime` 日志没有 `FATAL EXCEPTION`。

脚本直接修改隔离模拟器的应用私有代理配置，以稳定覆盖应用启动时的真实 `ProxyController` 路径；结束时恢复原始数据。此项不是以反射替换、模拟对象或源代码推断代替网络验证。

截图：`screenshots/api30-http-proxy.png`、`api30-http-fail-closed.png`、`api30-remote-menu.png`、`api30-schema-protection.png`。

## Android 9：旧内核与升级数据

- 安装与启动成功；首页及兼容性信息可正常显示。
- 兼容性信息正确报告 Chromium 66 不支持应用内代理，提示使用系统 VPN。
- 通过 `adb reverse` 请求受控 HTTP 页面，Chromium 正常绘制页面并执行 JavaScript。
- D-pad 进入地址栏，页面上的方向键与确认事件没有造成活动崩溃。
- 加入本地测试页收藏后，同证书 `adb install -r` 更新；重新打开收藏详情，原始 URL 仍保留。

截图：`screenshots/home.png`、`compatibility.png`、`http-page.png`。旧镜像的 UI 自动化存在等待不稳定问题，因此上述 Android 9 结果按实际观察记录；没有将完整 UI 自动化流程列为通过，也没有据此推断应用内代理受支持。

## FlClash 安装包静态验证

两份未经修改的官方 v0.9.4 APK 都通过官方发布 API SHA-256 对照及 APK v2 签名验证，证书一致。其 v1 和 v3 签名未启用，不影响其声明的 Android 7.0+ 最低版本。

| 文件 ABI | applicationId | min / target SDK | versionCode |
| --- | --- | --- | --- |
| arm64-v8a | com.follow.clash | 24 / 37 | 2026113907 |
| armeabi-v7a | com.follow.clash | 24 / 37 | 2026112907 |

共同证书 SHA-256：`2859e236b6c1c6073773752678c52e8e902a9503ae9beed6729ca999c376841c`。两包都含 Leanback TV 启动入口。

## 验证范围

这些是官方 Android x86_64 镜像上的安装、渲染、遥控输入、应用代理和数据保护验证。未接触实体极米 Z7X，因此不能据此保证特定固件的 WebView 版本、文件选择器、DRM、视频解码或遥控器键值完全相同。FlClash ARM 安装包未在这两台 x86_64 镜像上运行；用户订阅、节点与全机 VPN 需要在实体设备上配置验证。本轮没有将 HTTPS CONNECT、证书链或真实网站可用性列为已测通过。

测试结束后关闭项目启动的两台模拟器和全部临时 HTTP / 代理服务；不关闭其他设备或用户服务。
