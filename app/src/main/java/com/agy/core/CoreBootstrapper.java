package com.agy.core;

import com.agy.util.CoreUrl;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** Mints single-use UI bootstrap tokens from the 2.42.0 core /auth/mint endpoint. */
public final class CoreBootstrapper {
    public static final long READY_TIMEOUT_MS = 60000;
    public static final long RETRY_SLEEP_MS = 150;
    private static final int CONNECT_TIMEOUT_MS = 800;
    private static final int READ_TIMEOUT_MS = 2000;
    private static final int MAX_RESPONSE_BYTES = 4096;

    private CoreBootstrapper() {
    }

    /** Returns a bootstrap token, or null when the endpoint is not ready/valid. */
    public static String mintOnce(int port, String csrfToken) {
        if (port <= 0 || csrfToken == null || csrfToken.isEmpty()) {
            return null;
        }
        HttpURLConnection connection = null;
        try {
            URL url = new URL(CoreUrl.baseUrl(port) + "/auth/mint");
            connection = (HttpURLConnection) url.openConnection();
            connection.setConnectTimeout(CONNECT_TIMEOUT_MS);
            connection.setReadTimeout(READ_TIMEOUT_MS);
            connection.setUseCaches(false);
            connection.setInstanceFollowRedirects(false);
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json");
            connection.setRequestProperty("x-codeium-csrf-token", csrfToken);
            byte[] payload = "{}".getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(payload.length);
            try (OutputStream out = connection.getOutputStream()) {
                out.write(payload);
            }
            if (connection.getResponseCode() != 200) {
                return null;
            }
            String body = readLimited(connection.getInputStream());
            String token = new JSONObject(body).optString("bootstrapToken", "");
            return token.isEmpty() ? null : token;
        } catch (Exception notReadyOrInvalid) {
            return null;
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private static String readLimited(InputStream input) throws IOException {
        try (InputStream in = input; ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[512];
            int total = 0;
            int read;
            while ((read = in.read(buffer)) != -1) {
                total += read;
                if (total > MAX_RESPONSE_BYTES) {
                    throw new IOException("bootstrap response too large");
                }
                out.write(buffer, 0, read);
            }
            return out.toString(StandardCharsets.UTF_8.name());
        }
    }
}
