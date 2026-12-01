# 真实按住方向键的独立 QA

本 runner 用 `Instrumentation.sendKeySync` 发送一次真实 `ACTION_DOWN`，以 `SystemClock.sleep` 保持，再发送对应 `ACTION_UP`，不使用 `adb input keyevent --longpress`。它不添加生产测试接口，不修改导航设置、系统或 VPN，不读取订阅、账号或密钥。只读反射应用自有 `RemoteWebView` 字段记录光标位置；用鼠标 hover 事件复位 fixture 起点。

**只用于受控 fixture。启动 instrumentation 会停止并重启目标应用进程，且 runner 会重置目标 Activity 的当前任务。** 先保存正在编辑的内容；执行者需先将浏览器切换为光标模式，记录原模式，完成后恢复。runner 本身不改变保存的导航模式。fixture 正常导航仍会使用生产浏览器的标签页/历史机制；这不是无痕测试。

## 构建

```powershell
python scripts/build-key-hold-qa.py --target-apk dist/Z7X-Browser-v1.3.4.apk
```

复用现有 `.toolchain` 和 `signing/z7x-release.jks`，不生成新密钥、不输出密码。同签名允许对非 debuggable 的正式目标包执行 instrumentation，无需 root。脚本比较 QA APK 与指定目标 APK 的签名证书；安装到设备的浏览器也必须是该签名，否则 Android 拒绝。脚本仅构建，既不安装也不运行。产物在已忽略的 `build/key-hold-qa/Lantern-KeyHold-QA.apk`，不得提交或发布此 QA APK。

## 人工执行步骤

以下命令仅作操作说明，开发此 runner 时未执行。使用实际设备 serial 和电脑局域网地址；仅在受控 fixture 页运行。

1. 保存当前网页工作，记下原导航模式并切换光标；关闭可能遮挡浏览器的系统弹窗。
2. 在电脑启动只提供本目录的 fixture 服务：

   ```powershell
   python -m http.server 8766 --bind 0.0.0.0 --directory tests/android-hold
   ```

3. 在另一终端安装 QA APK 并运行：

   ```powershell
   adb -s DEVICE_SERIAL install -r build/key-hold-qa/Lantern-KeyHold-QA.apk
   adb -s DEVICE_SERIAL shell am instrument -w -r -e fixture_ack true -e fixture_url http://COMPUTER_LAN_IP:8766/key-hold-fixture.html -e run_id hold-001 -e hold_ms 600 -e settle_ms 350 com.lantern.tvbrowser.keyholdqa/.KeyHoldInstrumentation
   ```

4. 根据 `output_dir` 拉取截图和 JSON，示例：

   ```powershell
   adb -s DEVICE_SERIAL pull /sdcard/Android/data/com.lantern.tvbrowser/files/key-hold-qa/hold-001 build/device-checks/key-hold-001
   ```

5. 检查 `passed`、JSON 子项与截图；恢复原模式和网页。需要移除工具时只卸载 QA 包 `com.lantern.tvbrowser.keyholdqa`，不要卸载浏览器。

## Extras 与结果解释

| Extra | 默认值 / 限制 |
| --- | --- |
| center_hold | false；可选 true，在方向测试后增加真实中心键长按及跨对话框 repeat / UP 检查 |
| `fixture_ack` | 必须为字符串 `true`，确认只操作 fixture 和重启影响 |
| `fixture_url` | 必填 HTTP(S)，路径必须是 `/key-hold-fixture.html`，禁止用户信息、query、fragment；页面还必须具有本 fixture 的 JS 标记 |
| `run_id` | 默认时间戳；1–64 个 ASCII 字母、数字、`_` 或 `-`；已有目录会拒绝覆盖 |
| `hold_ms` | 600；范围 550–900 ms |
| `settle_ms` | 350；范围 200–3000 ms |
| `load_timeout_ms` | 20000；范围 3000–60000 ms |

短按 35 ms 的目标位移为 2 个物理像素；短按和长按均记录 before/after/settled，检查松开后位置、滚动值不再变化，方向位与运动回调已清空。v2 在注入 DOWN 前启动 UI Handler 只读观察器，每 16 ms 采样；采样不调用 runOnMainSync 或等待 UI idle，以实际处理 DOWN 的 moveStartedAt 为时间零点。注入线程按这个时间零点保持默认 600 ms 再发送真实 UP；JSON 同时记录注入、sendKeySync 返回及 UI 观察时间，便于辨别注入等待与调度延迟。

加速验证先要求 220 ms 阈值前（采样截止 200 ms）光标保持首次 2 px 位移，再比较 250–350 ms 与 hold_ms - 150 至 hold_ms - 50 的实际速度，后期必须超过早期 8%，并且没有触达边界。端点必须落在目标 ±20 ms 内，实际窗口长为 80–140 ms；首次观察须在 40 ms 内，任意观察间隔不超过 50 ms，阈值前至少 6 次观察且覆盖不少于 100 ms。松开观察须落在目标时长 -20 至 +60 ms 内，最后一次仍按住的观察不得早于目标时长 -40 ms。缺样、超时或窗口偏移会写入 timing_status: invalid 和 timing_issues，并令 passed 为 false；这不能解释为产品加速失败，也不能声明通过。调度有效但阈值前提前移动或后期速度未提高，属于行为验证失败。发生边界截断同样为未通过/不确定；可缩短 hold_ms 或使用更宽的显示范围。

可选中心键专项：在 instrumentation 命令加入 -e center_hold true。第一组注入一次 CENTER DOWN、持续 1500 ms、真实 UP。第二组在 DOWN 后 500 ms 注入 repeat 1 + FLAG_LONG_PRESS，1000 / 1250 ms 注入 repeat 2 / 3，1500 ms UP；注入在独立线程按绝对 uptime 调度，Accessibility 读取不会延后 UP。中心键时长必须在 1480–1600 ms，显式 repeat 注入不得偏离计划超过 60 ms。两个阶段都必须在 UP 前读到根“浏览工具”，UP 后至少 4 次带输入焦点的根菜单观察且持续至少 400 ms，期间不允许出现子分组标题，fixture 全页面 click 计数不得增加。只读 UiAutomation 标题和焦点，不反射窗口。缺失观察、注入迟到或菜单被误选均保留 JSON / 截图并失败；每阶段完成后仅以 BACK 关闭本应用对话框，不更改导航模式。默认不开启，不影响原方向键专项。若设备 Accessibility 无法及时返回标题/焦点，结果不能当作通过。

v4 中心键观察器启用 FLAG_RETRIEVE_INTERACTIVE_WINDOWS，枚举 UiAutomation.getWindows()，按窗口 ID 获取并刷新 root，仅以真实 isFocused 窗口的菜单标题和输入焦点判定通过；JSON 保存每个窗口的 ID、layer、active、focused、刷新状态及本应用标题/焦点。不再只依赖 getRootInActiveWindow，因为它在同进程 instrumentation 弹出 Dialog 后可能仍返回旧 Activity 的 WebView root。每组注入前必须确认真实窗口焦点位于 WebView 且没有本应用对话框；BACK 后也通过窗口列表确认关闭，否则停止后续输入。测试失败的截图不会被当作焦点通过的替代证据。

无需设备的确定性分析器检查（不安装、不调用 ADB）：

    .toolchain/jdk/bin/javac.exe -d build/key-hold-qa/unit tests/android-hold/HoldTiming.java tests/android-hold/unit/HoldTimingTest.java
    .toolchain/jdk/bin/java.exe -cp build/key-hold-qa/unit com.lantern.tvbrowser.keyholdqa.HoldTimingTest

截图为 `before.png`、`after.png`、`settled.png` 及 `hold-` 前缀版本。只有成功加载且确认 fixture、且目标处于 cursor 模式后才发送方向键或截图；异常也会尝试释放按键。若系统弹窗、厂商 instrumentation 限制或窗口焦点异常干扰，结果为失败，需按实际原因排查。本测试不能证明全部网页按钮、嵌套滚动、视频或 VPN 正常。
