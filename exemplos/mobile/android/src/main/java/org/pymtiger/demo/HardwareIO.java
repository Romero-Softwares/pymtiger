package org.pymtiger.demo;

import android.Manifest;
import android.bluetooth.*;
import android.content.Context;
import android.content.pm.PackageManager;
import android.hardware.usb.*;
import android.location.*;
import android.os.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** One bounded foreground transaction at a time, shared by all Python callers. */
final class HardwareIO {
    private final Context app;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final ScheduledThreadPoolExecutor timer = new ScheduledThreadPoolExecutor(1);
    private Job current;

    HardwareIO(Context app) { this.app = app; timer.setRemoveOnCancelPolicy(true); }

    private static JSONObject status(String value) {
        try { return new JSONObject().put("status", value); }
        catch (JSONException impossible) { throw new AssertionError(impossible); }
    }

    synchronized JSONObject start(JSONObject p) throws JSONException {
        if (current != null) return status("busy");
        int timeout = p.getInt("timeout");
        if (timeout < 1 || timeout > 60000) return status("invalid");
        Job job = new Job(p);
        current = job;
        job.future = worker.submit(job);
        job.alarm = timer.schedule(job::expire, timeout, TimeUnit.MILLISECONDS);
        return status("pending").put("ticket", job.id);
    }

    synchronized JSONObject poll(String id) {
        if (current == null || !current.id.equals(id)) return status("unknown");
        if (current.result == null) return status("pending");
        current.cleanup.cancel(false);
        JSONObject result = current.result;
        current = null;
        return result;
    }

    private final class Job implements Runnable {
        final String id = UUID.randomUUID().toString();
        final JSONObject params;
        Future<?> future, alarm, cleanup;
        JSONObject result;
        volatile BluetoothSocket socket;

        Job(JSONObject params) { this.params = params; }

        boolean finish(JSONObject value) {
            synchronized (HardwareIO.this) {
                if (current != this || result != null) return false;
                result = value;
                alarm.cancel(false);
                cleanup = timer.schedule(() -> {
                    synchronized (HardwareIO.this) {
                        if (current == this) current = null;
                    }
                }, 60, TimeUnit.SECONDS);
                return true;
            }
        }

        void expire() {
            if (!finish(status("timeout"))) return;
            future.cancel(true);
            BluetoothSocket active = socket;
            if (active != null) {
                try { active.close(); } catch (IOException ignored) {}
            }
        }

        @Override public void run() {
            try { finish(execute(params)); }
            catch (SecurityException denied) { finish(status("permission_denied")); }
            catch (InterruptedException cancelled) { Thread.currentThread().interrupt(); }
            catch (IOException | RuntimeException | JSONException error) { finish(status("io_error")); }
        }

        JSONObject execute(JSONObject p) throws IOException, JSONException, InterruptedException {
            String kind = p.getString("kind");
            if (kind.equals("gps")) return gps();
            String hex = p.getString("data");
            byte[] data = new byte[hex.length() / 2];
            for (int i = 0; i < data.length; i++)
                data[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            if (kind.equals("usb")) return usb(p, data);
            BluetoothManager manager = app.getSystemService(BluetoothManager.class);
            BluetoothAdapter adapter = manager == null ? null : manager.getAdapter();
            if (adapter == null) return status("unavailable");
            String permission = Build.VERSION.SDK_INT >= 31 ?
                    Manifest.permission.BLUETOOTH_CONNECT : Manifest.permission.BLUETOOTH;
            if (app.checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED)
                return status("permission_denied");
            if (!adapter.isEnabled()) return status("disabled");
            BluetoothDevice device = adapter.getRemoteDevice(p.getString("address"));
            UUID service = UUID.fromString(p.getString("service"));
            if (kind.equals("ble"))
                return new Gatt().transfer(device, service, UUID.fromString(p.getString("characteristic")), data);
            if (!kind.equals("rfcomm")) return status("invalid");
            if (device.getBondState() != BluetoothDevice.BOND_BONDED) return status("not_paired");
            try (BluetoothSocket link = device.createRfcommSocketToServiceRecord(service)) {
                socket = link;
                if (Thread.interrupted()) throw new InterruptedException();
                link.connect();
                if (data.length > 0) link.getOutputStream().write(data);
                byte[] buffer = new byte[p.getInt("read")];
                int n = buffer.length == 0 ? 0 : link.getInputStream().read(buffer);
                return report(buffer, n, data.length);
            } finally { socket = null; }
        }
    }

    private static JSONObject report(byte[] bytes, int n, int written) throws JSONException {
        if (n < 0) return status("io_error").put("written", written);
        StringBuilder hex = new StringBuilder(n * 2);
        for (int i = 0; i < n; i++)
            hex.append(Character.forDigit((bytes[i] & 255) >> 4, 16))
               .append(Character.forDigit(bytes[i] & 15, 16));
        return status("ok").put("written", written).put("hex", hex.toString());
    }

    @SuppressWarnings("deprecation")
    private JSONObject gps() throws InterruptedException, JSONException {
        LocationManager manager = app.getSystemService(LocationManager.class);
        String provider = LocationManager.GPS_PROVIDER;
        if (manager == null || !manager.getAllProviders().contains(provider)) return status("unavailable");
        if (app.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED)
            return status("permission_denied");
        if (!manager.isProviderEnabled(provider)) return status("disabled");
        BlockingQueue<Location> fixes = new ArrayBlockingQueue<>(1);
        long start = SystemClock.elapsedRealtimeNanos();
        LocationListener listener = new LocationListener() {
            public void onLocationChanged(Location fix) {
                if (fix.getElapsedRealtimeNanos() >= start) fixes.offer(fix);
            }
            public void onProviderEnabled(String provider) {}
            public void onProviderDisabled(String provider) {}
            public void onStatusChanged(String provider, int status, Bundle extras) {}
        };
        manager.requestLocationUpdates(provider, 0, 0, listener, Looper.getMainLooper());
        try { return AndroidHardware.location(fixes.take()); }
        finally { manager.removeUpdates(listener); }
    }

    private JSONObject usb(JSONObject p, byte[] data) throws JSONException {
        UsbManager manager = app.getSystemService(UsbManager.class);
        if (manager == null || !app.getPackageManager().hasSystemFeature(PackageManager.FEATURE_USB_HOST))
            return status("unavailable");
        for (UsbDevice device : manager.getDeviceList().values()) {
            if (device.getDeviceId() != p.getInt("device")) continue;
            if (!manager.hasPermission(device)) return status("permission_denied");
            int index = p.getInt("interface");
            if (index < 0 || index >= device.getInterfaceCount()) return status("invalid");
            UsbInterface iface = device.getInterface(index);
            for (int i = 0; i < iface.getEndpointCount(); i++) {
                UsbEndpoint ep = iface.getEndpoint(i);
                if (ep.getAddress() != p.getInt("endpoint") || ep.getType() != UsbConstants.USB_ENDPOINT_XFER_BULK)
                    continue;
                boolean input = ep.getDirection() == UsbConstants.USB_DIR_IN;
                byte[] buffer = input ? new byte[p.getInt("read")] : data;
                UsbDeviceConnection link = manager.openDevice(device);
                if (link == null) return status("io_error");
                try {
                    if (!link.claimInterface(iface, false)) return status("busy");
                    try {
                        if (Thread.currentThread().isInterrupted()) return status("timeout");
                        int n = link.bulkTransfer(ep, buffer, buffer.length, p.getInt("timeout"));
                        if (n < 0) return status("io_error");
                        if (!input && n != buffer.length) return status("partial").put("written", n);
                        return report(buffer, input ? n : 0, input ? 0 : n);
                    } finally { link.releaseInterface(iface); }
                } finally { link.close(); }
            }
            return status("invalid");
        }
        return status("not_found");
    }

    @SuppressWarnings("deprecation")
    private final class Gatt extends BluetoothGattCallback {
        private final BlockingQueue<String> events = new LinkedBlockingQueue<>();
        private byte[] value;

        @Override public void onConnectionStateChange(BluetoothGatt g, int code, int state) {
            events.offer(code == 0 && state == BluetoothProfile.STATE_CONNECTED ? "connected" : "error");
        }
        @Override public void onServicesDiscovered(BluetoothGatt g, int code) {
            events.offer(code == 0 ? "ready" : "error");
        }
        @Override public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, int code) {
            value = c.getValue();
            events.offer(code == 0 && value != null ? "read" : "error");
        }
        @Override public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic c, int code) {
            events.offer(code == 0 ? "written" : "error");
        }

        JSONObject transfer(BluetoothDevice device, UUID service, UUID characteristic, byte[] data)
                throws InterruptedException, JSONException {
            BluetoothGatt g = device.connectGatt(app, false, this, BluetoothDevice.TRANSPORT_LE);
            if (g == null) return status("unavailable");
            try {
                if (!events.take().equals("connected") || !g.discoverServices() || !events.take().equals("ready"))
                    return status("io_error");
                BluetoothGattService s = g.getService(service);
                BluetoothGattCharacteristic c = s == null ? null : s.getCharacteristic(characteristic);
                if (c == null) return status("not_found");
                if (data.length == 0) {
                    if ((c.getProperties() & BluetoothGattCharacteristic.PROPERTY_READ) == 0)
                        return status("unsupported");
                    if (!g.readCharacteristic(c) || !events.take().equals("read")) return status("io_error");
                    return report(value, value.length, 0);
                }
                if ((c.getProperties() & BluetoothGattCharacteristic.PROPERTY_WRITE) == 0)
                    return status("unsupported");
                c.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT);
                if (!c.setValue(data) || !g.writeCharacteristic(c) || !events.take().equals("written"))
                    return status("io_error");
                return report(data, 0, data.length);
            } finally {
                try { g.disconnect(); } finally { g.close(); }
            }
        }
    }
}
