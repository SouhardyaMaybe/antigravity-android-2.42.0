package com.agy.runtime;

import android.content.Context;

import com.agy.BuildConfig;

/** App-level constants sourced from the generated BuildConfig. */
public final class RuntimeConfig {
    public static final int DEFAULT_HTTP_PORT = 0; // OS-assigned loopback port.
    public static final String CORE_VERSION = BuildConfig.CORE_VERSION;
    public static final String APP_VERSION_NAME = BuildConfig.APP_VERSION_NAME;
    public static final int APP_VERSION_CODE = BuildConfig.APP_VERSION_CODE;
    public static final int MIN_API = BuildConfig.MIN_API;
    public static final int TARGET_SDK = BuildConfig.TARGET_SDK;
    public static final boolean DEBUG = BuildConfig.DEBUG;

    private RuntimeConfig() {
    }

    /** Antigravity 2.42.0 always requests a dynamic loopback HTTP port. */
    public static int httpPort(Context appContext) {
        return DEFAULT_HTTP_PORT;
    }
}
