package org.pymtiger.demo;

import android.app.Instrumentation;
import android.content.Intent;
import android.os.*;
import java.lang.reflect.Field;
import java.util.*;
import java.util.concurrent.*;

public final class BridgeCheck {
    public final String body;
    private BridgeCheck(String value) { body = value; }

    private static int refs() {
        return TigerApp.request(0, "references", "").toInt();
    }

    static void awaitRelease(Instrumentation test) {
        long end = SystemClock.elapsedRealtime() + 10000;
        do {
            test.waitForIdleSync();
            if (refs() == 0) return;
            SystemClock.sleep(100);
        } while (SystemClock.elapsedRealtime() < end);
        throw new AssertionError("Referências após fechar a atividade: " + refs());
    }

    private static void expectError(Runnable action, String message) {
        try {
            action.run();
            throw new AssertionError("Erro esperado: " + message);
        } catch (IllegalStateException error) {
            if (!error.getMessage().contains(message)) throw error;
        }
    }

    private static void worker(int id) {
        BridgeCheck probe = new BridgeCheck("ação 🚀 " + id);
        for (int i = 0; i < 100; i++) {
            PyObject module = PyObject.module("builtins");
            try (PyObject py = module) {
                if (i % 20 == 0) {
                    expectError(() -> py.callAttr("int", "abc"), "ValueError");
                    expectError(() -> py.callAttr("setattr", probe, "absent", 1),
                            "NoSuchFieldException");
                }
                if (!probe.body.equals(py.callAttr("getattr", probe, "body").toString()))
                    throw new AssertionError("Escopo Java incorreto");
            }
            if (i == 0) expectError(() -> module.get("int"), "KeyError");
        }
    }

    static int batches(Bundle args) {
        int count = Integer.parseInt(args.getString("batches", "5"));
        if (count < 5 || count > 500) throw new IllegalArgumentException("batches: 5-500");
        return count;
    }

    static String run(int batches) throws Exception {
        StringBuilder log = new StringBuilder(Build.MANUFACTURER + " " + Build.MODEL +
                " API=" + Build.VERSION.SDK_INT + " ABI=" + Build.SUPPORTED_ABIS[0]);
        int base = refs();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            for (int batch = 0; batch <= batches; batch++) {
                long start = SystemClock.elapsedRealtime();
                List<Callable<Void>> tasks = new ArrayList<>();
                for (int i = 0; i < 4; i++) {
                    final int id = i;
                    tasks.add(() -> { worker(id); return null; });
                }
                for (Future<Void> f : pool.invokeAll(tasks, 60, TimeUnit.SECONDS)) f.get();
                int count = refs();
                if (count != base) throw new AssertionError("refs " + base + " -> " + count);
                log.append("\nbatch=").append(batch).append(" cycles=400 refs=").append(count)
                        .append(memory()).append(" ms=").append(SystemClock.elapsedRealtime() - start);
            }
        } finally {
            pool.shutdownNow();
        }
        return log.toString();
    }

    static String memory() {
        Runtime rt = Runtime.getRuntime();
        rt.gc();
        rt.runFinalization();
        rt.gc();
        SystemClock.sleep(150);
        return " native=" + Debug.getNativeHeapAllocatedSize() +
                " java=" + (rt.totalMemory() - rt.freeMemory()) +
                " gc=" + Debug.getRuntimeStat("art.gc.gc-count");
    }

    static void cameras(Instrumentation test, int cycles) throws Exception {
        Field session = CameraActivity.class.getDeclaredField("session");
        session.setAccessible(true);
        for (int i = 0; i < cycles; i++) {
            CameraActivity camera = (CameraActivity)test.startActivitySync(
                    new Intent(test.getTargetContext(), CameraActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            try {
                await(test, camera, session, true);
                test.runOnMainSync(() -> test.callActivityOnPause(camera));
                await(test, camera, session, false);
                test.runOnMainSync(() -> test.callActivityOnResume(camera));
                await(test, camera, session, true);
            } finally {
                test.runOnMainSync(camera::finish);
            }
            await(test, camera, session, false);
        }
    }

    private static void await(Instrumentation test, CameraActivity camera, Field field,
                              boolean open) {
        long end = SystemClock.elapsedRealtime() + 10000;
        while (SystemClock.elapsedRealtime() < end) {
            boolean[] ok = {false};
            test.runOnMainSync(() -> {
                try { ok[0] = (field.get(camera) != null) == open; }
                catch (IllegalAccessException error) { throw new AssertionError(error); }
            });
            if (ok[0]) return;
            SystemClock.sleep(100);
        }
        throw new AssertionError("Câmera, sessão esperada aberta=" + open);
    }
}
