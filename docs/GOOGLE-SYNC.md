# Google 账号与收藏同步

浏览器使用 Google 的电视和输入受限设备授权流程。登录在手机或电脑的浏览器中完成，灯塔浏览器不会索取 Google 密码，也不会在 WebView 中嵌入 Google 授权页。

同步仅保存灯塔收藏，数据位于当前账号 Google Drive 的应用私有目录 `appDataFolder`。各安装实例分别保存云端快照，按网址合并收藏；本地删除不会传播到其他设备。下载数据经格式校验后统一写入本地，合并上限为 200 条收藏、100 个安装快照。

这项授权用于灯塔收藏 API，不会自动登录网页或向网页分享登录 Cookie。普通网页能否登录取决于网站及设备 WebView，Google 可能拒绝嵌入式浏览器授权。本功能不提供 Chrome Sync、Chrome 收藏和密码迁移、历史记录或网站会话同步，也未接入 Firefox 账号和 Firefox Sync。

Google 授权和 Drive 同步走 Android 系统网络，浏览器仅作用于 WebView 的 HTTP/SOCKS 代理不覆盖此界面。如果当前网络无法访问 Google，请先连接设备上的系统 VPN。电脑仅用于首次创建 Cloud 配置，日常电视登录和同步不要求电脑开机。

## 首次配置

1. 创建或选择自己的 Google Cloud 项目，配置 OAuth 受众。仅本人自用且控制台提供 Personal 时，先按该页面显示的账号和变更限制核对资格；不要把 Google Cloud 项目所有者权限等同于 OAuth 授权资格。需要多个个人 Google 账号时选择 External，处于 Testing 状态时将这些账号加入测试用户。
2. 为该项目启用 Google Drive API。在 OAuth 数据访问配置中核对本应用所需权限：基本身份信息的 `openid`、`email`、`profile`，以及 `https://www.googleapis.com/auth/drive.appdata`。Google 的设备授权流程支持这些范围；不需要授予整个 Drive 的读写权限。
3. 在 Google Auth Platform 的“客户端”页面创建“电视和输入受限设备”（TVs and Limited Input devices）类型的 OAuth 客户端。不要用 Android、桌面或 Web 类型的客户端替代。保存控制台给出的客户端 ID 和客户端密钥。
4. External / Testing 项目请求了 Drive 权限，不能使用“仅基本身份信息”的豁免；测试授权及刷新令牌在 7 天后过期，需要重新登录。长期或多人使用按控制台提示配置发布与验证；授权也可能因用户撤销等原因失效。
5. 在灯塔浏览器打开“浏览工具 → 收藏与记录 → Google 账号与收藏同步 → 配置 Google OAuth 客户端”，填写客户端 ID 和该客户端的密钥。Google 的电视设备令牌轮询示例包含客户端密钥，控制台已签发时不要省略；界面允许留空不代表 Google 会接受缺少密钥的配置。密钥通过 Android Keystore 加密保存，不写入源码或备份；同一客户端留空会保留已存密钥，更换客户端 ID 会清除已保存账号及旧密钥。配置完成后可用遥控器上下键切换两个输入框和底部按钮；返回键取消，不会保存。
6. 选择“登录 Google（手机授权码）”，在手机或电脑打开 Google 返回的验证地址，输入电视显示的一次性代码，确认账号及 Drive 应用数据授权。不要分享设备代码或客户端密钥。
7. 选择“合并同步收藏”。另一台灯塔浏览器使用相同 Google 账号和相同 OAuth 客户端／应用身份配置，再执行合并。独立快照可以保留不同设备同时新增的收藏。

同步需要手动触发：各设备新增收藏后，选择“合并同步收藏”。目前没有后台定时同步；重新启动会恢复保存的账号，但不会自动发起云端请求。Google 账号与同步需要 Android 6.0 / API 23 或更高版本以加密保存凭据，基本浏览仍支持 Android 5.0。

如果 Google 返回 `unauthorized_client`、`access_denied` 或 `invalid_scope`，请检查客户端是否支持设备流程、当前账号是否在受众允许范围，以及项目是否启用了 Drive API。刷新令牌失效时，界面会提示重新登录。

退出登录先清除本机凭据，再向 Google 撤销授权。Google 也可能撤销同一 Cloud 项目中该账号授予其他 OAuth 客户端的授权。撤销请求若因网络失败，本机仍保持退出状态，可在 Google 账号安全设置中移除此应用。

## 验证范围

代码已编译，并在 Android 模拟器实际检查通过配置入口、两个输入框与底部按钮的遥控焦点路径及取消返回；测试未写入真实客户端配置。真实 Google 授权和 Drive 上传／下载仍需要配置所有者提供的 OAuth 客户端，并由允许的账号完成授权后验证；界面通过不代表这些云端流程已经通过。投影仪安装及真机遥控操作情况见本轮 [QA 记录](QA.md)。

账号令牌绑定设备的 Android Keystore，已排除在 Android 备份之外；重装或重置设备后可能需要重新登录。Drive 的 `appDataFolder` 对当前应用身份私有，不显示为普通用户文件；需要共享收藏的各安装实例应使用相同 OAuth 客户端配置。

官方说明：[OAuth 受众](https://support.google.com/cloud/answer/15549945)、[受限设备授权流程](https://developers.google.com/identity/protocols/oauth2/limited-input-device)、[Drive 应用数据](https://developers.google.com/workspace/drive/api/guides/appdata)。

客户端类型、权限范围和令牌请求参数按 Google 官方设备授权说明配置；受众选项及控制台具体界面以当前账号可用内容为准。
