package com.lantern.tvbrowser;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.text.InputType;
import android.widget.*;
import com.lantern.net.SafeHttp;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.json.JSONArray;
import org.json.JSONObject;

/** Google's official limited-input device flow; no embedded OAuth or password collection. */
public final class GoogleSyncActivity extends Activity {
    private final ScheduledExecutorService io = Executors.newSingleThreadScheduledExecutor();
    private GoogleTokenStore secrets;
    private BrowserStore bookmarks;
    private TextView status;
    private volatile boolean dead, busy, loginActive;
    private volatile int loginGeneration;
    private volatile AlertDialog loginDialog;
    private String access = "";
    private long accessExpiry;
    private static final String TOKEN = "https://oauth2.googleapis.com/token";
    @Override public void onCreate(Bundle state) {
        super.onCreate(state); secrets = new GoogleTokenStore(this); bookmarks = new BrowserStore(this);
        LinearLayout column = new LinearLayout(this); column.setOrientation(1); column.setPadding(40, 28, 40, 28); column.setBackgroundColor(0xff10171d);
        ScrollView scroll = new ScrollView(this); scroll.addView(column); setContentView(scroll);
        TextView title = text("Google 账号与收藏同步", 26); column.addView(title);
        column.addView(text("使用手机完成 Google 授权，把灯塔收藏合并同步到自己的 Google Drive 应用数据。", 17));
        status = text("正在检查配置…", 18); status.setPadding(0,24,0,24); column.addView(status);
        add(column, "登录 Google（手机授权码）", () -> task(this::beginLogin));
        add(column, "合并同步收藏", () -> task(this::sync));
        add(column, "退出账号并撤销授权", this::confirmSignOut);
        add(column, "配置 Google OAuth 客户端", this::configure);
        add(column, "返回浏览器", this::finish);
        column.addView(text("同步范围：灯塔收藏。Chrome 书签、密码、历史和网站登录 Cookie 不属于此同步范围。", 15));
        task(this::showAccount);
    }
    private interface Work { void run() throws Exception; }
    private void task(Work work) {
        if (busy) { setStatus("操作进行中，请稍候"); return; }
        busy = true; io.execute(() -> { try { work.run(); } catch (Exception e) { setStatus(safeError(e)); } finally { busy = false; } });
    }
    private String safeError(Exception e) {
        String msg = e.getMessage();
        return msg != null && (msg.startsWith("HTTP ") || msg.startsWith("Google：") || msg.startsWith("请") || msg.startsWith("同步") || msg.startsWith("收藏") || msg.startsWith("Google 同步")) ? msg : "操作失败，请检查网络、客户端配置或账号授权；本机收藏已保留";
    }
    private JSONObject form(String endpoint, Map<String,String> values) throws Exception {
        StringBuilder out = new StringBuilder();
        for (Map.Entry<String,String> value : values.entrySet()) { if (out.length() > 0) out.append('&'); out.append(URLEncoder.encode(value.getKey(), "UTF-8")).append('=').append(URLEncoder.encode(value.getValue(), "UTF-8")); }
        Map<String,String> headers = new HashMap<>(); headers.put("Content-Type", "application/x-www-form-urlencoded");
        SafeHttp.Response response = SafeHttp.request(endpoint, "POST", out.toString().getBytes("UTF-8"), headers, 1024*1024);
        JSONObject json;
        try { json = new JSONObject(response.text()); } catch (Exception e) { response.requireSuccess(); throw e; }
        if (json.has("error")) return json;
        response.requireSuccess(); return json;
    }
    private Map<String,String> client() throws Exception {
        String id = bookmarks.preferences().getString("google_client_id", "");
        if (id.isEmpty()) throw new Exception("请先配置电视类型的 Google OAuth 客户端，并在 Google Cloud 启用 Drive API");
        Map<String,String> map = new HashMap<>(); map.put("client_id", id);
        String secret = secrets.get("client_secret");
        // TV/limited-input clients may be public and have no client secret.
        if (!secret.isEmpty()) map.put("client_secret", secret);
        return map;
    }
    private void showAccount() throws Exception {
        String email = secrets.get("email");
        setStatus(email.isEmpty() ? (bookmarks.preferences().getString("google_client_id", "").isEmpty() ? "待配置 Google OAuth 客户端" : "客户端已配置，请登录 Google") : "已登录：" + email);
    }
    private void beginLogin() throws Exception {
        if (loginActive) throw new Exception("Google：手机授权正在等待中");
        loginActive = true;
        try {
        final int generation = ++loginGeneration;
        Map<String,String> data = client(); data.remove("client_secret");
        data.put("scope", "openid email profile https://www.googleapis.com/auth/drive.appdata");
        JSONObject response = form("https://oauth2.googleapis.com/device/code", data);
        requireOAuth(response);
        String code = response.getString("device_code"), user = response.getString("user_code");
        String verify = response.getString("verification_url");
        if (verify.trim().isEmpty()) throw new Exception("Google：缺少授权验证地址");
        int interval = Math.max(5, response.optInt("interval", 5));
        long expires = System.currentTimeMillis() + Math.min(response.getLong("expires_in"), 1800) * 1000;
        runOnUiThread(() -> {
            if (dead) return;
            AlertDialog dialog = new AlertDialog.Builder(this).setTitle("在手机登录 Google")
                    .setMessage("在手机浏览器打开：\n" + verify + "\n\n输入授权码：\n" + user + "\n\n授权后本页会自动完成登录。")
                    .setNegativeButton("取消登录", (d,w) -> { ++loginGeneration; loginActive = false; }).create();
            dialog.setOnCancelListener(d -> { ++loginGeneration; loginActive = false; });
            loginDialog = dialog;
            dialog.show();
        });
        setStatus("等待手机授权…"); poll(code, interval, expires, generation);
        } catch (Exception error) { loginActive = false; throw error; }
    }
    private void poll(String code, int interval, long expires, int generation) {
        io.schedule(() -> {
            if (dead || generation != loginGeneration) return;
            if (System.currentTimeMillis() > expires) { loginActive = false; closeLoginDialog(); setStatus("授权码已过期，请重新登录"); return; }
            try {
                Map<String,String> data = client(); data.put("device_code", code); data.put("grant_type", "urn:ietf:params:oauth:grant-type:device_code");
                JSONObject result = form(TOKEN, data); String error = result.optString("error");
                if ("authorization_pending".equals(error)) { poll(code, interval, expires, generation); return; }
                if ("slow_down".equals(error)) { poll(code, interval + 5, expires, generation); return; }
                requireOAuth(result);
                if (dead || generation != loginGeneration) return;
                if (result.optString("refresh_token").isEmpty()) throw new Exception("Google：未返回长期授权，请重新授权");
                secrets.put("refresh", result.getString("refresh_token")); takeAccess(result);
                JSONObject identity = new JSONObject(authorized("https://openidconnect.googleapis.com/v1/userinfo", "GET", null, null).text());
                secrets.put("email", identity.optString("email", "Google 账号"));
                runOnUiThread(() -> {
                    if (loginDialog != null) { loginDialog.dismiss(); loginDialog = null; }
                });
                loginActive = false;
                showAccount();
            } catch (Exception e) { loginActive = false; closeLoginDialog(); setStatus(safeError(e)); }
        }, interval, TimeUnit.SECONDS);
    }
    private void requireOAuth(JSONObject result) throws Exception {
        String error = result.optString("error");
        if (!error.isEmpty()) {
            String known = error.matches("[a-z_]{1,60}") ? error : "authorization_failed";
            throw new Exception("Google：" + known + "，请核对客户端类型、授权范围或测试账号");
        }
    }
    private void takeAccess(JSONObject json) throws Exception { access = json.getString("access_token"); accessExpiry = System.currentTimeMillis() + Math.max(0, json.optLong("expires_in", 3600) - 90) * 1000; }
    private void refresh() throws Exception {
        if (!access.isEmpty() && System.currentTimeMillis() < accessExpiry) return;
        String token = secrets.get("refresh"); if (token.isEmpty()) throw new Exception("请先登录 Google");
        Map<String,String> data = client(); data.put("refresh_token", token); data.put("grant_type", "refresh_token");
        JSONObject result = form(TOKEN, data); requireOAuth(result); takeAccess(result);
    }
    private SafeHttp.Response authorized(String url, String method, byte[] data, String type) throws Exception {
        return authorized(url, method, data, type, null);
    }
    private SafeHttp.Response authorized(String url, String method, byte[] data, String type, Map<String,String> extra) throws Exception {
        refresh(); Map<String,String> headers = new HashMap<>(); headers.put("Authorization", "Bearer " + access);
        if (type != null) headers.put("Content-Type", type);
        if (extra != null) headers.putAll(extra);
        SafeHttp.Response result = SafeHttp.request(url, method, data, headers, 1024*1024); result.requireSuccess(); return result;
    }
    private void sync() throws Exception {
        if (bookmarks.isReadOnly()) throw new Exception("收藏数据版本不兼容，请更新浏览器");
        setStatus("正在合并同步收藏…");
        String ownName = syncFileName();
        String query = URLEncoder.encode("name contains 'lantern-bookmarks-v1' and trashed = false", "UTF-8");
        List<String> ids = new ArrayList<>();
        List<String> ownIds = new ArrayList<>();
        JSONArray merged = new JSONArray();
        Set<String> urls = new HashSet<>();
        String page = "";
        for (int pageNo = 0; pageNo < 10; pageNo++) {
            String endpoint = "https://www.googleapis.com/drive/v3/files?spaces=appDataFolder&q=" + query
                    + "&fields=nextPageToken,files(id,name)&pageSize=100";
            if (!page.isEmpty()) endpoint += "&pageToken=" + URLEncoder.encode(page, "UTF-8");
            JSONObject listing = new JSONObject(authorized(endpoint, "GET", null, null).text());
            JSONArray files = listing.optJSONArray("files");
            if (files != null) for (int i = 0; i < files.length(); i++) {
                JSONObject item = files.getJSONObject(i);
                String name = item.optString("name", "");
                if (!GoogleBookmarkSync.isManagedFileName(name)) continue;
                String file = item.optString("id", "");
                if (!file.matches("[A-Za-z0-9_-]+")) throw new Exception("同步文件标识无效");
                if (ids.size() >= 100) throw new Exception("云端同步副本过多，请在 Google Drive 应用数据中整理");
                ids.add(file);
                if (ownName.equals(name)) ownIds.add(file);
                String remote = authorized("https://www.googleapis.com/drive/v3/files/" + file + "?alt=media", "GET", null, null).text();
                GoogleBookmarkSync.appendRemote(merged, urls, remote);
            }
            page = listing.optString("nextPageToken", "");
            if (page.isEmpty()) break;
            if (pageNo == 9) throw new Exception("云端收藏文件过多，未更改本机收藏");
        }
        if (ids.size() >= 100 && ownIds.isEmpty()) throw new Exception("云端同步安装数已达上限，未更改本机收藏");
        JSONObject aggregate = new JSONObject().put("app", "com.lantern.tvbrowser")
                .put("schema", BrowserStore.SCHEMA).put("bookmarks", merged);
        // Validate and merge all remote snapshots before writing local bookmarks once.
        bookmarks.importBookmarks(aggregate.toString());
        byte[] content = bookmarks.exportBookmarks().getBytes(StandardCharsets.UTF_8);
        if (ownIds.isEmpty()) {
            createRemoteFile(ownName, content);
        } else {
            Collections.sort(ownIds);
            uploadRemoteFile(ownIds.get(0), content);
        }
        bookmarks.preferences().edit().putLong("google_last_sync", System.currentTimeMillis()).apply();
        setStatus("收藏合并同步完成 · " + bookmarks.entries("bookmarks").size() + " 项\n本机删除的收藏不会自动删除云端副本。");
    }

    private String syncFileName() throws Exception {
        android.content.SharedPreferences prefs = bookmarks.preferences();
        Object saved = prefs.getAll().get("google_sync_installation_id");
        String id = saved instanceof String ? (String) saved : "";
        if (!id.matches("[a-f0-9]{32}")) {
            id = UUID.randomUUID().toString().replace("-", "");
            if (!prefs.edit().putString("google_sync_installation_id", id).commit())
                throw new Exception("无法保存本机同步标识");
        }
        return GoogleBookmarkSync.fileNameFor(id);
    }

    private String createRemoteFile(String name, byte[] content) throws Exception {
        String boundary = "lantern" + Long.toHexString(System.nanoTime());
        byte[] metadata = new JSONObject().put("name", name)
                .put("parents", new JSONArray().put("appDataFolder")).toString().getBytes(StandardCharsets.UTF_8);
        byte[] body = multipart(boundary, metadata, content);
        String type = "multipart/related; boundary=" + boundary;
        JSONObject result = new JSONObject(authorized("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id", "POST", body, type).text());
        String id = result.optString("id", "");
        if (!id.matches("[A-Za-z0-9_-]+")) throw new Exception("云端文件创建失败");
        return id;
    }

    private void uploadRemoteFile(String id, byte[] content) throws Exception {
        // HttpURLConnection on older Android rejects PATCH; Google accepts this override.
        Map<String,String> headers = new HashMap<>();
        headers.put("X-HTTP-Method-Override", "PATCH");
        SafeHttp.Response result = authorized("https://www.googleapis.com/upload/drive/v3/files/" + id + "?uploadType=media", "POST", content, "application/json", headers);
        result.requireSuccess();
    }

    private static byte[] multipart(String boundary, byte[] metadata, byte[] content) throws Exception {
        byte[] prefix = ("--" + boundary + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] middle = ("\r\n--" + boundary + "\r\nContent-Type: application/json\r\n\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] suffix = ("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8);
        byte[] output = new byte[prefix.length + metadata.length + middle.length + content.length + suffix.length];
        int at = 0; System.arraycopy(prefix, 0, output, at, prefix.length); at += prefix.length;
        System.arraycopy(metadata, 0, output, at, metadata.length); at += metadata.length;
        System.arraycopy(middle, 0, output, at, middle.length); at += middle.length;
        System.arraycopy(content, 0, output, at, content.length); at += content.length;
        System.arraycopy(suffix, 0, output, at, suffix.length); return output;
    }
    private void confirmSignOut() {
        new AlertDialog.Builder(this).setTitle("退出 Google 账号")
                .setMessage("会清除本机保存的登录信息并尝试撤销 Google 授权。撤销可能同时影响同一 Google Cloud 项目中此账号授权的其他客户端；灯塔收藏不会删除。")
                .setPositiveButton("退出并撤销", (d, w) -> task(this::signOut))
                .setNegativeButton("取消", null).show();
    }

    private void signOut() throws Exception {
        ++loginGeneration; loginActive = false; closeLoginDialog();
        String token = secrets.get("refresh");
        access = ""; accessExpiry = 0;
        secrets.clearAccount();
        if (!token.isEmpty()) {
            try {
                String body = "token=" + URLEncoder.encode(token, "UTF-8");
                Map<String,String> headers = new HashMap<>();
                headers.put("Content-Type", "application/x-www-form-urlencoded");
                SafeHttp.Response result = SafeHttp.request("https://oauth2.googleapis.com/revoke", "POST", body.getBytes("UTF-8"), headers, 65536);
                result.requireSuccess();
            } catch (Exception e) {
                setStatus("本机已退出；Google 端撤销未完成，请在 Google 账号安全设置中移除此应用。收藏保留。");
                return;
            }
        }
        setStatus("已退出并撤销 Google 授权，本机收藏保留");
    }
    private void configure() {
        ++loginGeneration; loginActive = false; closeLoginDialog();
        LinearLayout box = new LinearLayout(this); box.setOrientation(1); box.setPadding(24,12,24,12);
        EditText id = new EditText(this); id.setHint("电视类型 OAuth Client ID"); id.setSingleLine(true); id.setText(bookmarks.preferences().getString("google_client_id", "")); box.addView(id);
        EditText secret = new EditText(this); secret.setHint("Client secret（留空则保留当前值）"); secret.setSingleLine(true); secret.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD); box.addView(secret);
        new AlertDialog.Builder(this).setTitle("Google Cloud 客户端").setView(box).setPositiveButton("保存", (d,w) -> task(() -> {
            String value = id.getText().toString().trim();
            if (!value.matches("[A-Za-z0-9._-]+\\.apps\\.googleusercontent\\.com")) throw new Exception("请填写正确的 OAuth Client ID");
            String entered = secret.getText().toString().trim();
            String old = bookmarks.preferences().getString("google_client_id", "");
            if (!old.equals(value)) { secrets.clearAccount(); secrets.clearClientSecret(); access = ""; accessExpiry = 0; }
            if (!entered.isEmpty()) secrets.put("client_secret", entered);
            if (!bookmarks.preferences().edit().putString("google_client_id", value).commit()) throw new Exception("无法保存 Google OAuth 客户端配置");
            showAccount();
        })).setNegativeButton("取消", null).show();
    }
    private void setStatus(String value) { runOnUiThread(() -> { if (!dead) status.setText(value); }); }
    private void closeLoginDialog() {
        runOnUiThread(() -> {
            AlertDialog dialog = loginDialog;
            loginDialog = null;
            if (dialog != null && dialog.isShowing()) dialog.dismiss();
        });
    }
    private TextView text(String value, int size) { TextView view = new TextView(this); view.setText(value); view.setTextSize(size); view.setTextColor(0xfff2f7fa); return view; }
    private void add(LinearLayout parent, String label, Runnable action) { Button button = new Button(this); button.setText(label); button.setTextSize(18); button.setOnClickListener(v -> action.run()); parent.addView(button,new LinearLayout.LayoutParams(-1,64)); }
    @Override public void onDestroy() { dead = true; loginActive = false; ++loginGeneration; io.shutdownNow(); super.onDestroy(); }
}
