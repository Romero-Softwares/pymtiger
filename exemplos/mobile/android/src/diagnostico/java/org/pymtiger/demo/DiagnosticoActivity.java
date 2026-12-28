package org.pymtiger.demo;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.hardware.usb.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.*;
import static android.Manifest.permission.*;

public class DiagnosticoActivity extends Activity {
    private static final int NAVY = 0xff10243b, TEAL = 0xff006e66;
    private static final String[] NAMES = {"Sensores", "GPS", "Bluetooth", "BLE", "USB OTG"};
    private static final String[] SENSORS = {"accelerometer","gyroscope","compass","light","proximity","barometer"};
    private static AndroidHardware hardware;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Button[] tabs = new Button[NAMES.length];
    private LinearLayout form;
    private TextView result;
    private ScrollView scroll;
    private int page;
    private String ticket;
    private Runnable retry;
    private EditText address, service, characteristic, payload, count;
    private final List<JSONObject> endpoints = new ArrayList<>();
    private Spinner usb;

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private void style(View view, int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setCornerRadius(dp(12));
        bg.setColor(color);
        view.setBackground(bg);
        int pad = dp(view instanceof Button ? 8 : 12);
        view.setPadding(pad, dp(10), pad, dp(10));
    }

    private TextView label(LinearLayout parent, String text, int size) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(size);
        t.setTextColor(NAVY);
        t.setPadding(0, dp(10), 0, dp(6));
        parent.addView(t, -1, -2);
        return t;
    }

    private Button button(LinearLayout parent, String title, Runnable action) {
        Button b = new Button(this);
        b.setText(title);
        b.setAllCaps(false);
        b.setTextColor(Color.WHITE);
        style(b, TEAL);
        b.setOnClickListener(v -> {
            try { action.run(); }
            catch (Exception e) { show("Confira os dados e permissões. " + e.getMessage()); }
        });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                parent == form ? -1 : -2, -2);
        lp.setMargins(0, dp(4), dp(4), dp(4));
        parent.addView(b, lp);
        return b;
    }

    private EditText input(String name, String value) {
        label(form, name, 14);
        EditText e = new EditText(this);
        e.setSingleLine();
        e.setTextSize(16);
        e.setText(value);
        e.setTextColor(NAVY);
        e.setInputType(android.text.InputType.TYPE_CLASS_TEXT |
                android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        style(e, Color.WHITE);
        form.addView(e, -1, -2);
        return e;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (hardware == null) hardware = new AndroidHardware(getApplicationContext());
        getWindow().setStatusBarColor(NAVY);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xffedf3f6);
        root.setPadding(dp(16), dp(8), dp(16), dp(8));
        label(root, "Tiger Diagnóstico", 26).setTypeface(Typeface.DEFAULT_BOLD);
        label(root, Build.MANUFACTURER + "  " + Build.MODEL + "   /   Android " + Build.VERSION.RELEASE, 14);
        HorizontalScrollView strip = new HorizontalScrollView(this);
        LinearLayout row = new LinearLayout(this);
        strip.addView(row);
        root.addView(strip);
        for (int i=0; i<tabs.length; i++) {
            final int index = i;
            tabs[i] = button(row, NAMES[i], () -> open(index));
            tabs[i].setMinWidth(0);
            tabs[i].setMinimumWidth(0);
            tabs[i].setTextSize(13);
        }
        scroll = new ScrollView(this);
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(body);
        root.addView(scroll, -1, -1);
        form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        body.addView(form);
        label(body, "RESULTADO LOCAL", 13).setTypeface(Typeface.DEFAULT_BOLD);
        result = label(body, "", 15);
        result.setTextIsSelectable(true);
        result.setTextColor(Color.WHITE);
        style(result, NAVY);
        setContentView(root);
        open(0);
    }

    private void open(int index) {
        if (ticket != null) { show("Aguarde o fim da operação."); return; }
        if (form.getChildCount() > 0 && index == page) return;
        handler.removeCallbacksAndMessages(null);
        page = index;
        for (int i=0; i<tabs.length; i++) style(tabs[i], i == page ? TEAL : NAVY);
        form.removeAllViews();
        scroll.scrollTo(0,0);
        result.setText("Selecione um teste.");
        if (page == 0) {
            label(form, "Leituras dos sensores", 20);
            button(form, "Atualizar medições", () -> sensors(0));
            sensors(0);
        } else if (page == 1) {
            label(form, "Ative a localização precisa. Para uma nova posição, prefira um local aberto.", 16);
            button(form, "Última posição conhecida", () -> permission(() -> query("gps")));
            button(form, "Nova posição • até 30 s", () -> permission(() -> start(json("kind","gps","timeout",30000))));
        } else {
            if (page == 4) {
                label(form, "Conecte o periférico OTG e escolha uma porta Bulk.", 16);
                usb = new Spinner(this);
                form.addView(usb, -1, dp(56));
                button(form, "Atualizar portas USB", () -> { ports(); show(result.getText().toString()); });
                ports();
            } else {
                boolean ble = page == 3;
                label(form, ble ? "GATT • padrão de leitura da bateria" : "RFCOMM • porta serial pareada", 16);
                button(form, "Escolher dispositivo pareado", () -> permission(this::paired));
                address = input("Endereço Bluetooth", "");
                service = input("UUID do serviço", (ble ? "0000180f" : "00001101")+"-0000-1000-8000-00805f9b34fb");
                if (ble) characteristic = input("UUID da característica","00002a19-0000-1000-8000-00805f9b34fb");
            }
            if (page != 3) count = input("Leitura em bytes • 1 a 16384", "64");
            button(form, "Ler dados", () -> prepare(false));
            payload = input("Envio hexadecimal • " + (page == 3 ? "até 20" : "até 16384") + " bytes", "");
            button(form, "Revisar envio", () -> prepare(true));
        }
    }

    private void show(String message) {
        result.setText(message);
        scroll.post(() -> scroll.smoothScrollTo(0, Math.max(0, result.getTop() - dp(50))));
    }

    private void sensors(int attempt) {
        String[] titles = {"Acelerômetro","Giroscópio","Campo magnético","Luz","Proximidade","Pressão"};
        StringBuilder s = new StringBuilder();
        boolean waiting = false;
        try {
            for (int i=0; i<SENSORS.length; i++) {
                JSONObject r = hardware.query(SENSORS[i], null);
                if (i > 0) s.append("\n\n");
                s.append(titles[i]).append("\n");
                JSONArray values = r.optJSONArray("values");
                if (values == null) {
                    boolean pending = "pending".equals(r.optString("status"));
                    waiting |= pending;
                    s.append(pending ? (attempt < 12 ? "Aguardando…" : "Sem amostra") : "Indisponível");
                } else {
                    for (int k=0; k<values.length(); k++)
                        s.append(String.format(Locale.getDefault(), "%.2f  ", values.getDouble(k)));
                    s.append(r.optString("unit"));
                }
            }
            result.setText(s);
            if (waiting && attempt < 12) handler.postDelayed(() -> sensors(attempt+1), 250);
        } catch (Exception e) { show(e.toString()); }
    }

    private void permission(Runnable action) {
        String key = page == 1 ? ACCESS_FINE_LOCATION : BLUETOOTH_CONNECT;
        if (page == 4 || (page != 1 && Build.VERSION.SDK_INT < 31) || checkSelfPermission(key) == 0) {
            action.run();
            return;
        }
        retry = action;
        requestPermissions(page == 1 ? new String[]{ACCESS_COARSE_LOCATION,key} : new String[]{key}, 1);
    }

    @Override public void onRequestPermissionsResult(int code, String[] keys, int[] grants) {
        Runnable action = retry;
        retry = null;
        if (action != null && grants.length > 0 && grants[grants.length-1] == 0) action.run();
        else show("Permissão negada. Confira as permissões do aplicativo nos ajustes.");
    }

    private JSONObject query(String name) {
        try {
            JSONObject r = hardware.query(name, null);
            display(r);
            return r;
        } catch (Exception e) { show(e.toString()); return null; }
    }

    private void paired() {
        JSONObject r = query("paired");
        JSONArray list = r == null ? null : r.optJSONArray("devices");
        if (list == null) return;
        if (list.length() == 0) { show("Nenhum pareamento. Pareie nos ajustes do Android."); return; }
        String[] labels = new String[list.length()];
        for (int i=0; i<labels.length; i++) {
            JSONObject d = list.optJSONObject(i);
            labels[i] = d.optString("name","Bluetooth") + "\n" + d.optString("address");
        }
        new AlertDialog.Builder(this).setTitle("Pareados").setItems(labels, (dialog,i) -> {
            address.setText(list.optJSONObject(i).optString("address"));
            result.setText(labels[i]);
            scroll.scrollTo(0,0);
        }).show();
    }

    private void ports() {
        endpoints.clear();
        List<String> labels = new ArrayList<>();
        UsbManager manager = getSystemService(UsbManager.class);
        if (manager != null) for (UsbDevice d : manager.getDeviceList().values()) {
            for (int i=0; i<d.getInterfaceCount(); i++) {
                UsbInterface face = d.getInterface(i);
                for (int n=0; n<face.getEndpointCount(); n++) {
                    UsbEndpoint ep = face.getEndpoint(n);
                    if (ep.getType() != UsbConstants.USB_ENDPOINT_XFER_BULK) continue;
                    endpoints.add(json("device",d.getDeviceId(),"interface",i,"endpoint",ep.getAddress()));
                    labels.add(String.format(Locale.US,"%04X:%04X #%d • IF %d • %02X %s",
                            d.getVendorId(),d.getProductId(),d.getDeviceId(),i,ep.getAddress(),
                            ep.getDirection()==128 ? "IN" : "OUT"));
                }
            }
        }
        usb.setVisibility(labels.isEmpty() ? View.GONE : View.VISIBLE);
        usb.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item, labels));
        result.setText(labels.isEmpty() ? "Nenhuma porta USB Bulk disponível." : "Escolha IN para ler ou OUT para enviar.");
    }

    private static JSONObject json(Object... pairs) {
        JSONObject p = new JSONObject();
        try {
            for (int i=0; i<pairs.length; i+=2) p.put((String)pairs[i],pairs[i+1]);
        } catch (JSONException e) { throw new IllegalArgumentException(e); }
        return p;
    }

    private String uuid(EditText field) {
        String value = field.getText().toString().trim();
        if (!UUID.fromString(value).toString().equalsIgnoreCase(value))
            throw new IllegalArgumentException("UUID inválido");
        return value;
    }

    private void prepare(boolean write) {
        int size = write || page == 3 ? 0 : Integer.parseInt(count.getText().toString().trim());
        if (!write && page != 3 && (size < 1 || size > 16384)) {
            show("Informe de 1 a 16384 bytes."); return;
        }
        String data = write ? payload.getText().toString().replaceAll("\\s","") : "";
        if (write && (data.length() > (page == 3 ? 40 : 32768) || data.length()%2 != 0 ||
                !data.matches("[a-fA-F0-9]+"))) {
            show("Use pares hexadecimais dentro do limite indicado."); return;
        }
        JSONObject p;
        String target;
        try {
            if (page == 4) {
                int pos = usb.getSelectedItemPosition();
                if (pos < 0) { show("Conecte um dispositivo e atualize as portas."); return; }
                p = new JSONObject(endpoints.get(pos).toString());
                if (write == ((p.getInt("endpoint") & 128) != 0)) {
                    show("Selecione IN para ler ou OUT para enviar."); return;
                }
                target = usb.getSelectedItem().toString();
                UsbManager manager = getSystemService(UsbManager.class);
                UsbDevice device = null;
                for (UsbDevice d : manager.getDeviceList().values())
                    if (d.getDeviceId() == p.getInt("device")) device = d;
                if (device == null) { show("Dispositivo desconectado. Atualize as portas."); return; }
                if (!manager.hasPermission(device)) {
                    Intent intent = new Intent(getPackageName()+".USB").setPackage(getPackageName());
                    manager.requestPermission(device, PendingIntent.getBroadcast(this,0,intent,PendingIntent.FLAG_IMMUTABLE));
                    show("Autorize o USB no Android e repita a operação.");
                    return;
                }
                p.put("kind","usb");
            } else {
                target = address.getText().toString().trim().toUpperCase(Locale.ROOT);
                if (!android.bluetooth.BluetoothAdapter.checkBluetoothAddress(target)) {
                    show("Use um endereço como AA:BB:CC:DD:EE:FF."); return;
                }
                p = json("kind", page == 3 ? "ble" : "rfcomm","address",target,"service",uuid(service));
                if (page == 3) {
                    p.put("characteristic",uuid(characteristic));
                    target += "\n" + p.getString("characteristic");
                }
            }
            p.put("data",data).put("read",size).put("timeout",10000);
        } catch (JSONException e) { show(e.toString()); return; }
        if (!write) permission(() -> start(p));
        else new AlertDialog.Builder(this).setTitle("Enviar " + data.length()/2 + " bytes?")
                .setMessage(target + "\n\n" + data + "\n\nConfirme apenas comandos conhecidos.")
                .setNegativeButton("Cancelar",null)
                .setPositiveButton("Enviar",(dialog,which) -> permission(() -> start(p))).show();
    }

    private void start(JSONObject p) {
        if (ticket != null) { show("Operação em andamento."); return; }
        try {
            JSONObject r = hardware.query("start",new JSONArray().put(p));
            if (!r.has("ticket")) { display(r); return; }
            ticket = r.getString("ticket");
            show("Aguardando resposta • até " + p.getInt("timeout")/1000 + " s");
            handler.postDelayed(this::poll,200);
        } catch (Exception e) { show(e.toString()); }
    }

    private void poll() {
        try {
            JSONObject r = hardware.query("poll",new JSONArray().put(ticket));
            if ("pending".equals(r.optString("status"))) {
                handler.postDelayed(this::poll,200);
                return;
            }
            ticket = null;
            display(r);
        } catch (Exception e) { ticket = null; show(e.toString()); }
    }

    private void display(JSONObject r) throws JSONException {
        String state = r.optString("status");
        switch (state) {
            case "ok":
                if (r.has("latitude")) {
                    show("Latitude  " + r.getDouble("latitude") + "\nLongitude  " + r.getDouble("longitude")
                            + (r.has("accuracy_m") ? "\nPrecisão  " + r.optString("accuracy_m") + " m" : "")
                            + "\n" + java.text.DateFormat.getDateTimeInstance().format(new Date(r.getLong("time_ms"))));
                } else if (r.has("hex")) {
                    show("Enviados  " + r.optInt("written") + " bytes\nRecebidos  " +
                            r.getString("hex").length()/2 + " bytes\n" + r.getString("hex"));
                }
                break;
            case "no_fix": show("Sem posição anterior. Solicite uma nova posição."); break;
            case "disabled": show("Ative o recurso nos ajustes do Android."); break;
            case "unavailable": show("Recurso indisponível neste aparelho."); break;
            case "permission_denied": show("Permissão negada pelo Android."); break;
            case "timeout": show("Tempo esgotado. Confira o dispositivo antes de repetir."); break;
            case "not_paired": show("Pareie o dispositivo nos ajustes."); break;
            case "partial": show("Envio parcial de " + r.optInt("written") + " bytes."); break;
            case "not_found": show("Dispositivo ou característica não encontrado."); break;
            case "unsupported": show("Operação incompatível com a característica."); break;
            case "busy": show("Recurso ocupado."); break;
            default: show("Falha na operação (" + state + "). Verifique a conexão.");
        }
    }

    @Override protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
