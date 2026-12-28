package org.pymtiger.demo;

import android.app.Activity;
import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.provider.Settings;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Toast;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Bundle;
import android.view.MotionEvent;
import android.view.View;

public class MainActivity extends Activity {
    private PyObject panel;
    private Surface surface;
    private Button camera;
    private static final int CAMERA_REQUEST = 12;

    @Override public void onCreate(Bundle state) {
        setTheme(android.R.style.Theme_Material_NoActionBar);
        super.onCreate(state);
        double zoom = state == null ? 1 : state.getDouble("zoom", 1);
        try (PyObject module = PyObject.module("painel")) {
            panel = module.callAttr("Painel", zoom);
        }
        surface = new Surface();
        camera = new Button(this);
        camera.setOnClickListener(v -> openCamera());
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.addView(surface, new LinearLayout.LayoutParams(-1, 0, 1));
        layout.addView(camera, new LinearLayout.LayoutParams(-1, -2));
        setContentView(layout);
    }

    private boolean granted() {
        return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
    }

    private String cameraAction() {
        boolean available = getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY);
        boolean blocked = getPreferences(MODE_PRIVATE).getBoolean("blocked", false)
                && !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA);
        try (PyObject module = PyObject.module("pymtiger.mobile.camera")) {
            return module.callAttr("camera_action", available, granted(), blocked).toString();
        }
    }

    @Override protected void onDestroy() {
        if (panel != null) panel.close();
        panel = null;
        super.onDestroy();
    }

    @Override protected void onResume() {
        super.onResume();
        if (granted()) getPreferences(MODE_PRIVATE).edit().remove("blocked").apply();
        refreshCamera();
    }

    private void refreshCamera() {
        String action = cameraAction();
        camera.setEnabled(!action.equals("unavailable"));
        switch (action) {
            case "unavailable": camera.setText("Câmera indisponível"); break;
            case "settings": camera.setText("Câmera · abrir configurações"); break;
            case "preview": camera.setText("Abrir câmera"); break;
            default: camera.setText("Permitir câmera");
        }
    }

    private void openCamera() {
        switch (cameraAction()) {
            case "request":
                requestPermissions(new String[]{Manifest.permission.CAMERA}, CAMERA_REQUEST);
                break;
            case "settings":
                startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.parse("package:" + getPackageName())));
                break;
            case "preview":
                startActivity(new Intent(this, CameraActivity.class));
                break;
            default: refreshCamera();
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        super.onRequestPermissionsResult(code, names, results);
        if (code != CAMERA_REQUEST || results.length == 0) return;
        if (results[0] == PackageManager.PERMISSION_GRANTED && granted()) {
            openCamera();
        } else {
            getPreferences(MODE_PRIVATE).edit().putBoolean("blocked",
                    !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA)).apply();
            refreshCamera();
            Toast.makeText(this, "Permissão negada. O painel continua disponível.",
                    Toast.LENGTH_LONG).show();
        }
    }

    double zoom() { return panel.get("zoom").toDouble(); }
    int contacts() { return panel.callAttr("contacts").toInt(); }

    @Override protected void onSaveInstanceState(Bundle state) {
        state.putDouble("zoom", zoom());
        super.onSaveInstanceState(state);
    }

    @Override protected void onPause() {
        panel.callAttr("cancel");
        surface.invalidate();
        super.onPause();
    }

    private class Surface extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float density = getResources().getDisplayMetrics().density;

        Surface() {
            super(MainActivity.this);
        }

        @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
            if (panel != null && w > 0 && h > 0) panel.callAttr("resize", w, h, density);
        }

        @Override protected void onDraw(Canvas canvas) {
            if (panel == null) return;
            float scale;
            try (PyObject screen = panel.get("screen")) {
                scale = screen.get("density").toFloat();
            }
            canvas.save();
            canvas.scale(scale, scale);
            panel.callAttr("draw", canvas, paint);
            canvas.restore();
        }

        private void contact(MotionEvent e, int i, String phase) {
            panel.callAttr("touch", phase, e.getPointerId(i), e.getX(i), e.getY(i));
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            // A remoção da janela pode enviar ACTION_CANCEL após onDestroy.
            if (panel == null) return false;
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    panel.callAttr("cancel");
                    contact(e, e.getActionIndex(), "down");
                    break;
                case MotionEvent.ACTION_POINTER_DOWN:
                    contact(e, e.getActionIndex(), "down");
                    break;
                case MotionEvent.ACTION_MOVE:
                    for (int i = 0; i < e.getPointerCount(); i++) contact(e, i, "move");
                    break;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_POINTER_UP:
                    contact(e, e.getActionIndex(), "up");
                    break;
                case MotionEvent.ACTION_CANCEL:
                    panel.callAttr("cancel");
                    break;
                default:
                    return false;
            }
            invalidate();
            return true;
        }
    }
}
