package com.lantern.tvproxy;

import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/** Structural guard only. The destination client's core performs full validation. */
public final class ClashConfig {
    private static final Pattern YAML_KEY=Pattern.compile("(?m)^(?:proxies|proxy-groups|proxy-providers)[ \t]*:");
    private ClashConfig() {}
    public static void validate(byte[] bytes)throws Exception {
        String value=new String(bytes,StandardCharsets.UTF_8).trim();
        if(value.startsWith("\ufeff"))value=value.substring(1).trim();
        boolean valid=false;
        if(value.startsWith("{")){
            try{JSONObject json=new JSONObject(value);
                valid=json.opt("proxies") instanceof JSONArray||json.opt("proxy-groups") instanceof JSONArray||json.opt("proxy-providers") instanceof JSONObject;
            }catch(Exception ignored){}
        }else if(!value.startsWith("<")){valid=YAML_KEY.matcher(value).find();}
        if(!valid)throw new Exception("配置内容不像 Clash / Mihomo 配置；原配置已保留");
    }
}
