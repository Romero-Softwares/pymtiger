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
import com.google.zxing.*;
import com.google.zxing.common.BitMatrix;
import java.nio.ByteBuffer;

/** Exercita a ponte Android/Python sem incluir eventos sintéticos no app. */
public class PinchCheck extends Instrumentation {
    private volatile MainActivity resumed;
    private long downTime;

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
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

    private void checkCodes() throws Exception {
        CodeScanner scanner = new CodeScanner();
        int width = 640, height = 360, stride = width + 16;
        byte[] data = new byte[stride * height];
        if (scanner.scan(ByteBuffer.wrap(data), width, height, stride) != null)
            throw new AssertionError("Falso positivo");
        for (BarcodeFormat format : new BarcodeFormat[]{BarcodeFormat.QR_CODE,
                BarcodeFormat.EAN_13, BarcodeFormat.CODE_128, BarcodeFormat.CODE_39,
                BarcodeFormat.EAN_8, BarcodeFormat.UPC_A}) {
            String value;
            switch (format) {
                case EAN_13: value = "7891234567895"; break;
                case EAN_8: value = "96385074"; break;
                case UPC_A: value = "036000291452"; break;
                default: value = "TIGER-320";
            }
            for (boolean rotate : new boolean[]{false, true}) {
                BitMatrix matrix = new MultiFormatWriter().encode(value, format,
                        rotate ? height : width, rotate ? width : height);
                for (int y = 0; y < height; y++) {
                    for (int x = 0; x < width; x++) {
                        boolean black = rotate ? matrix.get(y, width - 1 - x) : matrix.get(x, y);
                        data[y * stride + x] = (byte) (black ? 16 : 235);
                    }
                }
                Result code = scanner.scan(ByteBuffer.wrap(data), width, height, stride);
                if (code == null || !value.equals(code.getText()) || format != code.getBarcodeFormat())
                    throw new AssertionError(format + " rotação=" + rotate + " resultado=" + code);
            }
        }
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            checkCodes();
            startActivitySync(new Intent(getTargetContext(), MainActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
            MainActivity first = awaitLayout(null);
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
            result.putString("stream", "PASS");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            result.putString("stream", "FAIL " + android.util.Log.getStackTraceString(error));
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
