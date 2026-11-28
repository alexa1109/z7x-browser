# 更新与兼容维护

## 给设备使用者

浏览器、设备固件 / 系统 WebView、代理客户端是三个独立组件。可以分别更新，代理规则仍由客户端管理。浏览器不刷机、不替换系统 WebView、不要求 root，也不自动下载并执行未知更新。

浏览器新版本应保留包名 `com.lantern.tvbrowser`、使用相同签名证书并增加 `versionCode`，然后覆盖安装。Android 通常会保留其私有数据。不要先卸载旧版；卸载或“清除应用数据”会删除本机收藏、登录状态和设置。重要收藏先导出 JSON，再复制到其他设备保存。

升级系统固件后，先在“内核、系统与兼容性”记录 Android API、ABI 与 WebView 版本，再按 `QA.md` 回归。应用代理不可用时，需要明确切换系统网络，再由支持当前固件的 VPN / 路由器提供代理；不会为了兼容而偷偷忽略代理设置或证书错误。

第三方 FlClash 应按其官方升级说明处理。选择 CPU ABI 和最低 Android 版本都匹配的 APK，提前在该客户端导出自己的配置。浏览器不能保证第三方软件在所有 GMUI 上可安装、支持 VPN 或可纯遥控器操作。

## 给维护者

- **保存签名。** 当前发布使用的私钥及口令在本地 `signing/` 中，该目录已被 `.gitignore` 排除。将其加密离线备份；不要放入公开源码、截图、日志、安装包分发目录或源码 ZIP。构建脚本发现旧发布存在而私钥缺失时会拒绝悄悄生成新身份。
- `dist/build-verification.txt` 记录公钥证书 SHA-256。后续构建对比相同证书，再提高版本号与版本码，例如：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 -Version 1.0.1 -VersionCode 2
```

- 常规发布使用 `scripts/build.ps1`。Gradle 工程可用于 Android Studio 编辑；其 `release` 默认未配置私钥，不要误把另一个证书构建的包当成原包更新。
- 修改 SDK / AndroidX 依赖时，更新锁定版本、发布者校验值和第三方许可证，重新测试 `PROXY_OVERRIDE` 有 / 无两个路径；不能只根据 Android API 判定 WebView 功能。
- 保持从实际 WebView 推导 UA；不要硬编码虚假的 Chrome 版本来“修复”网站兼容性。
- 数据格式当前为 schema 1。新格式须先验证再迁移，保留失败恢复路径。旧版发现不兼容 schema 时停止写入；不得清空后重建数据。
- 收藏导入只接受本应用 schema 1 JSON，先校验所有项目并计算去重合并结果，超过 200 项拒绝整次写入。历史最多保留 150 项。
- 改变代理会销毁旧 WebView 并重建上下文，重载可见网页、重置后退栈，同时取消旧下载；不要把 `stopLoading()` 当作关闭既有 WebSocket 的充分条件。
- 应用代理只覆盖 WebView 和本应用普通下载，不承诺 DNS / WebRTC 隔离；不得据此宣传成全机 VPN 或匿名工具。

最低 Android 5.0 是本浏览器的构建下限，不代表所有网站都能在旧 WebView 运行。未来固件、Android API 和视频网站 DRM 的兼容性需要逐版验证，不做无限期保证。
