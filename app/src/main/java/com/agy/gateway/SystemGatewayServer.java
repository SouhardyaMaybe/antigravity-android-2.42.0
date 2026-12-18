package com.agy.gateway;

import android.content.Context;
import android.system.Os;
import android.util.Log;

import com.agy.log.CrashRecorder;
import com.agy.log.LogRingBuffer;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Loopback HTTP gateway with exact-Host and Bearer-token authorization. */
public final class SystemGatewayServer {
    private static final String TAG = "SystemGateway";
    public static final int DEFAULT_PORT = 45160;
    private static final int MAX_HEADER_LINE_BYTES = 8192;

    private final Context context;
    private int port;
    private final GatewayDispatcher dispatcher;
    private final LogRingBuffer logBuffer;
    private final String authToken;
    private final ExecutorService executor = Executors.newFixedThreadPool(4);

    private volatile boolean running = false;
    private ServerSocket serverSocket;
    private Thread acceptThread;

    public SystemGatewayServer(Context context, LogRingBuffer logBuffer) {
        this(context, logBuffer, DEFAULT_PORT);
    }

    public SystemGatewayServer(Context context, LogRingBuffer logBuffer, int port) {
        this.context = context.getApplicationContext();
        this.port = port;
        this.logBuffer = logBuffer;
        this.dispatcher = new GatewayDispatcher(context, logBuffer);
        this.authToken = createAuthToken();
    }

    public synchronized void start() {
        if (running) return;
        running = true;
        acceptThread = new Thread(() -> {
            try {
                try {
                    serverSocket = new ServerSocket();
                    serverSocket.setReuseAddress(true);
                    serverSocket.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port), 50);
                } catch (IOException e) {
                    Log.w(TAG, "Port " + port + " in use, trying fallback " + (port + 2));
                    port = port + 2;
                    serverSocket = new ServerSocket();
                    serverSocket.setReuseAddress(true);
                    serverSocket.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port), 50);
                }
                Log.i(TAG, "System Gateway listening on http://127.0.0.1:" + port + "/gateway");
                writeConnectionFiles();
                while (running && !serverSocket.isClosed()) {
                    try {
                        Socket client = serverSocket.accept();
                        client.setSoTimeout(3000);
                        executor.submit(() -> handleClient(client));
                    } catch (Exception e) {
                        if (!running) break;
                    }
                }
            } catch (Exception e) {
                Log.w(TAG, "Gateway server bind failed on port " + port + ": " + e.getMessage());
            }
        }, "AgyGatewayServer");
        acceptThread.setDaemon(true);
        acceptThread.start();
    }

    private void writeConnectionFiles() {
        try {
            File dir = new File(context.getFilesDir(), "logs");
            if (!dir.isDirectory() && !dir.mkdirs() && !dir.isDirectory()) {
                throw new IOException("cannot create gateway logs directory");
            }
            File portFile = new File(dir, "gateway.port");
            File tokenFile = new File(dir, "gateway.token");
            com.agy.util.AtomicFileWriter.writeText(portFile, String.valueOf(port) + "\n");
            com.agy.util.AtomicFileWriter.writeText(tokenFile, authToken + "\n");
            Os.chmod(portFile.getAbsolutePath(), 0600);
            Os.chmod(tokenFile.getAbsolutePath(), 0600);
        } catch (Throwable e) {
            Log.w(TAG, "cannot persist gateway connection metadata: " + e.getMessage());
        }
    }

    public synchronized void stop() {
        running = false;
        if (serverSocket != null) {
            try {
                serverSocket.close();
            } catch (Exception ignored) {}
        }
        if (acceptThread != null) {
            acceptThread.interrupt();
        }
        dispatcher.releaseResources();
        executor.shutdownNow();
        new File(context.getFilesDir(), "logs/gateway.token").delete();
        Log.i(TAG, "System Gateway stopped.");
    }

    private void handleClient(Socket client) {
        try (Socket sock = client;
             InputStream in = sock.getInputStream();
             OutputStream out = sock.getOutputStream()) {
            String reqLine = readHeaderLine(in);
            if (reqLine == null) return;
            String[] parts = reqLine.split(" ");
            if (parts.length < 2) return;
            String method = parts[0].toUpperCase();
            String path = parts[1];

            int contentLength = 0;
            String host = null;
            String authorization = null;
            String line;
            while ((line = readHeaderLine(in)) != null && !line.isEmpty()) {
                String lower = line.toLowerCase();
                if (lower.startsWith("content-length:")) {
                    contentLength = Integer.parseInt(line.substring(15).trim());
                } else if (lower.startsWith("host:")) {
                    host = line.substring(5).trim();
                } else if (lower.startsWith("authorization:")) {
                    authorization = line.substring(14).trim();
                }
            }
            if (contentLength < 0 || contentLength > 4 * 1024 * 1024) {
                writeJson(out, 413, error("invalid_content_length"));
                return;
            }
            String expectedHost = "127.0.0.1:" + port;
            if (!expectedHost.equals(host)) {
                writeJson(out, 403, error("forbidden"));
                return;
            }
            if (!isAuthorized(authorization)) {
                writeJson(out, 401, error("unauthorized"));
                return;
            }

            JSONObject responseJson = new JSONObject();
            if (path.startsWith("/gateway/status")) {
                responseJson.put("ok", true);
                responseJson.put("status", "online");
                responseJson.put("port", port);
            } else if (path.startsWith("/gateway/logs")) {
                responseJson.put("ok", true);
                responseJson.put("logs", LogRingBuffer.toJsonArray(logBuffer.getRecent(50)));
            } else if (path.startsWith("/gateway/commands")) {
                responseJson.put("ok", true);
                responseJson.put("commands", com.agy.log.CommandHistory.toJsonArray(dispatcher.getCommandHistory().getRecent(20)));
            } else if (path.startsWith("/gateway/crash")) {
                JSONObject crash = CrashRecorder.getLatestCrash();
                responseJson.put("ok", true);
                responseJson.put("crash", crash != null ? crash : JSONObject.NULL);
            } else if ("POST".equals(method) && path.startsWith("/gateway")) {
                String bodyStr = "";
                if (contentLength > 0) {
                    byte[] payloadBytes = new byte[contentLength];
                    int read = 0;
                    while (read < contentLength) {
                        int r = in.read(payloadBytes, read, contentLength - read);
                        if (r == -1) break;
                        read += r;
                    }
                    if (read < contentLength) {
                        throw new IOException("Unexpected EOF while reading body");
                    }
                    bodyStr = new String(payloadBytes, StandardCharsets.UTF_8);
                }
                JSONObject req = !bodyStr.isEmpty() ? new JSONObject(bodyStr) : new JSONObject();
                responseJson = dispatcher.dispatch(req.optString("command", ""), req.optJSONObject("payload"));
            } else {
                responseJson = error("not found");
            }
            writeJson(out, 200, responseJson);
        } catch (Exception e) {
            Log.d(TAG, "client error: " + e.getMessage());
        }
    }

    private boolean isAuthorized(String authorization) {
        if (authorization == null || !authorization.startsWith("Bearer ")) {
            return false;
        }
        byte[] provided = authorization.substring(7).getBytes(StandardCharsets.UTF_8);
        byte[] expected = authToken.getBytes(StandardCharsets.UTF_8);
        return MessageDigest.isEqual(provided, expected);
    }

    private static JSONObject error(String message) {
        JSONObject result = new JSONObject();
        try {
            result.put("ok", false);
            result.put("error", message);
        } catch (Exception ignored) {}
        return result;
    }

    private static void writeJson(OutputStream out, int status, JSONObject body) throws IOException {
        byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8);
        String reason = status == 200 ? "OK" : (status == 401 ? "Unauthorized" : (status == 403 ? "Forbidden" : "Error"));
        String header = "HTTP/1.1 " + status + " " + reason + "\r\n"
                + "Content-Type: application/json; charset=utf-8\r\n"
                + "Content-Length: " + bytes.length + "\r\n"
                + "Cache-Control: no-store\r\n"
                + "Connection: close\r\n\r\n";
        out.write(header.getBytes(StandardCharsets.UTF_8));
        out.write(bytes);
        out.flush();
    }

    private static String readHeaderLine(InputStream in) throws IOException {
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        int b;
        while ((b = in.read()) != -1) {
            if (b == '\r') continue;
            if (b == '\n') break;
            if (baos.size() >= MAX_HEADER_LINE_BYTES) {
                throw new IOException("HTTP header line exceeded limit");
            }
            baos.write(b);
        }
        if (b == -1 && baos.size() == 0) return null;
        return baos.toString("UTF-8");
    }

    private static String createAuthToken() {
        byte[] random = new byte[32];
        new SecureRandom().nextBytes(random);
        StringBuilder out = new StringBuilder(64);
        for (byte value : random) {
            out.append(String.format("%02x", value & 0xff));
        }
        return out.toString();
    }
}
