package com.lantern.tvproxy;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import com.lantern.net.SafeHttp;
import java.io.*;
import java.net.URL;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

/** TV-first local profile manager. FlClash remains the separately licensed VPN core. */
public final class ProxyActivity extends Activity {
    private static final int MAX_CONFIG = 16 * 1024 * 1024;
    private static final int EXPORT_FILE = 43;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final List<Profile> profiles = new ArrayList<>();
    private File root;
    private LinearLayout rows;
    private TextView status;
    private int selected = -1;
    private String pendingExportId;
    private static final class Profile {
        String id, name, source;
        Profile(String id, String name, String source) { this.id=id; this.name=name; this.source=source; }
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state); root = new File(getFilesDir(), "profiles"); root.mkdirs();
        LinearLayout page = new LinearLayout(this); page.setOrientation(1); page.setPadding(40,24,40,24); page.setBackgroundColor(0xff10171d);
        ScrollView scroll = new ScrollView(this); scroll.addView(page); setContentView(scroll);
        TextView title = text("灯塔代理 TV", 28); page.addView(title);
        page.addView(text("导入、更新和删除 Clash / Clash Meta 配置。VPN 由 FlClash 提供。",16));
        status = text("",17); page.addView(status);
        button(page,"添加订阅 URL",v->addUrl()); button(page,"导入配置文件",v->pickFile());
        button(page,"更新选中配置",v->updateSelected()); button(page,"删除选中配置",v->deleteSelected());
        button(page,"在 FlClash 导入选中订阅",v->sendSelectedSubscription());
        button(page,"导出本地配置供 FlClash 导入",v->exportSelectedFile());
        button(page,"打开 FlClash 连接 VPN",v->openFlClash()); button(page,"返回浏览器",v->finish());
        rows = new LinearLayout(this); rows.setOrientation(1); page.addView(rows); load();
    }
    private TextView text(String s,int size) { TextView v=new TextView(this); v.setText(s); v.setTextSize(size); v.setTextColor(0xfff2f7fa); v.setPadding(0,12,0,12); return v; }
    private void button(LinearLayout parent,String name,View.OnClickListener listener) { Button b=new Button(this); b.setText(name); b.setTextSize(18); b.setMinHeight(64); b.setOnClickListener(listener); parent.addView(b,new LinearLayout.LayoutParams(-1,72)); }
    private void say(String s) { runOnUiThread(()->status.setText(s)); }
    private void error(Exception e) { String m=e.getMessage(); say(m!=null && m.startsWith("HTTP ") ? "订阅更新失败（"+m+"），原配置已保留" : m!=null && (m.startsWith("配置")||m.startsWith("文件")||m.startsWith("地址")) ? m : "操作失败，请检查网络或配置格式；原配置已保留"); }
    private File index() { return new File(root,"profiles.json"); }
    private File config(Profile p) { return new File(root,p.id+".yaml"); }
    private void load() {
        profiles.clear();
        try { if(index().exists()) { JSONArray a=new JSONArray(read(index(),1024*1024)); for(int i=0;i<a.length();i++){JSONObject o=a.getJSONObject(i); String id=o.getString("id"); if(id.matches("[a-f0-9]{16}")&&config(new Profile(id,""," ")).isFile()) profiles.add(new Profile(id,o.optString("name","配置"),o.optString("source","")));} } }
        catch(Exception ignored) { profiles.clear(); }
        selected=profiles.isEmpty()?-1:Math.max(0,Math.min(selected,profiles.size()-1)); render(); say(profiles.isEmpty()?"暂无配置":"已加载 "+profiles.size()+" 个配置");
    }
    private void persist() throws Exception {
        JSONArray a=new JSONArray(); for(Profile p:profiles) a.put(new JSONObject().put("id",p.id).put("name",p.name).put("source",p.source));
        File tmp=new File(root,"profiles.json.part"); write(tmp,a.toString().getBytes("UTF-8"));
        if(!tmp.renameTo(index())) throw new Exception("配置已导入，但无法保存配置索引");
    }
    private void render() { if(rows==null)return; rows.removeAllViews(); for(int i=0;i<profiles.size();i++){final int n=i; Profile p=profiles.get(i); Button b=new Button(this); b.setGravity(Gravity.LEFT|Gravity.CENTER_VERTICAL); b.setText((i==selected?"● ":"○ ")+p.name+(p.source.isEmpty()?"\n本地文件":"\n"+host(p.source))); b.setMinHeight(72); b.setOnClickListener(v->{selected=n;render();say("已选择 "+p.name);}); rows.addView(b,new LinearLayout.LayoutParams(-1,82));} }
    private String host(String s){try{return new URL(s).getHost();}catch(Exception e){return "远程订阅";}}
    private void addUrl() {
        LinearLayout box=new LinearLayout(this); box.setOrientation(1); EditText name=new EditText(this); name.setHint("配置名称"); EditText url=new EditText(this); url.setHint("https://… 订阅地址"); url.setSingleLine(true); url.setInputType(33); box.addView(name);box.addView(url);
        new AlertDialog.Builder(this).setTitle("添加订阅").setView(box).setPositiveButton("导入",(d,w)->{String n=name.getText().toString().trim(),u=url.getText().toString().trim();io.execute(()->{try{importUrl(n.isEmpty()?"远程配置":n,u);}catch(Exception e){error(e);}});}).setNegativeButton("取消",null).show();
    }
    private void pickFile(){ Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE); try{startActivityForResult(i,42);}catch(Exception e){say("系统没有可用的文件选择器");} }
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==42&&result==RESULT_OK&&data!=null){Uri uri=data.getData();io.execute(()->{try(InputStream in=getContentResolver().openInputStream(uri)){if(in==null)throw new Exception("文件无法读取");accept("本地配置","",SafeHttp.read(in,MAX_CONFIG));}catch(Exception e){error(e);}});}else if(request==EXPORT_FILE){String id=pendingExportId;pendingExportId=null;if(result==RESULT_OK&&data!=null&&data.getData()!=null&&id!=null)exportToUri(id,data.getData());}}
    private void importUrl(String name,String source)throws Exception{URL u=new URL(source);if(!("http".equals(u.getProtocol())||"https".equals(u.getProtocol()))||u.getUserInfo()!=null)throw new Exception("地址格式不受支持");Map<String,String> h=Collections.singletonMap("User-Agent","ClashMeta/1.18");SafeHttp.Response r=SafeHttp.request(source,"GET",null,h,MAX_CONFIG);r.requireSuccess();accept(name,source,r.body);}
    private void accept(String name,String source,byte[] data)throws Exception{validate(data);String id=UUID.randomUUID().toString().replace("-","").substring(0,16);Profile p=new Profile(id,name.replaceAll("[\\r\\n]"," "),source);File tmp=new File(root,id+".yaml.part");write(tmp,data);if(!tmp.renameTo(config(p)))throw new Exception("无法保存配置");profiles.add(p);selected=profiles.size()-1;try{persist();}catch(Exception e){profiles.remove(p);config(p).delete();throw e;}runOnUiThread(this::render);say("已导入 "+p.name);}
    private void validate(byte[] data)throws Exception{String s=new String(data,"UTF-8").trim();if(s.isEmpty()||!(s.contains("proxies:")||s.contains("proxy-groups:")||s.startsWith("{\"")))throw new Exception("配置内容不像 Clash / Mihomo 配置");}
    private void updateSelected(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile p=profiles.get(selected);if(p.source.isEmpty()){say("本地配置没有订阅地址");return;}io.execute(()->{try{Map<String,String> h=Collections.singletonMap("User-Agent","ClashMeta/1.18");SafeHttp.Response r=SafeHttp.request(p.source,"GET",null,h,MAX_CONFIG);r.requireSuccess();validate(r.body);File tmp=new File(root,p.id+".yaml.part"), old=new File(root,p.id+".yaml.old");write(tmp,r.body);if(old.exists())old.delete();if(!config(p).renameTo(old)){tmp.delete();throw new Exception("无法备份原配置；原配置已保留");}if(!tmp.renameTo(config(p))){old.renameTo(config(p));tmp.delete();throw new Exception("无法替换配置；原配置已恢复");}old.delete();say("更新成功："+p.name);}catch(Exception e){error(e);}});}
    private void sendSelectedSubscription(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile p=profiles.get(selected);if(p.source.isEmpty()){say("所选配置是本地文件，请使用导出功能，再在 FlClash 中选择该文件导入");return;}try{Intent i=new Intent(Intent.ACTION_VIEW,Uri.parse("clash://install-config?url="+Uri.encode(p.source)));i.setPackage("com.follow.clash");startActivity(i);say("已交给 FlClash，请按其界面确认导入");}catch(Exception e){say("未能打开 FlClash，请先安装 FlClash");}}
    private void exportSelectedFile(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile p=profiles.get(selected);if(!p.source.isEmpty()){say("所选配置为订阅链接，请使用“在 FlClash 导入选中订阅”");return;}pendingExportId=p.id;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/x-yaml").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,p.name+".yaml");try{startActivityForResult(i,EXPORT_FILE);}catch(Exception e){pendingExportId=null;say("系统没有可用的文件保存器");}}
    private void exportToUri(String id,Uri uri){io.execute(()->{try{Profile p=null;for(Profile item:profiles)if(item.id.equals(id)){p=item;break;}if(p==null)throw new Exception("配置已不存在");try(InputStream in=new FileInputStream(config(p));OutputStream out=getContentResolver().openOutputStream(uri,"w")){if(out==null)throw new Exception("无法写入文件");byte[] b=SafeHttp.read(in,MAX_CONFIG);out.write(b);out.flush();}say("文件已导出。请在 FlClash 中选择配置文件导入，再选择此文件。");}catch(Exception e){error(e);}});}
    private void deleteSelected(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}final int at=selected;Profile p=profiles.get(at);new AlertDialog.Builder(this).setTitle("删除配置").setMessage("确定删除“"+p.name+"”？").setPositiveButton("删除",(d,w)->io.execute(()->{File tomb=new File(root,p.id+".deleted");try{if(!config(p).renameTo(tomb))throw new Exception("无法暂存配置文件");profiles.remove(p);try{persist();}catch(Exception ex){profiles.add(Math.min(at,profiles.size()),p);tomb.renameTo(config(p));throw ex;}tomb.delete();selected=Math.min(at,profiles.size()-1);runOnUiThread(this::render);say("已删除");}catch(Exception e){error(e);}})).setNegativeButton("取消",null).show();}
    private void openFlClash(){try{Intent i=getPackageManager().getLaunchIntentForPackage("com.follow.clash");if(i==null)throw new Exception();startActivity(i);}catch(Exception e){say("未安装 FlClash，请先安装兼容版本");}}
    private static byte[] read(File f,int max)throws Exception{try(InputStream in=new FileInputStream(f)){return SafeHttp.read(in,max);}}
    private static void write(File f,byte[] b)throws Exception{try(FileOutputStream out=new FileOutputStream(f)){out.write(b);out.getFD().sync();}}
    @Override public void onDestroy(){io.shutdownNow();super.onDestroy();}
}
