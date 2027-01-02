package uz.dadom.arenda;

import android.annotation.SuppressLint;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.ValueCallback;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebStorage;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import org.json.JSONArray;
import org.json.JSONException;

/** Открывает официальный кабинет поставщика под экраном приложения и ждёт, пока сценарий прочитает баланс. */
class Reader {
    interface Done { void result(String id, String text); }

    /** Пароли можно вводить только на этих сайтах, что бы ни попросили экраны. */
    private static final String[] SITES = {"het.uz", "hududgaz.uz", "uzsuv.uz"};
    private static final long STEP = 1500, LIMIT = 75_000;

    private final ViewGroup root;
    private final Done done;
    private final Handler clock = new Handler(Looper.getMainLooper());
    private WebView page;
    private String id;

    Reader(ViewGroup root, Done done) {
        this.root = root;
        this.done = done;
    }

    static boolean allowed(String url) {
        Uri u = Uri.parse(url == null ? "" : url);
        String host = u.getHost();
        if (!"https".equals(u.getScheme()) || host == null || u.getPort() != -1 || u.getUserInfo() != null) return false;
        for (String s : SITES) if (host.equals(s) || host.endsWith("." + s)) return true;
        return false;
    }

    @SuppressLint("SetJavaScriptEnabled")
    void start(final String id, final String url, final String script) {
        if (page != null || !allowed(url)) {
            done.result(id, "");
            return;
        }
        this.id = id;
        CookieManager.getInstance().removeAllCookies(null); // чтобы не открылся кабинет другой квартиры
        WebStorage.getInstance().deleteOrigin("https://" + Uri.parse(url).getHost());
        page = new WebView(root.getContext());
        WebSettings s = page.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String to) { return !allowed(to); }
        });
        page.setAlpha(0); // не видно, даже когда экран приложения закрыт замком
        page.setFocusable(false);
        root.addView(page, 0); // под экраном приложения
        page.loadUrl(url);
        clock.postDelayed(new Runnable() {
            @Override public void run() { finish(""); }
        }, LIMIT);
        clock.postDelayed(new Runnable() {
            @Override public void run() {
                if (page == null) return;
                if (allowed(page.getUrl())) {
                    page.evaluateJavascript(script, new ValueCallback<String>() {
                        @Override public void onReceiveValue(String value) {
                            String text = text(value);
                            if (!text.isEmpty() && id.equals(Reader.this.id)) finish(text);
                        }
                    });
                }
                clock.postDelayed(this, STEP);
            }
        }, STEP);
    }

    private static String text(String json) {
        try {
            return json == null || "null".equals(json) ? "" : new JSONArray("[" + json + "]").getString(0);
        } catch (JSONException e) {
            return "";
        }
    }

    void finish(String text) {
        if (page == null) return;
        clock.removeCallbacksAndMessages(null);
        CookieManager.getInstance().removeAllCookies(null);
        WebStorage.getInstance().deleteOrigin("https://" + Uri.parse(String.valueOf(page.getUrl())).getHost());
        root.removeView(page);
        page.destroy();
        page = null;
        String was = id;
        id = null;
        done.result(was, text);
    }
}
