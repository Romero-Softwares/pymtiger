package org.pymtiger.demo;

import android.app.*;
import android.content.Intent;
import android.database.Cursor;
import android.os.Bundle;
import java.io.ByteArrayOutputStream;

public final class CampoCheck extends Instrumentation {
    private int batches;

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        batches = BridgeCheck.batches(args);
        start();
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            waitForIdleSync();
            result.putString("bridge", BridgeCheck.run(batches));
            CampoActivity a = (CampoActivity)startActivitySync(new Intent(getTargetContext(),
                    CampoActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            runOnMainSync(() -> {
                a.zerar();
                a.amostra(3,4,0);
                a.amostra(0,0,2);
                if(a.pico!=5 || a.grafico.n!=2 || a.grafico.y[89]!=2 ||
                        !a.leitura.getText().toString().contains("pico 5,00"))
                    throw new AssertionError("Monitor Python");
                a.zerar();
                a.amostra(0,0,1);
                if(a.pico!=1 || a.grafico.n!=1) throw new AssertionError("Zerar pico");
                a.ativo.setText("Motor-07");
                a.nota.setText("Teste; campo");
                a.checks[0].setChecked(true);
                a.checks[1].setChecked(true);
                a.body.getChildAt(2).performClick();
            });
            try (Registro db = new Registro(a); Cursor c = db.listar(true, 1)) {
                if (!a.historico || !c.moveToFirst() || !c.getString(2).equals("Motor-07")
                        || c.getInt(4) != 3) throw new AssertionError("Histórico");
                ByteArrayOutputStream csv = new ByteArrayOutputStream();
                db.exportar(csv);
                String s = csv.toString("UTF-8");
                if (!s.contains("\"Motor-07\";Sim;Sim;Não;") || !s.contains("\"Teste; campo\""))
                    throw new AssertionError("CSV");
            }
            runOnMainSync(a::finish);
            BridgeCheck.awaitRelease(this);
            result.putString("campo", "OK monitor Python + SQLite + filtro + CSV");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable e) {
            result.putString("campo", e.toString());
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
