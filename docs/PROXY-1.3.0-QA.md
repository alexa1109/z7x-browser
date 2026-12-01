# 灯塔代理 TV 1.3.0 验收记录

日期：2026-11-28。范围：代理配置管理器；实体投影仪与真实订阅连接由设备验收另行记录。

## 构建与环境

- `python scripts/build-proxy.py` 构建 1.3.0 / code 11，APK v1、v2、v3 签名与 zipalign 检查通过。
- APK：`dist/Lantern-Proxy-TV-v1.3.0.apk`。
- SHA-256：`32048ac8a72439040b6537e13defe590e8f3f4fe4f4499bc54d2fa58a42fc0a2`。
- 已安装至 Android 9 / API 28 / x86_64 模拟器 `emulator-5584`；测试需要该可丢弃模拟器的 adb root 读取本测试数据，未对实体投影仪执行 root。

## 检查结果

`powershell -ExecutionPolicy Bypass -File scripts/test.ps1 -Offline`：619 项主机检查通过，其中 29 项覆盖 URL / Clash 深链规范化、query 编码保留、IPv6、错误输入不暴露原地址，以及 Clash JSON / YAML 的结构检查。服务器 JSON 错误响应与 HTML 错页不会被直接当作配置保存。此结构检查不能替代目标客户端内核的完整配置校验。

`python scripts/proxy-profile-ui-smoke.py --serial emulator-5584`：13 项 UI 回归通过；原始结果位于 `build/device-checks/proxy-profile-ui-result.json`，包含本次实际安装 APK 的 SHA-256。

1. URL 导入后配置文件与索引落盘。
2. 通过 Clash Meta 深链重复导入相同 URL，复用原配置 ID 并写入新内容。
3. 进程冷启动后已导入配置保留。
4. 选中配置 ID 跨进程持久保存。
5. 无效地址编辑不改原订阅元数据。
6. 无效配置响应不改原文件字节。
7. 有效编辑更新名称、地址和配置内容。
8. 更新请求使用新保存的地址。
9. 更新后配置文件包含新内容。
10. HTTP 404 不改旧配置字节。
11. 实际安装的 FlClash 收到深链并进入前台。
12. 返回管理器后固定系统状态不把交付订阅误报为 VPN 生效。
13. 删除配置后索引中移除对应记录。

初次扩大回归时，第三方 Flutter 页面尝试请求故意返回 404 的测试订阅，uiautomator 未能稳定进入 idle；该运行没有记录为通过。最终测试用前台窗口包名确认交付后，在模拟器停止 FlClash 并返回管理器继续测试。13 项通过结果不依赖第三方页面空闲事件，也不代表 FlClash 已确认导入或连接了 VPN。

## 生效范围与待验收项

导入后提供客户端交付入口；支持常见 FlClash / Clash Meta / Clash 包名和三种 install-config scheme。远程订阅下载得到的当前副本也可通过系统文件选择器导出，供客户端文件导入。FlClash 存储的 profile 与管理器副本独立，更新或删除客户端 profile 仍需在客户端完成；重复交付可能新增客户端 profile。

本机 `resolve-activity` 确认安装的 FlClash 暴露 `com.follow.clash.action.START` / `QuickActionActivity`。管理器只有在该 action 可解析时才请求启动，并提示它使用的是 FlClash 内已选中的配置。其他客户端或旧版本改为打开客户端手动连接。系统 VPN 授权由 Android 提供。

页面使用当前应用网络的 VPN transport 状态显示连接情况，不能据此判定具体节点、订阅配置或目标网站是否可达。真实订阅在线更新、节点连通性、系统 VPN 授权、实际 START 启动、SAF 导出文件后在第三方客户端完整导入，以及实体 Z7X 固件仍需单独验收。测试报告使用本地合成订阅，不包含用户订阅令牌或节点。
