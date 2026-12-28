package org.pymtiger.demo;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.hardware.camera2.*;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.os.Bundle;
import android.util.Size;
import android.view.Gravity;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.Toast;
import android.graphics.ImageFormat;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.widget.TextView;
import org.pymtiger.demo.CodeScanner.Result;
import java.util.Arrays;
import java.util.Collections;
import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicBoolean;

/** Prévia local. Cada abertura pertence a uma única superfície em primeiro plano. */
public final class CameraActivity extends Activity implements SurfaceHolder.Callback {
    private SurfaceView view;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private boolean active, ready, opening;
    private int generation;
    private HandlerThread worker;
    private HandlerThread decoder;
    private ImageReader frames;
    private boolean continuousFocus;
    private TextView status;
    private volatile boolean paused;
    private static final String PROMPT = "Aponte para um QR Code ou código de barras";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout frame = new FrameLayout(this);
        view = new SurfaceView(this);
        view.getHolder().addCallback(this);
        frame.addView(view, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        status = new TextView(this);
        status.setTextColor(0xffffffff);
        status.setBackgroundColor(0xcc111111);
        status.setGravity(Gravity.CENTER);
        status.setPadding(24, 24, 24, 24);
        status.setTextSize(17);
        status.setMaxLines(6);
        status.setText(PROMPT);
        status.setOnClickListener(v -> {
            if (paused) {
                status.setText(PROMPT);
                paused = false;
            }
        });
        frame.addView(status, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));
        Button close = new Button(this);
        close.setText("Fechar câmera");
        close.setOnClickListener(v -> finish());
        frame.addView(close, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));
        setContentView(frame);
    }

    @Override protected void onResume() {
        super.onResume();
        active = true;
        startPreview();
    }

    @Override protected void onPause() {
        active = false;
        release();
        super.onPause();
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {}

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int w, int h) {
        ready = true;
        startPreview();
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        ready = false;
        release();
    }

    private void release() {
        generation++;
        opening = false;
        if (session != null) session.close();
        if (camera != null) camera.close();
        if (frames != null) {
            ImageReader old = frames;
            old.setOnImageAvailableListener(null, null);
            new Handler(worker.getLooper()).post(old::close);
            worker.quitSafely();
            decoder.quit();
            decoder = null;
            frames = null;
            worker = null;
        }
        session = null;
        camera = null;
    }

    private void fail(int token) {
        if (token != generation) return;
        release();
        Toast.makeText(this, "Câmera indisponível. Confira a permissão e o acesso à câmera.",
                Toast.LENGTH_LONG).show();
        finish();
    }

    private void startPreview() {
        if (!active || !ready || opening || isFinishing()) return;
        final int token = ++generation;
        opening = true;
        try {
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                fail(token);
                return;
            }
            CameraManager manager = getSystemService(CameraManager.class);
            String[] ids = manager.getCameraIdList();
            if (ids.length == 0) { fail(token); return; }
            String selected = ids[0];
            for (String id : ids) {
                if (Integer.valueOf(CameraCharacteristics.LENS_FACING_BACK).equals(
                        manager.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING))) {
                    selected = id;
                    break;
                }
            }
            CameraCharacteristics info = manager.getCameraCharacteristics(selected);
            int[] modes = info.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES);
            continuousFocus = false;
            if (modes != null) for (int mode : modes) {
                if (mode == CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE) continuousFocus = true;
            }
            StreamConfigurationMap map = info.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
            Size[] sizes = map == null ? null : map.getOutputSizes(SurfaceHolder.class);
            if (sizes == null || sizes.length == 0) { fail(token); return; }
            Size size = sizes[0];
            for (Size s : sizes) {
                if (Math.abs(s.getWidth() - 960) < Math.abs(size.getWidth() - 960)) size = s;
            }
            int rotation = getWindowManager().getDefaultDisplay().getRotation() * 90;
            boolean swap = (info.get(CameraCharacteristics.SENSOR_ORIENTATION) + rotation) % 180 != 0;
            int w = swap ? size.getHeight() : size.getWidth();
            int h = swap ? size.getWidth() : size.getHeight();
            FrameLayout frame = (FrameLayout) view.getParent();
            float scale = Math.min((float) frame.getWidth() / w, (float) frame.getHeight() / h);
            view.setLayoutParams(new FrameLayout.LayoutParams(Math.round(w * scale),
                    Math.round(h * scale), Gravity.CENTER));
            view.getHolder().setFixedSize(size.getWidth(), size.getHeight());
            startScanner(token, map.getOutputSizes(ImageFormat.YUV_420_888));
            manager.openCamera(selected, new CameraDevice.StateCallback() {
                @Override public void onOpened(CameraDevice device) {
                    if (token != generation) { device.close(); return; }
                    camera = device;
                    configure(token, view.getHolder().getSurface());
                }
                @Override public void onDisconnected(CameraDevice device) {
                    device.close();
                    fail(token);
                }
                @Override public void onError(CameraDevice device, int error) {
                    device.close();
                    fail(token);
                }
            }, null);
        } catch (CameraAccessException | RuntimeException error) {
            fail(token);
        }
    }

    private void startScanner(int token, Size[] sizes) {
        if (sizes == null || sizes.length == 0) {
            status.setText("Leitor indisponível nesta câmera");
            return;
        }
        Size size = sizes[0];
        for (Size s : sizes) {
            if (Math.abs(s.getWidth() - 1280) < Math.abs(size.getWidth() - 1280)) size = s;
        }
        frames = ImageReader.newInstance(size.getWidth(), size.getHeight(), ImageFormat.YUV_420_888, 2);
        worker = new HandlerThread("PyMTigerScanner");
        worker.start();
        decoder = new HandlerThread("TigerDecoder", android.os.Process.THREAD_PRIORITY_BACKGROUND);
        decoder.start();
        final int sizeWidth = size.getWidth(), sizeHeight = size.getHeight();
        Handler decode = new Handler(decoder.getLooper());
        frames.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
            final CodeScanner scanner = new CodeScanner();
            final AtomicBoolean busy = new AtomicBoolean();
            final byte[] pixels = new byte[sizeWidth * sizeHeight];
            long next;

            @Override public void onImageAvailable(ImageReader reader) {
                try (Image image = reader.acquireLatestImage()) {
                    long now = SystemClock.elapsedRealtime();
                    if (image == null || paused || busy.get() || now < next) return;
                    next = now + 150;
                    Image.Plane y = image.getPlanes()[0];
                    ByteBuffer src = y.getBuffer();
                    int base = src.position();
                    for (int row = 0; row < sizeHeight; row++) {
                        src.position(base + row * y.getRowStride());
                        src.get(pixels, row * sizeWidth, sizeWidth);
                    }
                }
                // Liberar a imagem antes de analisar. Não enfileirar quadros antigos.
                busy.set(true);
                decode.post(() -> {
                    try {
                        analyze();
                    } finally {
                        busy.set(false);
                    }
                });
            }

            private void analyze() {
                Result result = scanner.scan(ByteBuffer.wrap(pixels), sizeWidth, sizeHeight, sizeWidth);
                if (result != null) runOnUiThread(() -> {
                    if (token != generation || paused) return;
                    paused = true;
                    status.setText(result.getBarcodeFormat() + " · Ler outro\n" + result.getText());
                });
            }
        }, new Handler(worker.getLooper()));
    }

    private void configure(int token, Surface target) {
        try {
            CaptureRequest.Builder request = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            if (continuousFocus) request.set(CaptureRequest.CONTROL_AF_MODE,
                    CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            request.addTarget(target);
            Surface analysis = frames == null ? null : frames.getSurface();
            if (analysis != null) request.addTarget(analysis);
            camera.createCaptureSession(analysis == null ? Collections.singletonList(target)
                    : Arrays.asList(target, analysis),
                    new CameraCaptureSession.StateCallback() {
                @Override public void onConfigured(CameraCaptureSession current) {
                    if (token != generation) { current.close(); return; }
                    session = current;
                    try {
                        current.setRepeatingRequest(request.build(), null, null);
                    } catch (CameraAccessException | RuntimeException error) {
                        fail(token);
                    }
                }
                @Override public void onConfigureFailed(CameraCaptureSession current) {
                    fail(token);
                }
            }, null);
        } catch (CameraAccessException | RuntimeException error) {
            fail(token);
        }
    }
}
