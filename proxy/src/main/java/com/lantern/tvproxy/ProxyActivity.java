package com.lantern.tvproxy;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import com.lantern.net.SafeHttp;
import java.io.*;
import java.net.URL;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** TV-first local profile manager. FlClash remains the separately licensed VPN core. */
public final class ProxyActivity extends Activity {
    private static final int MAX_CONFIG = 16 * 1024 * 1024;
    private static final int EXPORT_FILE = 43;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final List<Profile> profiles = new ArrayList<>();
    private File root;
    private ProxyProfileStore profileStore;
    private LinearLayout rows;
    private TextView status;
    private TextView networkStatus;
    private SharedPreferences preferences;
    private final Handler handler = new Handler();
    private final Runnable networkPoll = new Runnable() { public void run() { refreshNetworkStatus(); handler.postDelayed(this, 2500); } };
    private final List<Button> controls = new ArrayList<>();
    private volatile boolean busy;
    private int selected = -1;
    private String pendingExportId;
    private static final class Profile {
        String id, name, source;
        Profile(String id, String name, String source) { this.id=id; this.name=name; this.source=source; }
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state); root = new File(getFilesDir(), "profiles"); profileStore = new ProxyProfileStore(root);
        SubscriptionUpdateScheduler.ensureScheduled(this);
        preferences = getSharedPreferences("proxy-selection", MODE_PRIVATE);
        LinearLayout shell = new LinearLayout(this); shell.setOrientation(1); shell.setBackgroundColor(0xff10171d);
        LinearLayout page = new LinearLayout(this); page.setOrientation(1); page.setPadding(40,24,40,24);
        ScrollView scroll = new ScrollView(this); scroll.addView(page); setContentView(shell);
        TextView title = text("灯塔代理 TV", 28); page.addView(title);
        page.addView(text("1. 导入并选中配置  2. 交给代理客户端确认导入并选择  3. 连接 VPN。远程订阅每 6 小时后台更新；更新和删除此处副本不会修改客户端中的配置。",16));
        networkStatus = text("",17); networkStatus.setPadding(40,8,40,4); shell.addView(networkStatus);
        status = text("",17); status.setPadding(40,4,40,8); shell.addView(status);
        shell.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        button(page,"添加订阅 URL",v->addUrl()); button(page,"导入配置文件",v->pickFile());
        button(page,"编辑选中配置",v->editSelected()); button(page,"更新选中配置",v->updateSelected());
        button(page,"删除选中配置",v->deleteSelected());
        button(page,"立即更新全部远程订阅",v->updateAllSubscriptions());
        button(page,"交给客户端导入选中订阅",v->sendSelectedSubscription());
        button(page,"导出当前配置供客户端导入",v->exportSelectedFile());
        button(page,"连接 VPN（客户端中已选配置）",v->startVpn());
        button(page,"打开代理客户端",v->openFlClash()); button(page,"返回浏览器",v->finish());
        rows = new LinearLayout(this); rows.setOrientation(1); page.addView(rows); load();
    }
    private TextView text(String s,int size) { TextView v=new TextView(this); v.setText(s); v.setTextSize(size); v.setTextColor(0xfff2f7fa); v.setPadding(0,12,0,12); return v; }
    private void button(LinearLayout parent,String name,View.OnClickListener listener) { Button b=new Button(this); b.setAllCaps(false); b.setText(name); b.setTextSize(18); b.setMinHeight(64); b.setOnClickListener(v->{if(!busy)listener.onClick(v);}); controls.add(b); parent.addView(b,new LinearLayout.LayoutParams(-1,72)); }
    private void work(Runnable operation) {
        if(busy)return; busy=true; for(Button button:controls)button.setEnabled(false); render();
        io.execute(()->{try{operation.run();}finally{runOnUiThread(()->{busy=false;for(Button button:controls)button.setEnabled(true);render();});}});
    }
    private void say(String s) { runOnUiThread(()->status.setText(s)); }
    private void error(Exception e) { String m=e.getMessage(); say(m!=null && m.startsWith("HTTP ") ? "订阅更新失败（"+m+"），原配置已保留" : m!=null && (m.startsWith("配置")||m.startsWith("文件")||m.startsWith("地址")) ? m : "操作失败，请检查网络或配置格式；原配置已保留"); }
    private File config(Profile p) { return new File(root,p.id+".yaml"); }
    private void load() {
        profiles.clear();
        try {
            ProxyProfileStore.LoadResult loaded = profileStore.load();
            for (ProxyProfileStore.Profile profile : loaded.profiles) {
                profiles.add(new Profile(profile.id, profile.name, profile.source));
            }
            String selectedId=preferences.getString("selected","");
            selected=profiles.isEmpty()?-1:0;
            for(int i=0;i<profiles.size();i++)if(profiles.get(i).id.equals(selectedId))selected=i;
            render();
            say(loaded.notice + "；远程订阅每 6 小时自动刷新");
        } catch(Exception e) {
            selected=-1;
            render();
            say(e.getMessage() == null ? "加载配置失败，原始数据已保留" : e.getMessage());
        }
    }
    private void persist() throws Exception {
        List<ProxyProfileStore.Profile> saved=new ArrayList<>();
        for(Profile p:profiles) saved.add(new ProxyProfileStore.Profile(p.id,p.name,p.source));
        profileStore.save(saved);
    }
    private void rememberSelection() { preferences.edit().putString("selected",selected>=0&&selected<profiles.size()?profiles.get(selected).id:"").apply(); }
    private void render() { if(rows==null)return; rows.removeAllViews(); for(int i=0;i<profiles.size();i++){final int n=i; Profile p=profiles.get(i); Button b=new Button(this); b.setAllCaps(false); b.setGravity(Gravity.LEFT|Gravity.CENTER_VERTICAL); b.setText((i==selected?"● ":"○ ")+p.name+(p.source.isEmpty()?"\n本地文件":"\n"+host(p.source))); b.setMinHeight(72); b.setEnabled(!busy); b.setOnClickListener(v->{if(busy)return;selected=n;rememberSelection();render();say("已选择本地配置："+p.name+"；请交给客户端导入并在客户端选用");}); rows.addView(b,new LinearLayout.LayoutParams(-1,82));} }
    private String host(String s){try{return new URL(s).getHost();}catch(Exception e){return "远程订阅";}}
    private void addUrl() {
        LinearLayout box=new LinearLayout(this); box.setOrientation(1); EditText name=new EditText(this); name.setHint("配置名称"); EditText url=new EditText(this); url.setHint("https://… 订阅地址"); url.setSingleLine(true); url.setInputType(33); box.addView(name);box.addView(url);
        new AlertDialog.Builder(this).setTitle("添加订阅").setView(box).setPositiveButton("导入",(d,w)->{String n=name.getText().toString().trim(),u=url.getText().toString().trim();work(()->{try{importUrl(n.isEmpty()?"远程配置":n,u);}catch(Exception e){error(e);}});}).setNegativeButton("取消",null).show();
    }
    private void pickFile(){ Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE); try{startActivityForResult(i,42);}catch(Exception e){say("系统没有可用的文件选择器");} }
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==42&&result==RESULT_OK&&data!=null&&data.getData()!=null){Uri uri=data.getData();work(()->{try(InputStream in=getContentResolver().openInputStream(uri)){if(in==null)throw new Exception("文件无法读取");accept("本地配置","",SafeHttp.read(in,MAX_CONFIG));}catch(Exception e){error(e);}});}else if(request==EXPORT_FILE){String id=pendingExportId;pendingExportId=null;if(result==RESULT_OK&&data!=null&&data.getData()!=null&&id!=null)exportToUri(id,data.getData());}}
    private void importUrl(String name,String source)throws Exception{source=SubscriptionLink.normalize(source);accept(name,source,download(source));}
    private byte[] download(String source)throws Exception{Map<String,String> h=Collections.singletonMap("User-Agent","ClashMeta/1.18");SafeHttp.Response r=SafeHttp.request(source,"GET",null,h,MAX_CONFIG);r.requireSuccess();validate(r.body);return r.body;}
    private Profile findSource(String source,String exceptId) {
        if(source.isEmpty())return null;
        for(Profile profile:profiles){
            if(profile.id.equals(exceptId)||profile.source.isEmpty())continue;
            try{if(SubscriptionLink.normalize(profile.source).equals(source))return profile;}catch(Exception ignored){}
        }
        return null;
    }
    private void accept(String name,String source,byte[] data)throws Exception{
        validate(data);
        Profile existing=findSource(source,"");
        if(existing!=null){saveUpdated(existing,new Profile(existing.id,existing.name,source),data);selected=profiles.indexOf(existing);
            if(selected<0)for(int i=0;i<profiles.size();i++)if(profiles.get(i).id.equals(existing.id))selected=i;
            rememberSelection();say("相同订阅已更新并选中本地副本；客户端中的配置仍需更新或重新导入");return;}
        String id=UUID.randomUUID().toString().replace("-","").substring(0,16);
        Profile profile=new Profile(id,name.replaceAll("[\\r\\n]"," ").substring(0,Math.min(name.length(),64)),source);
        File temporary=new File(root,id+".yaml.part");write(temporary,data);
        if(!temporary.renameTo(config(profile))){temporary.delete();throw new Exception("配置无法保存");}
        profiles.add(profile);
        try{persist();}catch(Exception e){profiles.remove(profile);config(profile).delete();throw e;}
        selected=profiles.size()-1;rememberSelection();
        runOnUiThread(()->{render();new AlertDialog.Builder(this).setTitle("本地配置已保存并选中").setMessage("还需在代理客户端确认导入、选用该配置，并连接 VPN。").setPositiveButton(source.isEmpty()?"导出配置":"交给客户端导入",(d,w)->{if(source.isEmpty())exportSelectedFile();else sendSelectedSubscription();}).setNegativeButton("稍后",null).show();});
        say("已导入并选中本地配置；尚未确认客户端导入或 VPN 生效");
    }
    /** Replace configuration and metadata together; keep old bytes on any failure. */
    private void saveUpdated(Profile original,Profile updated,byte[] data)throws Exception {
        int at=profiles.indexOf(original);if(at<0)throw new Exception("配置已不存在");
        File temporary=new File(root,original.id+".yaml.part"),backup=new File(root,original.id+".yaml.old");
        boolean replaced=false;
        try{
            if(data!=null){
                validate(data);write(temporary,data);
                if(backup.exists()&&!backup.delete())throw new Exception("配置备份无法清理");
                if(!config(original).renameTo(backup))throw new Exception("配置备份失败，原配置已保留");
                if(!temporary.renameTo(config(original))){backup.renameTo(config(original));throw new Exception("配置替换失败，原配置已恢复");}
                replaced=true;
            }
            profiles.set(at,updated);
            try{persist();}catch(Exception e){profiles.set(at,original);if(replaced){config(original).delete();backup.renameTo(config(original));}throw e;}
            if(replaced)backup.delete();
        }finally{temporary.delete();}
    }
    private void validate(byte[] data)throws Exception{ClashConfig.validate(data);}
    private void updateSelected(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile p=profiles.get(selected);if(p.source.isEmpty()){say("本地配置没有订阅地址");return;}work(()->{try{String source=SubscriptionLink.normalize(p.source);saveUpdated(p,new Profile(p.id,p.name,source),download(source));say("本地副本更新成功；请在客户端更新原订阅，或导出当前配置再导入以应用新内容");}catch(Exception e){error(e);}});}
    private void updateAllSubscriptions(){
        if(profiles.isEmpty()){say("暂无可更新的订阅");return;}
        work(()->{
            int updated=0, failed=0, remote=0;
            for(Profile profile:new ArrayList<>(profiles)){
                if(profile.source.isEmpty())continue;
                remote++;
                try{
                    String source=SubscriptionLink.normalize(profile.source);
                    saveUpdated(profile,new Profile(profile.id,profile.name,source),download(source));
                    updated++;
                }catch(Exception ignored){failed++;}
            }
            say(remote==0?"没有远程订阅可更新":"已尝试更新 "+remote+" 个远程订阅：成功 "+updated+"，失败 "+failed+"；失败项保留旧配置");
        });
    }
    private void editSelected(){
        if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}
        final Profile original=profiles.get(selected);
        LinearLayout box=new LinearLayout(this);box.setOrientation(1);
        EditText name=new EditText(this);name.setSingleLine(true);name.setSelectAllOnFocus(true);name.setHint("配置名称");name.setText(original.name);
        EditText source=new EditText(this);source.setSingleLine(true);source.setSelectAllOnFocus(true);source.setInputType(33);source.setHint("留空表示本地文件配置");source.setText(original.source);
        box.addView(name);box.addView(source);
        new AlertDialog.Builder(this).setTitle("编辑配置").setView(box).setPositiveButton("保存",(dialog,which)->{
            String nextName=name.getText().toString().trim(),nextSource=source.getText().toString().trim();
            if(nextName.isEmpty()||nextName.length()>64){say("名称不能为空且不能超过 64 个字符");return;}
            work(()->{
                try{
                    String sourceValue=nextSource.isEmpty()?"":SubscriptionLink.normalize(nextSource);
                    if(findSource(sourceValue,original.id)!=null)throw new Exception("地址已存在，请选择已有订阅更新，避免重复配置");
                    byte[] data=!sourceValue.equals(original.source)&&!sourceValue.isEmpty()?download(sourceValue):null;
                    saveUpdated(original,new Profile(original.id,nextName,sourceValue),data);
                    say("配置已保存；客户端中的副本需另外更新或重新导入");
                }catch(Exception e){error(e);}
            });
        }).setNegativeButton("取消",null).show();
    }
    private void sendSelectedSubscription(){
        if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile profile=profiles.get(selected);
        if(profile.source.isEmpty()){exportSelectedFile();return;}
        try{
            for(String packageName:SubscriptionLink.PACKAGES)for(String scheme:SubscriptionLink.SCHEMES){
                Intent intent=new Intent(Intent.ACTION_VIEW,Uri.parse(SubscriptionLink.installUri(scheme,profile.source))).setPackage(packageName);
                if(intent.resolveActivity(getPackageManager())!=null){startActivity(intent);say("已交给客户端，请确认导入、选用该配置，再连接 VPN。已有同一订阅时请在客户端更新，重复导入可能产生另一份配置");return;}
            }
            say("没有找到兼容订阅导入的客户端，请安装 FlClash / Clash Meta；也可导出当前配置后手动导入");
        }catch(Exception e){say("客户端未能接收订阅，可尝试导出当前配置后手动导入");}
    }
    private void exportSelectedFile(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}Profile p=profiles.get(selected);pendingExportId=p.id;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/x-yaml").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,p.name.replaceAll("[^\\p{L}\\p{N}._ -]","_")+".yaml");try{startActivityForResult(i,EXPORT_FILE);}catch(Exception e){pendingExportId=null;say("系统没有可用的文件保存器");}}
    private void exportToUri(String id,Uri uri){work(()->{try{Profile p=null;for(Profile item:profiles)if(item.id.equals(id)){p=item;break;}if(p==null)throw new Exception("配置已不存在");try(InputStream in=new FileInputStream(config(p));OutputStream out=getContentResolver().openOutputStream(uri,"w")){if(out==null)throw new Exception("无法写入文件");byte[] b=SafeHttp.read(in,MAX_CONFIG);out.write(b);out.flush();}say("当前配置已导出。请在客户端导入该文件并选用，再连接 VPN；文件配置不会自动更新订阅。");}catch(Exception e){error(e);}});}
    private void deleteSelected(){if(selected<0||selected>=profiles.size()){say("请先选择配置");return;}final int at=selected;Profile p=profiles.get(at);new AlertDialog.Builder(this).setTitle("删除配置").setMessage("确定删除“"+p.name+"”的本地副本？客户端中已导入的配置请到客户端删除；此操作不会停止 VPN。").setPositiveButton("删除",(d,w)->work(()->{File tomb=new File(root,p.id+".deleted");try{if(!config(p).renameTo(tomb))throw new Exception("无法暂存配置文件");profiles.remove(p);try{persist();}catch(Exception ex){profiles.add(Math.min(at,profiles.size()),p);tomb.renameTo(config(p));throw ex;}tomb.delete();selected=Math.min(at,profiles.size()-1);rememberSelection();say("本地配置已删除；客户端中的配置未改动");}catch(Exception e){error(e);}})).setNegativeButton("取消",null).show();}
    private void openFlClash(){for(String packageName:SubscriptionLink.PACKAGES){Intent i=getPackageManager().getLeanbackLaunchIntentForPackage(packageName);if(i==null)i=getPackageManager().getLaunchIntentForPackage(packageName);if(i!=null){try{startActivity(i);return;}catch(Exception ignored){}}}say("未找到 FlClash / Clash Meta，请先安装兼容版本");}
    private void startVpn(){
        Intent start=new Intent("com.follow.clash.action.START").setPackage("com.follow.clash");
        if(start.resolveActivity(getPackageManager())==null){openFlClash();say("请在客户端选择已导入的配置并点击连接；当前版本未提供可用的启动快捷操作");return;}
        new AlertDialog.Builder(this).setTitle("连接客户端当前选中的配置").setMessage("此处选中的是本地副本。请确认已在 FlClash 中导入并选用所需配置；首次连接还需系统 VPN 授权。").setPositiveButton("连接",(d,w)->{try{startActivity(start);say("已请求 FlClash 启动，等待系统 VPN 状态；此操作不切换客户端配置");}catch(Exception e){say("VPN 启动请求失败，请打开客户端手动连接");}}).setNegativeButton("打开客户端",(d,w)->openFlClash()).show();
    }
    private void refreshNetworkStatus(){
        try{ConnectivityManager manager=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            boolean vpn=false;
            if(android.os.Build.VERSION.SDK_INT>=23){NetworkCapabilities capabilities=manager.getNetworkCapabilities(manager.getActiveNetwork());vpn=capabilities!=null&&capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN);}
            else{android.net.NetworkInfo network=manager.getActiveNetworkInfo();vpn=network!=null&&network.isConnected()&&network.getType()==ConnectivityManager.TYPE_VPN;}
            String message=vpn?"系统状态：本应用当前网络使用 VPN。尚未验证节点、所用配置或目标网站可达性。":"系统状态：本应用当前网络未检测到 VPN。导入本地副本不会自动启动 VPN。";
            if(!message.contentEquals(networkStatus.getText()))networkStatus.setText(message);
        }catch(Exception e){networkStatus.setText("系统状态：无法读取 VPN 状态，请到客户端核对连接");}
    }
    @Override protected void onResume(){super.onResume();SubscriptionUpdateScheduler.ensureScheduled(this);if(!busy)load();handler.removeCallbacks(networkPoll);networkPoll.run();}
    @Override protected void onPause(){handler.removeCallbacks(networkPoll);super.onPause();}
    private static void write(File f,byte[] b)throws Exception{try(FileOutputStream out=new FileOutputStream(f)){out.write(b);out.getFD().sync();}}
    @Override public void onDestroy(){io.shutdownNow();super.onDestroy();}
}
