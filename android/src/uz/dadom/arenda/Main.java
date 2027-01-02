package uz.dadom.arenda;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.KeyguardManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import org.json.JSONObject;

/** Оболочка: показывает те же экраны, что и мини-приложение. Экраны обновляются на сервере, без нового APK. */
public class Main extends Activity {
    private static final int FILE = 1, UNLOCK = 2, MIC = 3;
    private static final long LOCK_AFTER = 60_000; // короткий выход, например к камере, не запирает

    private WebView web;
    private Reader reader;
    private View offline;
    private SharedPreferences saved;
    private ValueCallback<Uri[]> photo;
    private boolean fromCamera;
    private PermissionRequest mic;
    private boolean failed;
    private boolean open;    // замок пройден
    private boolean asking;  // сейчас показан запрос отпечатка
    private long hiddenAt;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        saved = getSharedPreferences("app", MODE_PRIVATE);
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        offline = offlineView();
        reader = new Reader(root, new Reader.Done() {
            @Override public void result(String id, String text) {
                web.evaluateJavascript("window.arendaRead && window.arendaRead(" + JSONObject.quote(id) + "," + JSONObject.quote(text) + ")", null);
            }
        });
        root.addView(web);
        root.addView(offline);
        setContentView(root);
        if (Build.VERSION.SDK_INT >= 26) { // светлая полоса внизу с тёмными кнопками
            getWindow().setNavigationBarColor(getResources().getColor(R.color.back));
            root.setSystemUiVisibility(0x10); // SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        }
        setUp();
        open = !isLocked();
        if (open) load();
    }

    private void setUp() {
        web.setBackgroundColor(getResources().getColor(R.color.back));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true); // выбранные фото приходят как content://
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(Math.min(s.getTextZoom(), 115)); // самый крупный шрифт телефона не разъезжается по экрану
        s.setUserAgentString(s.getUserAgentString() + " ArendaApp/2");
        web.addJavascriptInterface(new Bridge(), "Arenda");
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) {
                if (ours(Uri.parse(url))) return false;
                outside(url);
                return true;
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                // Здесь Telegram не нужен, а без него экран открывается, даже если он недоступен
                if ("telegram.org".equals(r.getUrl().getHost()))
                    return new WebResourceResponse("text/javascript", "utf-8", new ByteArrayInputStream(new byte[0]));
                return null;
            }

            @Override public void onPageStarted(WebView v, String url, Bitmap icon) { failed = false; }

            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) fail();
            }

            @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse e) {
                if (r.isForMainFrame()) fail();
            }

            @Override public void onPageFinished(WebView v, String url) {
                if (!failed && open) show();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> done, FileChooserParams p) {
                if (photo != null) photo.onReceiveValue(null);
                photo = done;
                askPhoto();
                return true;
            }

            @Override public void onPermissionRequest(PermissionRequest r) {
                boolean voice = ours(r.getOrigin()) && r.getResources().length == 1
                        && PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r.getResources()[0]);
                if (!voice) {
                    r.deny();
                } else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    r.grant(r.getResources());
                } else {
                    mic = r;
                    requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, MIC);
                }
            }

            @Override public void onPermissionRequestCanceled(PermissionRequest r) { mic = null; }
        });
    }

    private boolean ours(Uri u) {
        Uri home = Uri.parse(Address.URL);
        return "https".equals(u.getScheme()) && home.getHost().equals(u.getHost()) && u.getPort() == -1;
    }

    private void outside(String url) {
        String kind = Uri.parse(url).getScheme();
        if (!"https".equals(kind) && !"tel".equals(kind) && !"tg".equals(kind)) return;
        start(new Intent("tel".equals(kind) ? Intent.ACTION_DIAL : Intent.ACTION_VIEW, Uri.parse(url)), 0);
    }

    private boolean start(Intent i, int code) {
        try {
            if (code == 0) startActivity(i); else startActivityForResult(i, code);
            return true;
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, R.string.noapp, Toast.LENGTH_LONG).show();
            return false;
        }
    }

    // ---------- нет связи ----------

    private View offlineView() {
        int p = (int) (24 * getResources().getDisplayMetrics().density);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setPadding(p, p, p, p);
        box.setBackgroundColor(getResources().getColor(R.color.back));
        TextView text = new TextView(this);
        text.setText(R.string.offline);
        text.setTextSize(20);
        text.setTextColor(0xff131c45);
        text.setGravity(Gravity.CENTER);
        text.setPadding(0, 0, 0, p);
        Button again = new Button(this);
        again.setText(R.string.retry);
        again.setTextSize(20);
        again.setAllCaps(false);
        again.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { load(); }
        });
        box.addView(text);
        box.addView(again, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        box.setVisibility(View.GONE);
        return box;
    }

    private void load() {
        offline.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(Address.URL);
    }

    private void fail() {
        failed = true;
        web.setVisibility(View.INVISIBLE);
        offline.setVisibility(View.VISIBLE);
    }

    private void show() {
        offline.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
    }

    // ---------- фото ----------

    private void askPhoto() {
        String[] items = {getString(R.string.camera), getString(R.string.gallery)};
        new AlertDialog.Builder(this)
                .setItems(items, new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface d, int i) {
                        if (i == 0) camera(); else gallery();
                    }
                })
                .setOnCancelListener(new DialogInterface.OnCancelListener() {
                    @Override public void onCancel(DialogInterface d) { give(null); }
                })
                .show();
    }

    private void camera() {
        fromCamera = true;
        Shot.file(this).delete();
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, Shot.URI)
                .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri("", Shot.URI));
        if (!start(i, FILE)) give(null);
    }

    private void gallery() {
        fromCamera = false;
        Intent i = new Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);
        if (!start(i, FILE)) give(null);
    }

    private void give(Uri uri) {
        if (photo != null) photo.onReceiveValue(uri == null ? null : new Uri[] {uri});
        photo = null;
    }

    // ---------- замок ----------

    private KeyguardManager guard() {
        return (KeyguardManager) getSystemService(Context.KEYGUARD_SERVICE);
    }

    private boolean isLocked() {
        return saved.getBoolean("lock", false) && guard().isKeyguardSecure();
    }

    @Override protected void onStart() {
        super.onStart();
        if (asking) return;
        if (open && isLocked() && hiddenAt > 0 && SystemClock.elapsedRealtime() - hiddenAt > LOCK_AFTER) open = false;
        if (!open) unlock();
    }

    @Override protected void onStop() {
        super.onStop();
        if (!asking) hiddenAt = SystemClock.elapsedRealtime();
    }

    @SuppressWarnings("deprecation") // замена работает только с Android 9, а этот способ на всех
    private void unlock() {
        web.setVisibility(View.INVISIBLE);
        offline.setVisibility(View.GONE);
        Intent i = guard().createConfirmDeviceCredentialIntent(getString(R.string.app), getString(R.string.unlock));
        if (i == null) { // с телефона сняли блокировку экрана
            unlocked();
            return;
        }
        asking = true;
        if (!start(i, UNLOCK)) {
            asking = false;
            finish();
        }
    }

    private void unlocked() {
        open = true;
        hiddenAt = 0;
        if (web.getUrl() == null || failed) load(); else show();
    }

    // ---------- ответы системы ----------

    @Override protected void onActivityResult(int code, int result, Intent data) {
        if (code == UNLOCK) {
            asking = false;
            if (result == RESULT_OK) unlocked(); else finish();
        } else if (code == FILE) {
            Uri uri = null;
            if (result == RESULT_OK) {
                if (fromCamera) uri = Shot.file(this).length() > 0 ? Shot.URI : null;
                else if (data != null) uri = data.getData();
            }
            give(uri);
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        if (code != MIC || mic == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) mic.grant(mic.getResources());
        else mic.deny();
        mic = null;
    }

    @Override public void onBackPressed() {
        if (!open || offline.getVisibility() == View.VISIBLE) {
            moveTaskToBack(true);
            return;
        }
        web.evaluateJavascript("Boolean(window.arendaBack && window.arendaBack())", new ValueCallback<String>() {
            @Override public void onReceiveValue(String handled) {
                if (!"true".equals(handled)) moveTaskToBack(true);
            }
        });
    }

    @Override protected void onDestroy() {
        reader.finish("");
        web.destroy();
        super.onDestroy();
    }

    /** То, что экраны могут спросить у телефона. Доступа к данным телефона здесь нет. */
    public class Bridge {
        @JavascriptInterface public String device() {
            String brand = Build.MANUFACTURER.isEmpty() ? "" : Build.MANUFACTURER.substring(0, 1).toUpperCase() + Build.MANUFACTURER.substring(1);
            return Build.MODEL.toLowerCase().startsWith(brand.toLowerCase()) ? Build.MODEL : brand + " " + Build.MODEL;
        }

        /** Прочитать баланс на официальном сайте поставщика. Ответ придёт в window.arendaRead. */
        @JavascriptInterface public void read(final String id, final String url, final String script) {
            runOnUiThread(new Runnable() {
                @Override public void run() { if (!isDestroyed()) reader.start(id, url, script); }
            });
        }

        @JavascriptInterface public boolean canLock() { return guard().isKeyguardSecure(); }

        @JavascriptInterface public boolean locked() { return saved.getBoolean("lock", false); }

        @JavascriptInterface public void setLock(boolean on) { saved.edit().putBoolean("lock", on).apply(); }
    }
}
