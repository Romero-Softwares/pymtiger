package org.pymtiger.demo;

import android.Manifest;
import android.bluetooth.*;
import android.content.Context;
import android.content.pm.PackageManager;
import android.hardware.*;
import android.hardware.usb.*;
import android.location.*;
import android.os.*;
import java.util.*;
import org.json.*;

final class AndroidHardware {
    private final Context app;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Map<String, Reading> active = new HashMap<>();

    private final HardwareIO io;

    AndroidHardware(Context app) {
        this.app = app;
        io = new HardwareIO(app);
    }

    private static JSONObject status(String value) throws JSONException {
        return new JSONObject().put("status", value);
    }

    JSONObject query(String name, JSONArray params) throws JSONException {
        try {
            switch (name) {
                case "start": return io.start(params.getJSONObject(0));
                case "poll": return io.poll(params.getString(0));
                case "usb": return usb();
                case "gps": return gps();
                case "paired": return paired();
                case "accelerometer": return sensor(name, Sensor.TYPE_ACCELEROMETER, "m/s²");
                case "gyroscope": return sensor(name, Sensor.TYPE_GYROSCOPE, "rad/s");
                case "compass": return sensor(name, Sensor.TYPE_MAGNETIC_FIELD, "µT");
                case "light": return sensor(name, Sensor.TYPE_LIGHT, "lx");
                case "proximity": return sensor(name, Sensor.TYPE_PROXIMITY, "cm");
                case "barometer": return sensor(name, Sensor.TYPE_PRESSURE, "hPa");
                default: throw new IllegalArgumentException(name);
            }
        } catch (SecurityException denied) {
            return status("permission_denied");
        }
    }

    private JSONObject usb() throws JSONException {
        UsbManager manager = app.getSystemService(UsbManager.class);
        if (manager == null || !app.getPackageManager().hasSystemFeature(PackageManager.FEATURE_USB_HOST))
            return status("unavailable");
        JSONArray devices = new JSONArray();
        for (UsbDevice d : manager.getDeviceList().values())
            devices.put(new JSONObject().put("id", d.getDeviceId()).put("vendor_id", d.getVendorId())
                    .put("product_id", d.getProductId()).put("permission", manager.hasPermission(d)));
        return status("ok").put("devices", devices);
    }

    private JSONObject paired() throws JSONException {
        BluetoothManager manager = app.getSystemService(BluetoothManager.class);
        BluetoothAdapter adapter = manager == null ? null : manager.getAdapter();
        if (adapter == null) return status("unavailable");
        String permission = Build.VERSION.SDK_INT >= 31 ?
                Manifest.permission.BLUETOOTH_CONNECT : Manifest.permission.BLUETOOTH;
        if (app.checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED)
            return status("permission_denied");
        if (!adapter.isEnabled()) return status("disabled");
        JSONArray devices = new JSONArray();
        for (BluetoothDevice d : adapter.getBondedDevices())
            devices.put(new JSONObject().put("name", d.getName()).put("address", d.getAddress())
                    .put("type", d.getType()));
        return status("ok").put("devices", devices);
    }

    private JSONObject gps() throws JSONException {
        LocationManager manager = app.getSystemService(LocationManager.class);
        if (manager == null || !manager.getAllProviders().contains(LocationManager.GPS_PROVIDER))
            return status("unavailable");
        if (app.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED)
            return status("permission_denied");
        if (!manager.isProviderEnabled(LocationManager.GPS_PROVIDER)) return status("disabled");
        Location fix = manager.getLastKnownLocation(LocationManager.GPS_PROVIDER);
        if (fix == null) return status("no_fix");
        return location(fix);
    }

    static JSONObject location(Location fix) throws JSONException {
        JSONObject data = status("ok").put("latitude", fix.getLatitude())
                .put("longitude", fix.getLongitude()).put("time_ms", fix.getTime());
        if (fix.hasAccuracy()) data.put("accuracy_m", fix.getAccuracy());
        return data;
    }

    private synchronized JSONObject sensor(String name, int type, String unit) throws JSONException {
        Reading reading = active.get(name);
        if (reading == null) {
            SensorManager manager = app.getSystemService(SensorManager.class);
            Sensor sensor = manager == null ? null : manager.getDefaultSensor(type);
            if (sensor == null) return status("unavailable");
            reading = new Reading(name, manager);
            if (!manager.registerListener(reading, sensor, SensorManager.SENSOR_DELAY_NORMAL, main))
                return status("unavailable");
            active.put(name, reading);
        }
        reading.expires = SystemClock.uptimeMillis() + 5000;
        if (!reading.scheduled) {
            main.postAtTime(reading, reading.expires);
            reading.scheduled = true;
        }
        if (reading.values == null) return status("pending");
        return status("ok").put("unit", unit).put("values", new JSONArray(reading.values))
                .put("timestamp_ns", reading.timestamp).put("accuracy", reading.accuracy);
    }

    private final class Reading implements SensorEventListener, Runnable {
        final String name;
        final SensorManager manager;
        float[] values;
        long timestamp, expires;
        int accuracy;
        boolean scheduled;

        Reading(String name, SensorManager manager) {
            this.name = name;
            this.manager = manager;
        }

        @Override public void onSensorChanged(SensorEvent event) {
            synchronized (AndroidHardware.this) {
                values = event.values.clone();
                timestamp = event.timestamp;
                accuracy = event.accuracy;
            }
        }

        @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}

        @Override public void run() {
            synchronized (AndroidHardware.this) {
                if (SystemClock.uptimeMillis() < expires) {
                    main.postAtTime(this, expires);
                    return;
                }
                manager.unregisterListener(this);
                active.remove(name);
            }
        }
    }
}
