package org.pymtiger.demo;

import android.app.Application;
import android.content.pm.PackageManager;
import android.os.Build;
import android.util.Base64;
import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import org.json.*;

public final class TigerApp extends Application {
    private static AndroidHardware hardware;
    private static native void boot(String root);
    private static native byte[] send(byte[] request);
    private static final ThreadLocal<List<Object>> scope = new ThreadLocal<>();

    @Override public void onCreate() {
        super.onCreate();
        hardware = new AndroidHardware(this);
        System.loadLibrary("tiger");
        try {
            File home = new File(getCodeCacheDir(), "tiger-" +
                    getPackageManager().getPackageInfo(getPackageName(), 0).lastUpdateTime);
            File ready = new File(home, ".ready");
            if (!ready.exists()) {
                List<String> assets = Arrays.asList(getAssets().list(""));
                String runtime = null;
                for (String abi : Build.SUPPORTED_ABIS)
                    if (assets.contains(abi + ".zip")) { runtime = abi + ".zip"; break; }
                if (runtime == null) throw new IOException("ABI incompatível");
                extract(home, runtime);
                extract(home, "app.zip");
                ready.createNewFile();
            }
            boot(home.getAbsolutePath());
            try (PyObject bridge = PyObject.module("tiger_bridge")) {
                bridge.put("android_features", features(getPackageManager()).toString());
            }
        } catch (Exception e) {
            throw new IllegalStateException("Inicialização Python", e);
        }
    }

    private static JSONObject features(PackageManager pm) throws JSONException {
        return new JSONObject()
                .put("bluetooth", pm.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH))
                .put("ble", pm.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE))
                .put("usb_host", pm.hasSystemFeature(PackageManager.FEATURE_USB_HOST))
                .put("gps", pm.hasSystemFeature(PackageManager.FEATURE_LOCATION_GPS))
                .put("nfc", pm.hasSystemFeature(PackageManager.FEATURE_NFC))
                .put("accelerometer", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_ACCELEROMETER))
                .put("gyroscope", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_GYROSCOPE))
                .put("compass", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_COMPASS))
                .put("light", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_LIGHT))
                .put("proximity", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_PROXIMITY))
                .put("barometer", pm.hasSystemFeature(PackageManager.FEATURE_SENSOR_BAROMETER));
    }

    private void extract(File root, String name) throws IOException {
        byte[] buffer = new byte[65536];
        try (ZipInputStream in = new ZipInputStream(getAssets().open(name))) {
            ZipEntry item;
            while ((item = in.getNextEntry()) != null) {
                if (item.isDirectory()) continue;
                File target = new File(root, item.getName());
                if (!target.getCanonicalPath().startsWith(root.getCanonicalPath() + "/"))
                    throw new IOException(item.getName());
                target.getParentFile().mkdirs();
                try (OutputStream out = new FileOutputStream(target)) {
                    int n;
                    while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
                }
            }
        }
    }

    private static Object encode(Object value) throws JSONException {
        if (value == null || value instanceof Number || value instanceof Boolean ||
                value instanceof String) return value;
        if (value instanceof PyObject) return ((PyObject)value).value;
        List<Object> refs = scope.get();
        refs.add(value);
        return new JSONObject().put("java", refs.size() - 1);
    }

    static PyObject request(int key, String op, String name, Object... args) {
        List<Object> previous = scope.get();
        scope.set(new ArrayList<>());
        try {
            JSONArray params = new JSONArray();
            for (Object arg : args) params.put(encode(arg));
            JSONArray request = new JSONArray().put(key).put(op).put(name).put(params);
            byte[] reply = send(request.toString().getBytes(StandardCharsets.UTF_8));
            JSONObject data = new JSONObject(new String(reply, StandardCharsets.UTF_8));
            if (data.has("error")) throw new IllegalStateException(data.getString("error"));
            return data.isNull("value") ? null : new PyObject(data.get("value"));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        } finally {
            if (previous == null) scope.remove();
            else scope.set(previous);
        }
    }

    private static Object convert(Object value, Class<?> type) throws JSONException {
        if (value == JSONObject.NULL) return null;
        if (value instanceof JSONObject) {
            JSONObject obj = (JSONObject)value;
            if (obj.has("bytes")) return Base64.decode(obj.getString("bytes"), Base64.DEFAULT);
            return scope.get().get(obj.getInt("java"));
        }
        if (type.isArray()) {
            JSONArray items = (JSONArray)value;
            Class<?> part = type.getComponentType();
            Object array = Array.newInstance(part, items.length());
            for (int i = 0; i < items.length(); i++) Array.set(array, i, convert(items.get(i), part));
            return array;
        }
        if (type == float.class) return ((Number)value).floatValue();
        if (type == double.class) return ((Number)value).doubleValue();
        if (type == int.class) return ((Number)value).intValue();
        return value;
    }

    private static Object perform(JSONArray data) throws Exception {
        if (data.getInt(0) == -1 && data.getString(1).equals("hardware"))
            return hardware.query(data.getString(2), data.getJSONArray(3)).toString();
        Object target = scope.get().get(data.getInt(0));
        String op = data.getString(1), name = data.getString(2);
        JSONArray params = data.getJSONArray(3);
        Class<?> cls = target.getClass();
        if (!op.equals("call")) {
            Field field = cls.getField(name);
            if (op.equals("get")) return field.get(target);
            field.set(target, convert(params.get(0), field.getType()));
            return null;
        }
        for (Method method : cls.getMethods()) {
            if (!method.getName().equals(name)) continue;
            Class<?>[] types = method.getParameterTypes();
            if (types.length != params.length()) continue;
            if (name.equals("setColor") && types[0] != int.class) continue;
            if (name.equals("drawText") && types[0] != String.class) continue;
            Object[] args = new Object[types.length];
            for (int i = 0; i < args.length; i++) args[i] = convert(params.get(i), types[i]);
            return method.invoke(target, args);
        }
        throw new NoSuchMethodException(name);
    }

    private static byte[] invoke(byte[] request) throws JSONException {
        JSONObject result = new JSONObject();
        try {
            Object value = perform(new JSONArray(new String(request, StandardCharsets.UTF_8)));
            result.put("value", encode(value));
        } catch (Exception e) {
            result.put("error", android.util.Log.getStackTraceString(e));
        }
        return result.toString().getBytes(StandardCharsets.UTF_8);
    }
}

final class PyObject implements AutoCloseable {
    final Object value;
    private final int id;
    PyObject(Object value) {
        this.value = value;
        id = value instanceof JSONObject ? ((JSONObject)value).optInt("py") : 0;
    }
    static PyObject module(String name) { return TigerApp.request(0, "import", name); }
    PyObject get(String name) { return TigerApp.request(id, "get", name); }
    void put(String name, Object arg) { callAttr("__setattr__", name, arg); }
    PyObject callAttr(String name, Object... args) { return TigerApp.request(id, "call", name, args); }
    int toInt() { return ((Number)value).intValue(); }
    float toFloat() { return ((Number)value).floatValue(); }
    double toDouble() { return ((Number)value).doubleValue(); }
    boolean toBoolean() { return (Boolean)value; }
    @Override public String toString() { return value.toString(); }
    <T> T toJava(Class<T> cls) {
        JSONArray items = (JSONArray)value;
        Object[] array = cls == String[].class ? new String[items.length()] : new PyObject[items.length()];
        for (int i = 0; i < array.length; i++)
            array[i] = cls == String[].class ? items.optString(i) : new PyObject(items.opt(i));
        return cls.cast(array);
    }
    private boolean closed;
    @Override public synchronized void close() {
        if (id != 0 && !closed) {
            TigerApp.request(id, "release", "");
            closed = true;
        }
    }
    @Override protected void finalize() { close(); }
}
