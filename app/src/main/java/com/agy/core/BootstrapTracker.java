package com.agy.core;

import android.content.Context;

import com.agy.util.AtomicFileWriter;

import org.json.JSONObject;

import java.io.File;

/** Writes token-free startup milestones for diagnostics and Actions emulator tests. */
public final class BootstrapTracker {
    private static final String FILE_NAME = "logs/bootstrap.status";

    private BootstrapTracker() {
    }

    public static synchronized void write(Context context, String phase, int port, String detail) {
        try {
            JSONObject status = new JSONObject();
            status.put("phase", phase);
            status.put("port", port);
            status.put("updatedAtMs", System.currentTimeMillis());
            if (detail != null && !detail.isEmpty()) {
                status.put("detail", detail);
            }
            AtomicFileWriter.writeText(new File(context.getFilesDir(), FILE_NAME), status.toString() + "\n");
        } catch (Exception ignored) {
            // Diagnostics must never affect startup.
        }
    }
}
