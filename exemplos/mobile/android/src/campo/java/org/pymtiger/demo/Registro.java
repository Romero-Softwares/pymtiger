package org.pymtiger.demo;

import android.content.*;
import android.database.Cursor;
import android.database.sqlite.*;
import java.io.*;
import java.text.SimpleDateFormat;
import java.util.*;

final class Registro extends SQLiteOpenHelper {
    final PyObject app = PyObject.module("campo");
    final PyObject checklist = app.get("checklist");
    final int mask = checklist.get("mask").toInt();
    final String pending = "(itens & " + mask + ") <> " + mask;
    Registro(Context c) { super(c, "campo.db", null, 1); }

    @Override public void close() {
        super.close();
        checklist.close();
        app.close();
    }

    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE ronda(id INTEGER PRIMARY KEY, instante INTEGER, ativo TEXT,"
                + " nota TEXT, itens INTEGER, pico REAL)");
    }
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        throw new IllegalStateException("Versão incompatível");
    }
    void salvar(String ativo, String nota, int itens, float pico) {
        ContentValues v = new ContentValues();
        v.put("instante", System.currentTimeMillis());
        v.put("ativo", ativo);
        v.put("nota", nota);
        v.put("itens", itens);
        if (pico >= 0) v.put("pico", pico);
        getWritableDatabase().insertOrThrow("ronda", null, v);
    }
    Cursor listar(boolean pendentes, int limite) {
        return getReadableDatabase().rawQuery("SELECT id,instante,ativo,nota,itens,pico FROM ronda"
                + (pendentes ? " WHERE " + pending : "") + " ORDER BY id DESC"
                + (limite > 0 ? " LIMIT " + limite : ""), null);
    }
    static String data(Cursor c) {
        return new SimpleDateFormat("dd/MM/yyyy HH:mm", Locale.US).format(new Date(c.getLong(1)));
    }
    private static String campo(String s) {
        if (s.trim().matches("(?s)^[=+@-].*")) s = "'" + s;
        return "\"" + s.replace("\"","\"\"") + "\"";
    }
    void exportar(OutputStream out) throws IOException {
        if (out == null) throw new IOException();
        try (Writer w = new BufferedWriter(new OutputStreamWriter(out,"UTF-8"));
             Cursor c = listar(false, 0)) {
            w.write("\ufeffData;Equipamento;" + checklist.callAttr("csv_columns")
                    + ";Pico (m/s²);Observações\r\n");
            while (c.moveToNext()) {
                w.write(data(c) + ";" + campo(c.getString(2)));
                for (int i = 0; i < Integer.bitCount(mask); i++)
                    w.write((c.getInt(4) & (1 << i)) != 0 ? ";Sim" : ";Não");
                w.write(";" + (c.isNull(5) ? "" : c.getString(5).replace('.', ','))
                        + ";" + campo(c.getString(3)) + "\r\n");
            }
        }
    }
}
