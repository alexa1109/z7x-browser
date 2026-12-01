package com.lantern.tvproxy;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Durable storage for local subscription metadata and downloaded profiles. */
public final class ProxyProfileStore {
    private static final int MAX_INDEX = 1024 * 1024;
    private final File root;

    public static final class Profile {
        public final String id;
        public final String name;
        public final String source;

        public Profile(String id, String name, String source) {
            this.id = id;
            this.name = name;
            this.source = source;
        }
    }

    public static final class LoadResult {
        public final List<Profile> profiles;
        public final String notice;

        LoadResult(List<Profile> profiles, String notice) {
            this.profiles = Collections.unmodifiableList(profiles);
            this.notice = notice;
        }
    }

    public ProxyProfileStore(File root) {
        this.root = root;
    }

    public File configFile(Profile profile) {
        return new File(root, profile.id + ".yaml");
    }

    /** Replace one downloaded profile atomically, keeping the previous bytes on failure. */
    public void replaceConfig(Profile profile, byte[] data) throws Exception {
        if (profile == null || profile.id == null || !profile.id.matches("[a-f0-9]{16}")) {
            throw new IOException("配置标识格式无效");
        }
        if (data == null || data.length == 0) throw new IOException("配置内容为空");
        ensureRoot();
        File current = configFile(profile);
        if (!current.isFile()) throw new IOException("配置已不存在");
        File temporary = new File(root, profile.id + ".yaml.update");
        File backup = new File(root, profile.id + ".yaml.update.bak");
        boolean replaced = false;
        try {
            if (temporary.exists() && !temporary.delete()) throw new IOException("无法清理配置临时文件");
            write(temporary, data);
            if (backup.exists() && !backup.delete()) throw new IOException("无法清理配置备份");
            if (!current.renameTo(backup)) throw new IOException("无法备份原配置");
            if (!temporary.renameTo(current)) {
                backup.renameTo(current);
                throw new IOException("无法替换配置");
            }
            replaced = true;
        } finally {
            if (!replaced && !current.exists() && backup.exists()) backup.renameTo(current);
            temporary.delete();
            if (replaced) backup.delete();
        }
    }

    public LoadResult load() throws Exception {
        ensureRoot();
        File index = indexFile();
        File backup = backupFile();
        JSONArray data;
        String recoveryNotice = "";
        if (index.isFile()) {
            try {
                data = readIndex(index);
            } catch (Exception primaryError) {
                if (!backup.isFile()) {
                    List<Profile> recovered = recoverConfigs();
                    if (!recovered.isEmpty()) {
                        File preserved = nextCorruptIndexFile();
                        if (!index.renameTo(preserved)) {
                            throw new IOException("无法保留损坏的索引，原文件已保留", primaryError);
                        }
                        try {
                            save(recovered);
                        } catch (Exception recoveryError) {
                            if (!index.exists()) preserved.renameTo(index);
                            throw new IOException("无法登记找回的本地配置，损坏索引已保留", recoveryError);
                        }
                        return new LoadResult(recovered, "配置索引损坏；原索引已保留；找回 " + recovered.size() + " 个本地配置");
                    }
                    throw new IOException("配置索引格式无效，原始文件已保留", primaryError);
                }
                try {
                    data = readIndex(backup);
                } catch (Exception backupError) {
                    primaryError.addSuppressed(backupError);
                    throw new IOException("配置索引和备份文件均无效，两份文件均已保留", primaryError);
                }
                File preserved = nextCorruptIndexFile();
                if (!index.renameTo(preserved)) {
                    throw new IOException("无法保留损坏的索引，原文件已保留", primaryError);
                }
                try {
                    restoreIndex(backup, index);
                } catch (Exception restoreError) {
                    if (!index.exists()) preserved.renameTo(index);
                    throw new IOException("配置索引恢复失败，原始文件已保留", restoreError);
                }
                recoveryNotice = "已从备份恢复索引，损坏的索引已保留";
            }
        } else if (backup.isFile()) {
            data = readIndex(backup);
            restoreIndex(backup, index);
            recoveryNotice = "已从备份恢复索引";
        } else {
            List<Profile> recovered = recoverConfigs();
            if (!recovered.isEmpty()) save(recovered);
            return new LoadResult(recovered, recovered.isEmpty() ? "暂无配置" : "已恢复本地配置文件");
        }

        List<Profile> profiles = new ArrayList<>();
        Set<String> knownIds = new HashSet<>();
        int invalid = 0;
        int missing = 0;
        for (int i = 0; i < data.length(); i++) {
            JSONObject item = data.optJSONObject(i);
            if (item == null) {
                invalid++;
                continue;
            }
            String id = item.optString("id", "");
            if (!id.matches("[a-f0-9]{16}")) {
                invalid++;
                continue;
            }
            Profile profile = new Profile(id, item.optString("name", "配置"), item.optString("source", ""));
            if (!configFile(profile).isFile()) {
                missing++;
                continue;
            }
            profiles.add(profile);
            knownIds.add(id);
        }
        List<Profile> orphans = recoverConfigs();
        int recoveredCount = 0;
        for (Profile orphan : orphans) {
            if (knownIds.add(orphan.id)) {
                profiles.add(orphan);
                recoveredCount++;
            }
        }
        String notice = profiles.isEmpty() && data.length() == 0 ? "暂无配置" : "已加载 " + profiles.size() + " 个配置";
        if (missing > 0 || invalid > 0) {
            notice += "；索引异常 " + invalid + " 项，配置文件缺失 " + missing + " 项（原文件已保留）";
        }
        if (recoveredCount > 0) {
            notice += "；找回 " + recoveredCount + " 个未登记配置文件";
            save(profiles);
        }
        if (!recoveryNotice.isEmpty()) notice = recoveryNotice + "；" + notice;
        return new LoadResult(profiles, notice);
    }

    public void save(List<Profile> profiles) throws Exception {
        ensureRoot();
        File index = indexFile();
        File temporary = new File(root, "profiles.json.tmp");
        File backup = backupFile();
        JSONArray data = new JSONArray();
        for (Profile profile : profiles) {
            if (profile == null || profile.id == null || !profile.id.matches("[a-f0-9]{16}")) {
                throw new IOException("配置标识格式无效");
            }
            data.put(new JSONObject().put("id", profile.id).put("name", profile.name).put("source", profile.source));
        }
        if (index.isFile()) readIndex(index);

        if (temporary.exists() && !temporary.delete()) throw new IOException("无法清理临时索引");
        write(temporary, data.toString().getBytes("UTF-8"));
        if (index.exists()) {
            if (backup.exists() && !backup.delete()) {
                temporary.delete();
                throw new IOException("无法清理旧索引备份");
            }
            if (!index.renameTo(backup)) {
                temporary.delete();
                throw new IOException("无法备份现有配置索引");
            }
        }
        if (!temporary.renameTo(index)) {
            if (backup.exists() && !index.exists()) {
                try { restoreIndex(backup, index); } catch (Exception ignored) { }
            }
            if (!index.exists() && backup.exists()) {
                throw new IOException("无法保存索引；旧索引仍保存在备份文件");
            }
            temporary.delete();
            throw new IOException("无法保存配置索引；原配置已恢复");
        }
    }

    private JSONArray readIndex(File file) throws Exception {
        try {
            return new JSONArray(read(file, MAX_INDEX));
        } catch (JSONException e) {
            throw new IOException("配置索引格式无效", e);
        }
    }

    private void restoreIndex(File source, File destination) throws Exception {
        File temporary = new File(root, "profiles.json.restore.tmp");
        if (temporary.exists() && !temporary.delete()) throw new IOException("无法清理索引恢复临时文件");
        write(temporary, read(source, MAX_INDEX).getBytes("UTF-8"));
        if (!temporary.renameTo(destination)) {
            temporary.delete();
            throw new IOException("无法写入恢复的索引");
        }
    }

    private File nextCorruptIndexFile() {
        File candidate = new File(root, "profiles.json.corrupt");
        int suffix = 1;
        while (candidate.exists()) candidate = new File(root, "profiles.json.corrupt." + suffix++);
        return candidate;
    }

    private List<Profile> recoverConfigs() {
        List<Profile> recovered = new ArrayList<>();
        File[] files = root.listFiles();
        if (files == null) return recovered;
        for (File file : files) {
            String name = file.getName();
            if (file.isFile() && name.matches("[a-f0-9]{16}\\.yaml")) {
                recovered.add(new Profile(name.substring(0, 16), "已恢复的本地配置", ""));
            }
        }
        Collections.sort(recovered, (left, right) -> left.id.compareTo(right.id));
        return recovered;
    }

    private void ensureRoot() throws IOException {
        if (!root.isDirectory() && !root.mkdirs() && !root.isDirectory()) {
            throw new IOException("无法访问配置存储目录");
        }
    }

    private File indexFile() { return new File(root, "profiles.json"); }
    private File backupFile() { return new File(root, "profiles.json.bak"); }

    private static String read(File file, int limit) throws Exception {
        try (InputStream in = new FileInputStream(file); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] block = new byte[8192];
            int count;
            while ((count = in.read(block)) != -1) {
                if (out.size() + count > limit) throw new IOException("配置索引超过大小限制");
                out.write(block, 0, count);
            }
            return new String(out.toByteArray(), "UTF-8");
        }
    }

    private static void write(File file, byte[] data) throws Exception {
        try (FileOutputStream out = new FileOutputStream(file)) {
            out.write(data);
            out.flush();
            out.getFD().sync();
        }
    }
}
