package com.agy.ui.webview;

import android.content.Context;
import android.util.Log;
import android.webkit.WebView;

import com.agy.bridge.AndroidBridge;
import com.agy.theme.ThemeManager;
import com.agy.util.SensitiveDataRedactor;

/** Loads the upstream 2.42.0 core UI with a single-use bootstrap token. */
public final class AppLoader {
    private static final String TAG = "WebViewHost";

    private AppLoader() {
    }

    public static void load(Context context, WebView webView, ThemeManager theme,
                            AndroidBridge bridge) {
        String url = bridge.getEngineBaseUrl();
        if (url == null || url.isEmpty()) {
            Log.e(TAG, "core UI URL unavailable; bootstrap has not completed");
            return;
        }
        if (theme != null) {
            theme.applyToWebView(webView);
        }
        // The URL includes #t=<single-use-token>. Never inject the admin CSRF
        // secret or the legacy frontend; only the core-served 2.42.0 UI is used.
        Log.i(TAG, "Loading core UI at " + SensitiveDataRedactor.safeUrl(url));
        webView.loadUrl(url);
    }
}
