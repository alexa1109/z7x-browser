# 灯塔代理 TV

The browser now uses **FlClash · 订阅与 VPN** as its main network entry.
Manage subscriptions and connect VPN in FlClash itself. This companion is
optional and appears only under the browser's advanced compatibility section
as **兼容旧版 · 查看本地订阅副本**. Existing companion data is preserved.
See [the browser network guide](../docs/FLCLASH-NETWORK.md).

This TV-first companion stores local Clash/Mihomo profile copies, imports them
by URL or file, refreshes the saved copy with bounded HTTP requests, and removes
the local copy. HTTP(S) URLs and Clash / Clash Meta / FlClash install-config
links are accepted. Reimporting the same normalized URL updates its existing
record and selects it; query parameters and token encoding are preserved.
Remote subscriptions are also refreshed by an Android JobScheduler task every
six hours when a network is available; the manager has an immediate refresh-all
action. The scheduled task updates only the saved local copy and keeps the
previous bytes when a request or validation fails.
The selection survives process restart. A failed download or invalid response
leaves the previous copy intact.

Validation checks the basic document structure; it does not validate every
protocol or core-specific constraint. A downloaded copy or successful handoff
does not establish that FlClash accepted the configuration, selected it, or
connected successfully. Client acceptance and real site access need separate
checks; their current status is recorded in [QA](../docs/QA.md).

After a new import, choose the offered client handoff, confirm the import in
the client, select that profile there, and connect VPN. The app checks common
FlClash / Clash Meta / Clash package names and three import-link schemes.
Any saved copy, including an updated remote subscription, can also be exported
through the system file picker and imported into the client. A file import has
no automatic subscription refresh.

Client profiles are independent: update or delete those inside the client.
Repeated handoff may create another client profile; the companion does not
claim it updates the client's existing profile. On FlClash versions exposing
the public Android START action, the connection button requests VPN startup
using the profile already selected in FlClash and leaves system authorization
to Android. Other versions open the client for manual connection.

The status label checks whether this app's current system network uses VPN;
it does not infer which profile or node is selected, or verify site access.
Tokens, URLs, and profile bodies are excluded from diagnostics. The FlClash
core is separately installed and is not bundled or modified.

Build with python scripts/build-proxy.py. Direct core control, client profile
updates/deletion, node selection and subscription protocol conversion are not
implemented in this companion.
