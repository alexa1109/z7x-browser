package com.lantern.tvproxy;

/** Token-preserving URL identity and Clash deep-link interoperability checks. */
public final class SubscriptionLinkTest {
    private static int checks;
    public static void main(String[] args) throws Exception {
        same("https://example.com/sub?token=a%2Bb&empty=&x=1", SubscriptionLink.normalize(" HTTPS://EXAMPLE.COM:443/sub?token=a%2Bb&empty=&x=1#label "));
        same("http://example.com/", SubscriptionLink.normalize("http://EXAMPLE.com:80"));
        same("https://example.com:8443/", SubscriptionLink.normalize("https://example.com:8443"));
        same("http://[::1]:8123/sub", SubscriptionLink.normalize("http://[::1]:8123/sub"));
        String secret="https://example.com/sub?token=a%2Bb&x=a+b&escaped=%26%3D";
        for(String scheme:SubscriptionLink.SCHEMES) {
            String link=SubscriptionLink.installUri(scheme,secret);
            same(secret,SubscriptionLink.normalize(link));
            same(secret,SubscriptionLink.normalize(link+"&name=TV"));
        }
        reject("https://user:secret@example.com/sub");
        reject("https:///missing-host?token=secret");
        reject("file:///etc/secret");
        reject("javascript:secret");
        reject("clash://delete-profile?url=https%3A%2F%2Fexample.com");
        reject("clash://install-config?url=https%3A%2F%2Fexample.com&url=https%3A%2F%2Fother.com");
        reject("clash://install-config?url=%ZZsecret");
        reject("clash://install-config?url=file%3A%2F%2F%2Fsecret");
        reject("https://example.com:99999/sub?token=secret");
        config("proxies:\n  - name: QA\n",true);
        config("proxy-providers:\n  QA: {}\n",true);
        config("{\"proxies\":[]}",true);
        config("{\"proxy-providers\":{}}",true);
        config("\ufeffproxies: []",true);
        config("{\"error\":\"token expired\"}",false);
        config("<html>proxies: []</html>",false);
        config("# proxies: sample\nerror: unavailable",false);
        config("{\"proxies\":\"invalid\"}",false);
        config("{\"proxies\":",false);
        System.out.println("SubscriptionLink: "+checks+" checks passed");
    }
    private static void same(String expected,String actual) {checks++;if(!expected.equals(actual))throw new AssertionError("Subscription identity changed");}
    private static void reject(String value)throws Exception {
        checks++;
        try{SubscriptionLink.normalize(value);}catch(Exception expected){
            if(expected.getMessage().contains("secret")||expected.getMessage().contains(value))throw new AssertionError("Error exposed source");
            return;
        }
        throw new AssertionError("Invalid subscription accepted");
    }
    private static void config(String value,boolean valid)throws Exception {
        checks++;
        try{ClashConfig.validate(value.getBytes("UTF-8"));}catch(Exception error){if(!valid)return;throw new AssertionError("Valid structure rejected");}
        if(!valid)throw new AssertionError("Error response accepted as configuration");
    }
}
