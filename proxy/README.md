# 灯塔代理 TV

This TV-first companion stores local Clash/Mihomo profile copies, imports them
by URL or file, refreshes the saved copy with bounded HTTP requests, and removes
the local copy. A failed download or invalid response leaves the previous copy
intact. Importing a URL into FlClash is a separate action; profiles saved in
FlClash are independent and must be updated or deleted in FlClash itself. It can
open the separately installed FlClash application to start VPN service. The
FlClash core is not bundled or modified.

Build with python scripts/build-proxy.py. Direct VPN control, FlClash profile
updates/deletion, node selection and subscription protocol conversion are not
implemented in this companion.
