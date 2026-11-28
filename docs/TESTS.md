# 自动化测试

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
BrowserStore: 435 checks passed
ProxyProfileStore: 33 checks passed
```

## 范围

- BrowserTabsTest：首次安装时干净创建空白标签、标签恢复与选中项边界、损坏数据副本保留、标签数上限与非法 URL 写入拦截。
- HomeShortcutsTest：默认入口、添加 / 编辑 / 删除 / 排序、8 项上限、异常偏好恢复，以及从网页标题生成不超长、不拆分 Unicode 字符的快捷入口名称。
- GoogleBookmarkSyncTest：云端快照名称校验、旧版副本兼容、并发安装的收藏合并与无效数据拒绝。

- `UrlUtilsTest`：中文搜索、域名与国际化域名、局域网 IP/端口、IPv6、输入归一化、危险协议转搜索、无效地址和显示域名。
- `BrowserStoreTest`：收藏新增/更新/删除、标题长度、历史保留上限、收藏满额不淘汰、合并超额时不写入、一次完整合并写入、重复项、备份往返、损坏数据原文及恢复副本保留、不兼容数据版本只读、并发新增与导入不丢失数据。
- `ProxyProfileStoreTest`：跨实例持久化、索引备份与损坏恢复、孤立 YAML 找回、无索引时的恢复，以及无法恢复时保留并拒绝覆盖损坏索引。

这些检查在 JVM 中执行，使用 `tests/store-stubs` 下的最小 Android `Context` / `SharedPreferences` 替身。替身不在 `app/src`，不进入 APK；生产应用仍使用 Android 系统 `SharedPreferences` 和 `org.json`。测试输出位于忽略提交的 `build/host-tests`。

宿主机测试不验证 WebView 绘制、遥控器按键路由、软键盘、视频、真实代理网络或特定固件。设备与模拟器验证见 `QA.md`，交付前仍需在真实极米 Z7X 上检查安装和遥控操作。

## 固定测试依赖

`scripts/test.ps1` 首次运行会从 Maven Central 获取 JSON-java `20240303`，写入 `.toolchain/libraries/json-test.jar`。之后每次运行均验证 SHA-256，不执行未经校验的缓存。

```text
Source: https://repo.maven.apache.org/maven2/org/json/json/20240303/json-20240303.jar
SHA-256: 3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed
```

该 JAR 仅服务宿主机测试，不是浏览器运行时依赖。测试脚本不会修改构建依赖或应用源码。
