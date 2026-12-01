package com.lantern.tvbrowser;

import android.content.Context;
import android.os.Build;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Device-local encrypted OAuth credentials, excluded from Android backups. */
final class GoogleTokenStore {
    private final Context context;
    GoogleTokenStore(Context context) { this.context = context; }
    private SecretKey key() throws Exception {
        if (Build.VERSION.SDK_INT < 23) throw new Exception("Google 同步需要 Android 6.0 及以上");
        KeyStore store = KeyStore.getInstance("AndroidKeyStore"); store.load(null);
        if (!store.containsAlias("lantern.google.v1")) {
            KeyGenerator generator = KeyGenerator.getInstance("AES", "AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder("lantern.google.v1", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
            generator.generateKey();
        }
        return (SecretKey) store.getKey("lantern.google.v1", null);
    }
    String get(String name) throws Exception {
        String raw = context.getSharedPreferences("google_secure", 0).getString(name, "");
        if (raw.isEmpty()) return "";
        String[] parts = raw.split(":", -1);
        if (parts.length != 2 || parts[0].isEmpty() || parts[1].isEmpty()) throw new Exception("本机授权数据损坏，请重新登录 Google");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)));
        return new String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), "UTF-8");
    }
    private String encrypt(String value) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding"); cipher.init(Cipher.ENCRYPT_MODE, key());
        return Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + ":" + Base64.encodeToString(cipher.doFinal(value.getBytes("UTF-8")), Base64.NO_WRAP);
    }
    void put(String name, String value) throws Exception {
        String data = encrypt(value);
        if (!context.getSharedPreferences("google_secure", 0).edit().putString(name, data).commit()) throw new Exception("无法保存授权");
    }
    void saveAccount(String refresh, String email) throws Exception {
        String encryptedRefresh = encrypt(refresh), encryptedEmail = encrypt(email);
        if (!context.getSharedPreferences("google_secure", 0).edit()
                .putString("refresh", encryptedRefresh).putString("email", encryptedEmail).commit())
            throw new Exception("无法保存 Google 授权，请重新登录");
    }
    void clearAccount() throws Exception {
        if (!context.getSharedPreferences("google_secure", 0).edit().remove("refresh").remove("email").commit())
            throw new Exception("无法清除本机 Google 授权");
    }
    void clearClientSecret() throws Exception {
        if (!context.getSharedPreferences("google_secure", 0).edit().remove("client_secret").commit())
            throw new Exception("无法清除旧 OAuth 客户端密钥");
    }
}
