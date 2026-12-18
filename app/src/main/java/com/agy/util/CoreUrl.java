package com.agy.util;

import android.net.Uri;

/** Builds the 2.42.0 core's loopback HTTP and bootstrap-authenticated URLs. */
public final class CoreUrl {

    private CoreUrl() {
    }

    public static String startUrl(int port) {
        return "http://127.0.0.1:" + port + "/";
    }

    public static String startUrl(int port, String bootstrapToken) {
        String url = startUrl(port);
        return bootstrapToken == null ? url : url + "#t=" + Uri.encode(bootstrapToken);
    }

    public static String baseUrl(int port) {
        return "http://127.0.0.1:" + port;
    }
}
