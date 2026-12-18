package com.agy.core;

import android.content.Context;
import android.util.Log;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Extracts the dynamic HTTP port from the 2.42.0 core startup stream. */
public final class CorePortWatcher {
    private static final String TAG = "CorePortWatcher";
    private static final Pattern HTTP_PORT = Pattern.compile(
            "listening on \\w+ port at (\\d+) for HTTP\\b(?!S)", Pattern.CASE_INSENSITIVE);

    private CorePortWatcher() {
    }

    public static void updateFromLine(Context context, String line) {
        if (line == null) {
            return;
        }
        Matcher matcher = HTTP_PORT.matcher(line);
        if (!matcher.find()) {
            return;
        }
        try {
            int port = Integer.parseInt(matcher.group(1));
            if (port > 0 && port <= 65535) {
                CoreRuntimeState.httpPort = port;
                if (context != null) {
                    BootstrapTracker.write(context, "port", port, "");
                }
                Log.i(TAG, "Discovered dynamic core HTTP port " + port);
            }
        } catch (NumberFormatException ignored) {
        }
    }
}
