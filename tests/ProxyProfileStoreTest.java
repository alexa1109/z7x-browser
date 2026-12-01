package com.lantern.tvproxy;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;
import java.util.Arrays;

/** Host-side persistence and recovery checks for imported proxy profiles. */
public final class ProxyProfileStoreTest {
    private static int checks;
    private static final String FIRST_ID = "0123456789abcdef";
    private static final String SECOND_ID = "fedcba9876543210";

    public static void main(String[] args) throws Exception {
        persistsAcrossStoreInstances();
        replacesConfigAtomically();
        restoresBackupAndRecoversOrphans();
        restoresMissingIndexAndRecoversOrphans();
        saveWithoutPrimaryKeepsBackup();
        recoversConfigFilesWithoutAnIndex();
        recoversOrphanFilesWhenIndexIsCorrupt();
        preservesUnrecoverableIndex();
        System.out.println("ProxyProfileStore: " + checks + " checks passed");
    }

    private static void persistsAcrossStoreInstances() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            ProxyProfileStore first = new ProxyProfileStore(fixture.root);
            first.save(Arrays.asList(profile(FIRST_ID, "First", "https://one.example/sub")));

            ProxyProfileStore.LoadResult loaded = new ProxyProfileStore(fixture.root).load();
            same(1, loaded.profiles.size());
            same("First", loaded.profiles.get(0).name);
            same("https://one.example/sub", loaded.profiles.get(0).source);

            new ProxyProfileStore(fixture.root).save(Arrays.asList(profile(FIRST_ID, "Renamed", "https://two.example/sub")));
            same("Renamed", new ProxyProfileStore(fixture.root).load().profiles.get(0).name);
            same("https://two.example/sub", new ProxyProfileStore(fixture.root).load().profiles.get(0).source);
            truth(new File(fixture.root, "profiles.json.bak").isFile());
        } finally {
            fixture.remove();
        }
    }

    private static void replacesConfigAtomically() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            ProxyProfileStore.Profile profile = profile(FIRST_ID, "First", "https://one.example/sub");
            ProxyProfileStore store = new ProxyProfileStore(fixture.root);
            store.save(Arrays.asList(profile));
            store.replaceConfig(profile, "proxies:\n  - name: refreshed\n".getBytes("UTF-8"));
            same("proxies:\n  - name: refreshed\n", fixture.read(FIRST_ID + ".yaml"));
            truth(!new File(fixture.root, FIRST_ID + ".yaml.update.bak").exists());
        } finally {
            fixture.remove();
        }
    }

    private static void restoresBackupAndRecoversOrphans() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            fixture.config(SECOND_ID);
            ProxyProfileStore store = new ProxyProfileStore(fixture.root);
            store.save(Arrays.asList(profile(FIRST_ID, "First", "https://one.example/sub")));
            store.save(Arrays.asList(
                    profile(FIRST_ID, "First", "https://one.example/sub"),
                    profile(SECOND_ID, "Second", "https://two.example/sub")));
            fixture.write("profiles.json", "{damaged index");

            ProxyProfileStore.LoadResult loaded = new ProxyProfileStore(fixture.root).load();
            same(2, loaded.profiles.size());
            same(FIRST_ID, loaded.profiles.get(0).id);
            same(SECOND_ID, loaded.profiles.get(1).id);
            truth(loaded.notice.contains("从备份恢复"));
            truth(loaded.notice.contains("找回 1 个未登记配置文件"));
            truth(new File(fixture.root, "profiles.json.corrupt").isFile());
            truth(new File(fixture.root, "profiles.json.bak").isFile());
            same(2, new ProxyProfileStore(fixture.root).load().profiles.size());
        } finally {
            fixture.remove();
        }
    }

    private static void restoresMissingIndexAndRecoversOrphans() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            fixture.config(SECOND_ID);
            ProxyProfileStore store = new ProxyProfileStore(fixture.root);
            store.save(Arrays.asList(profile(FIRST_ID, "First", "")));
            store.save(Arrays.asList(profile(FIRST_ID, "First", ""), profile(SECOND_ID, "Second", "")));
            truth(new File(fixture.root, "profiles.json").delete());

            ProxyProfileStore.LoadResult loaded = new ProxyProfileStore(fixture.root).load();
            same(2, loaded.profiles.size());
            truth(loaded.notice.contains("从备份恢复"));
            truth(new File(fixture.root, "profiles.json").isFile());
        } finally {
            fixture.remove();
        }
    }

    private static void recoversConfigFilesWithoutAnIndex() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            fixture.write("not-a-profile.yaml", "ignored");
            fixture.write(SECOND_ID + ".yaml.old", "ignored");

            ProxyProfileStore.LoadResult loaded = new ProxyProfileStore(fixture.root).load();
            same(1, loaded.profiles.size());
            same(FIRST_ID, loaded.profiles.get(0).id);
            same("", loaded.profiles.get(0).source);
            same(1, new ProxyProfileStore(fixture.root).load().profiles.size());
        } finally {
            fixture.remove();
        }
    }

    private static void saveWithoutPrimaryKeepsBackup() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            fixture.config(SECOND_ID);
            ProxyProfileStore store = new ProxyProfileStore(fixture.root);
            store.save(Arrays.asList(profile(FIRST_ID, "First", "")));
            store.save(Arrays.asList(profile(FIRST_ID, "First", ""), profile(SECOND_ID, "Second", "")));
            truth(new File(fixture.root, "profiles.json").delete());

            store.save(Arrays.asList(profile(FIRST_ID, "First", ""), profile(SECOND_ID, "Second", "")));
            truth(new File(fixture.root, "profiles.json.bak").isFile());
            fixture.write("profiles.json", "{damaged index");
            same(2, new ProxyProfileStore(fixture.root).load().profiles.size());
        } finally {
            fixture.remove();
        }
    }

    private static void recoversOrphanFilesWhenIndexIsCorrupt() throws Exception {
        Fixture fixture = new Fixture();
        try {
            fixture.config(FIRST_ID);
            String damaged = "[{damaged but preserve this data]";
            fixture.write("profiles.json", damaged);

            ProxyProfileStore.LoadResult loaded = new ProxyProfileStore(fixture.root).load();
            same(1, loaded.profiles.size());
            same(FIRST_ID, loaded.profiles.get(0).id);
            truth(loaded.notice.contains("原索引已保留"));
            same(damaged, fixture.read("profiles.json.corrupt"));
            same(1, new ProxyProfileStore(fixture.root).load().profiles.size());
        } finally {
            fixture.remove();
        }
    }

    private static void preservesUnrecoverableIndex() throws Exception {
        Fixture fixture = new Fixture();
        try {
            String damaged = "[{damaged but preserve this data]";
            fixture.write("profiles.json", damaged);
            fails(() -> new ProxyProfileStore(fixture.root).load());
            same(damaged, fixture.read("profiles.json"));
            fails(() -> new ProxyProfileStore(fixture.root).save(Arrays.asList(profile(FIRST_ID, "New", ""))));
            same(damaged, fixture.read("profiles.json"));
        } finally {
            fixture.remove();
        }
    }

    private static ProxyProfileStore.Profile profile(String id, String name, String source) {
        return new ProxyProfileStore.Profile(id, name, source);
    }

    private interface Work { void run() throws Exception; }

    private static void fails(Work work) throws Exception {
        checks++;
        try {
            work.run();
        } catch (Exception expected) {
            return;
        }
        throw new AssertionError("Expected operation to fail without changing stored data");
    }

    private static void same(Object expected, Object actual) {
        checks++;
        if (!expected.equals(actual)) throw new AssertionError("Expected <" + expected + "> but was <" + actual + ">");
    }

    private static void truth(boolean value) {
        checks++;
        if (!value) throw new AssertionError("Check " + checks + " failed");
    }

    private static final class Fixture {
        final File root;

        Fixture() throws Exception {
            root = Files.createTempDirectory("proxy-profile-store-").toFile();
        }

        void config(String id) throws Exception {
            write(id + ".yaml", "proxies:\n  - name: local\n");
        }

        void write(String name, String value) throws Exception {
            try (FileOutputStream out = new FileOutputStream(new File(root, name))) {
                out.write(value.getBytes("UTF-8"));
            }
        }

        String read(String name) throws Exception {
            return new String(Files.readAllBytes(new File(root, name).toPath()), "UTF-8");
        }

        void remove() {
            File[] files = root.listFiles();
            if (files != null) for (File file : files) file.delete();
            root.delete();
        }
    }
}
