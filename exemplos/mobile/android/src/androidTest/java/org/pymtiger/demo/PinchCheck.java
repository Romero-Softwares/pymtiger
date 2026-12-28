package org.pymtiger.demo;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.View;

/** Exercita a ponte Android/Python sem incluir eventos sintéticos no app. */
public class PinchCheck extends Instrumentation {
    private volatile MainActivity resumed;
    private long downTime;
    private int cameras;
    private int batches;
    private boolean gpsTest;

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        cameras = Integer.parseInt(args.getString("cameras", "0"));
        batches = BridgeCheck.batches(args);
        gpsTest = "1".equals(args.getString("gpsTest"));
        start();
    }

    @Override public void callActivityOnResume(Activity activity) {
        super.callActivityOnResume(activity);
        if (activity instanceof MainActivity) resumed = (MainActivity) activity;
    }

    private MainActivity awaitLayout(MainActivity previous) {
        long deadline = SystemClock.uptimeMillis() + 15000;
        while (SystemClock.uptimeMillis() < deadline) {
            MainActivity current = resumed;
            if (current != null && current != previous) {
                boolean[] ready = {false};
                runOnMainSync(() -> ready[0] = current.hasWindowFocus()
                        && current.findViewById(android.R.id.content).isLaidOut());
                if (ready[0]) return current;
            }
            SystemClock.sleep(100);
        }
        throw new AssertionError("Activity sem foco ou sem recriação");
    }

    private void send(View view, int action, int count, float span) {
        MotionEvent.PointerProperties[] props = new MotionEvent.PointerProperties[count];
        MotionEvent.PointerCoords[] coords = new MotionEvent.PointerCoords[count];
        for (int i = 0; i < count; i++) {
            props[i] = new MotionEvent.PointerProperties();
            props[i].id = i == 0 ? 7 : 2;
            props[i].toolType = MotionEvent.TOOL_TYPE_FINGER;
            coords[i] = new MotionEvent.PointerCoords();
            coords[i].x = view.getWidth() * (0.25f + i * span);
            coords[i].y = view.getHeight() / 2f;
            coords[i].pressure = 1;
        }
        long now = SystemClock.uptimeMillis();
        if (action == MotionEvent.ACTION_DOWN) downTime = now;
        MotionEvent event = MotionEvent.obtain(downTime, now, action, count, props,
                coords, 0, 0, 1, 1, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0);
        try {
            if (!view.dispatchTouchEvent(event)) throw new AssertionError("Toque recusado");
        } finally {
            event.recycle();
        }
    }

    private void check(MainActivity activity, int count) {
        if (Math.abs(activity.zoom() - 1.5) > 0.0001 || activity.contacts() != count)
            throw new AssertionError("zoom=" + activity.zoom() + " contatos=" + activity.contacts());
    }

    private void onUi(Runnable action) throws Exception {
        java.util.concurrent.FutureTask<Void> task = new java.util.concurrent.FutureTask<>(action, null);
        runOnMainSync(task);
        task.get();
    }

    private void checkIO(PyObject hardware, Bundle result) throws Exception {
        String uuid = "0000180f-0000-1000-8000-00805f9b34fb";
        String address = "00:00:00:00:00:00";
        for (String method : new String[]{"android_bluetooth", "android_ble", "android_usb_bulk", "android_gps_fix"}) {
            org.json.JSONObject reply;
            switch (method) {
                case "android_bluetooth":
                    // No permission in the test app. Use a read-only operation.
                    reply = (org.json.JSONObject) hardware.callAttr(method, address, 1).value;
                    break;
                case "android_ble":
                    reply = (org.json.JSONObject) hardware.callAttr(method, address, uuid, uuid).value;
                    break;
                case "android_usb_bulk":
                    reply = (org.json.JSONObject) hardware.callAttr(method, 2147483647, 0, 129, 1).value;
                    break;
                default:
                    reply = (org.json.JSONObject) hardware.callAttr(method, 12000).value;
            }
            String ticket = reply.getString("ticket");
            if (!"busy".equals(((org.json.JSONObject) hardware.callAttr("android_gps_fix").value).getString("status")))
                throw new AssertionError("busy");
            long end = SystemClock.elapsedRealtime() + 15000;
            do {
                SystemClock.sleep(50);
                reply = (org.json.JSONObject) hardware.callAttr("android_result", ticket).value;
            } while ("pending".equals(reply.getString("status")) && SystemClock.elapsedRealtime() < end);
            String status = reply.getString("status");
            if (gpsTest && method.equals("android_gps_fix")) {
                if (!status.equals("ok") || Math.abs(reply.getDouble("latitude") + 23.55) > 0.001
                        || Math.abs(reply.getDouble("longitude") + 46.63) > 0.001)
                    throw new AssertionError("GPS " + status);
            } else if (!status.equals("unavailable") && !status.equals(
                    method.equals("android_usb_bulk") ? "not_found" : "permission_denied"))
                throw new AssertionError(method + " " + status);
            if (!"unknown".equals(((org.json.JSONObject) hardware.callAttr("android_result", ticket).value).getString("status")))
                throw new AssertionError("ticket");
            result.putString(method, status);
        }
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            waitForIdleSync();
            try (PyObject hardware = PyObject.module("pymtiger.mobile.hardware")) {
                org.json.JSONObject features = (org.json.JSONObject)
                        hardware.callAttr("android_features").value;
                android.content.pm.PackageManager pm = getTargetContext().getPackageManager();
                for (String key : new String[]{"bluetooth", "ble", "usb_host", "gps", "nfc",
                        "accelerometer", "gyroscope", "compass", "light", "proximity", "barometer"}) {
                    String feature = key.equals("ble") ? "bluetooth_le" :
                            key.equals("usb_host") ? "usb.host" : key.equals("gps") ? "location.gps" :
                            key.equals("bluetooth") || key.equals("nfc") ? key : "sensor." + key;
                    if (features.getBoolean(key) != pm.hasSystemFeature("android.hardware." + feature))
                        throw new AssertionError(key);
                }
                result.putString("hardware", features.toString());
            }
            result.putString("bridge", BridgeCheck.run(batches));
            BridgeCheck.cameras(this, cameras);
            result.putString("cameras", cameras + BridgeCheck.memory());
            ScannerCheck.main(new String[0]);
            startActivitySync(new Intent(getTargetContext(), MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
            MainActivity first = awaitLayout(null);
            try (PyObject hardware = PyObject.module("pymtiger.mobile.hardware")) {
                checkIO(hardware, result);
                for (String method : new String[]{"android_last_gps", "android_paired_devices",
                        "android_usb_devices"}) {
                    if (gpsTest && method.equals("android_last_gps")) continue;
                    org.json.JSONObject data = (org.json.JSONObject) hardware.callAttr(method).value;
                    String status = data.getString("status");
                    if (!status.equals("unavailable") && !status.equals(
                            method.equals("android_usb_devices") ? "ok" : "permission_denied"))
                        throw new AssertionError(method + " " + status);
                    result.putString(method, status);
                }
                if (getTargetContext().getPackageManager().hasSystemFeature("android.hardware.sensor.accelerometer")) {
                    long end = SystemClock.elapsedRealtime() + 5000;
                    org.json.JSONObject sample;
                    do {
                        sample = (org.json.JSONObject) hardware.callAttr("android_sensor", "accelerometer").value;
                        if (!sample.getString("status").equals("pending")) break;
                        SystemClock.sleep(100);
                    } while (SystemClock.elapsedRealtime() < end);
                    if (!sample.getString("status").equals("ok") || sample.getJSONArray("values").length() != 3
                            || sample.getLong("timestamp_ns") <= 0 || !sample.getString("unit").equals("m/s²"))
                        throw new AssertionError(sample.toString());
                    result.putString("accelerometer", sample.toString());
                }
            }
            int orientation = first.getResources().getConfiguration().orientation;
            onUi(() -> {
                View view = first.findViewById(android.R.id.content);
                int second = 1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT;
                send(view, MotionEvent.ACTION_DOWN, 1, 0);
                send(view, MotionEvent.ACTION_POINTER_DOWN | second, 2, .25f);
                send(view, MotionEvent.ACTION_MOVE, 2, .375f);
                check(first, 2);
                send(view, MotionEvent.ACTION_POINTER_UP | second, 2, .375f);
                check(first, 1);
                first.setRequestedOrientation(orientation == Configuration.ORIENTATION_PORTRAIT
                        ? ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
                        : ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
            });
            MainActivity rotated = awaitLayout(first);
            if (rotated.getResources().getConfiguration().orientation == orientation)
                throw new AssertionError("Orientação inalterada");
            onUi(() -> {
                check(rotated, 0);
                View view = rotated.findViewById(android.R.id.content);
                send(view, MotionEvent.ACTION_DOWN, 1, 0);
                check(rotated, 1);
                send(view, MotionEvent.ACTION_CANCEL, 1, 0);
                check(rotated, 0);
                rotated.finish();
            });
            BridgeCheck.awaitRelease(this);
            result.putString("stream", "PASS");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            result.putString("stream", "FAIL " + android.util.Log.getStackTraceString(error));
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
