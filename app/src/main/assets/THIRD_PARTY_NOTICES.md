# 第三方软件说明

浏览器原创代码采用根目录 `LICENSE` 的 MIT 许可证。以下组件保留各自许可证；MIT 不覆盖这些组件。

## AndroidX WebKit 1.12.1

- 来源：Google Maven 的 `androidx.webkit:webkit:1.12.1`。
- 许可证：Apache License 2.0；对应组件版权属于 Android Open Source Project。
- 用途：查询 WebView 功能、配置 WebView 的应用代理。
- AndroidX annotation 1.8.1、annotation-experimental 1.4.1 同为 Apache License 2.0。
- 发布时仅打包可达的类，并保留该 AAR 官方 ProGuard 规则要求的 Chromium boundary 接口名称。
- 锁定版本、发布者校验值及本地 SHA-256 见 `scripts/toolchain-lock.json` 和 `.toolchain/artifacts.json`。
- 原始 Maven 包中包含的许可证文件原样存于 `app/src/main/assets/licenses/`。
- 官方源码：`https://android.googlesource.com/platform/frameworks/support/+/androidx-webkit-release/webkit/`。

## 系统 WebView / Chromium

系统 WebView 由设备固件提供，本 APK 不重新分发 Chromium 二进制，不捆绑完整 Chrome，也不更换设备 WebView。内核本身的版权和开源说明由系统 WebView 提供者提供。

## FlClash（独立安装的第三方应用）

FlClash 是需由使用者单独安装的第三方应用，不属于本项目源码或发布包。FlClash 使用 GPL-3.0，内含其他组件仍遵循各自许可证；其源代码、安装包和版权说明由上游项目提供。本项目的代理管理器不捆绑或修改 FlClash，不包含订阅、账号或节点。

## 构建工具（不包含在安装 APK 中）

Google Android SDK 构建工具、OpenJDK、R8 等仅供本地构建，按其各自许可证使用。工具不包含在浏览器源码 ZIP 或 Android 安装 APK 中。
