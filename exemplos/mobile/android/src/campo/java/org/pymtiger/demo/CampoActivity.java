package org.pymtiger.demo;

import android.app.*;
import android.content.*;
import android.database.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.hardware.*;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.*;
import android.widget.*;
import java.io.IOException;
import java.util.Locale;

public class CampoActivity extends Activity implements SensorEventListener {
    public static final int BG=0xff091722, CARD=0xff132b3b, GREEN=0xff60e5be,
            WHITE=0xfff3f8fc, SUB=0xffadc5d5, GOLD=0xffffca76;
    String[] items;
    Registro db;
    SensorManager manager;
    Sensor sensor;
    public LinearLayout body;
    public EditText ativo, nota;
    PyObject movimento;
    int componentes;
    String espera;
    CheckBox[] checks;
    TextView leitura;
    Grafico grafico;
    float pico=-1;
    boolean historico, filtro;
    int limite=20;

    int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    GradientDrawable fundo(int cor) {
        GradientDrawable d=new GradientDrawable();
        d.setCornerRadius(dp(16));
        d.setColor(cor);
        return d;
    }
    public LinearLayout bloco(LinearLayout parent, boolean horizontal) {
        LinearLayout b=new LinearLayout(this);
        b.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        if (parent!=null) parent.addView(b,-1,-2);
        return b;
    }
    public LinearLayout cartao() {
        LinearLayout b=bloco(body,false);
        b.setBackground(fundo(CARD));
        b.setPadding(dp(16),dp(12),dp(16),dp(12));
        ((LinearLayout.LayoutParams)b.getLayoutParams()).topMargin=dp(12);
        return b;
    }
    public TextView texto(LinearLayout b,String s,int size,int color) {
        TextView t=new TextView(this);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setPadding(0,dp(3),0,dp(3));
        if (size>=18) t.setTypeface(Typeface.DEFAULT_BOLD);
        b.addView(t,-1,-2);
        return t;
    }
    void botao(LinearLayout b,String s,boolean principal,View.OnClickListener click) {
        Button a=new Button(this);
        a.setAllCaps(false);
        a.setText(s);
        a.setTextColor(principal?BG:WHITE);
        a.setBackground(fundo(principal?GREEN:0xff203d50));
        a.setOnClickListener(click);
        boolean row=b.getOrientation()==LinearLayout.HORIZONTAL;
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(row?0:-1,-2,row?1:0);
        p.setMargins(0,dp(10),row && b.getChildCount()==0?dp(6):0,0);
        b.addView(a,p);
    }
    public EditText entrada(LinearLayout b,String hint,int max) {
        EditText e=new EditText(this);
        e.setHint(hint);
        e.setHintTextColor(SUB);
        e.setSingleLine();
        e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(max)});
        b.addView(e,-1,-2);
        return e;
    }
    @Override public void onCreate(Bundle state) {
        setTheme(android.R.style.Theme_Material_NoActionBar);
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        db=new Registro(this);
        manager=getSystemService(SensorManager.class);
        sensor=manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
        LinearLayout root=bloco(null,false);
        root.setBackgroundColor(BG);
        root.setPadding(dp(18),dp(12),dp(18),dp(10));
        texto(root,"PYMTIGER   /   CAMPO",13,GREEN).setLetterSpacing(.14f);
        LinearLayout tabs=bloco(root,true);
        botao(tabs,"Inspeção",false,v->mostrar(false));
        botao(tabs,"Histórico",false,v->mostrar(true));
        ScrollView scroll=new ScrollView(this);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        body=bloco(null,false);
        scroll.addView(body);
        setContentView(root);
        movimento=db.app.callAttr("Monitor");
        db.app.callAttr("montar",this);
        componentes=body.getChildCount();
        if(state!=null) {
            ativo.setText(state.getString("ativo"));
            nota.setText(state.getString("nota"));
            for(int i=0;i<checks.length;i++) checks[i].setChecked(state.getBoolean("c"+i));
            pico=state.getFloat("pico",-1);
            if(pico>=0) movimento.put("peak",pico);
            filtro=state.getBoolean("filtro");
        }
        mostrar(state!=null && state.getBoolean("hist"));
    }
    public void monitor(LinearLayout parent,String label,int samples,int height,double scale) {
        if(samples<2 || samples>4096 || height<1 || !(scale>0))
            throw new IllegalArgumentException("Configuração de gráfico inválida");
        espera=label;
        leitura=texto(parent,label,21,GREEN);
        grafico=new Grafico(samples,(float)scale);
        parent.addView(grafico,-1,dp(height));
    }
    public void acao(LinearLayout parent,String label,String action) {
        switch(action) {
            case "zerar": botao(parent,label,false,v->zerar()); break;
            case "camera": botao(parent,label,false,v->startActivity(new Intent(this,MainActivity.class))); break;
            case "salvar": botao(parent,label,true,v->salvar()); break;
            default: throw new IllegalArgumentException(action);
        }
    }
    public void lista(LinearLayout form) {
        items=db.checklist.callAttr("labels").toJava(String[].class);
        checks=new CheckBox[items.length];
        for(int i=0;i<checks.length;i++) {
            checks[i]=new CheckBox(this);
            checks[i].setText(items[i]);
            checks[i].setMinHeight(dp(46));
            form.addView(checks[i],-1,-2);
        }
        TextView resumo=texto(form,resumo(),16,GREEN);
        for(CheckBox check:checks)
            check.setOnCheckedChangeListener((button,checked)->resumo.setText(resumo()));
    }
    @Override protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        b.putString("ativo",ativo.getText().toString());
        b.putString("nota",nota.getText().toString());
        for(int i=0;i<checks.length;i++) b.putBoolean("c"+i,checks[i].isChecked());
        b.putFloat("pico",pico);
        b.putBoolean("hist",historico);
        b.putBoolean("filtro",filtro);
    }
    void aviso(String s) { Toast.makeText(this,s,Toast.LENGTH_SHORT).show(); }
    int marcados() {
        int bits=0;
        for(int i=0;i<checks.length;i++) if(checks[i].isChecked()) bits|=1<<i;
        return bits;
    }
    String resumo() { return db.app.callAttr("resumo",marcados()).toString(); }
    void salvar() {
        String nome=ativo.getText().toString().trim();
        int bits=marcados();
        String erro=db.app.callAttr("validar",nome,nota.getText().toString(),bits).toString();
        if(!erro.isEmpty()) {
            ativo.setError(erro);
            ativo.requestFocus();
            return;
        }
        try { db.salvar(nome,nota.getText().toString(),bits,pico); }
        catch(SQLException e) { aviso("Falha ao gravar. Confira o espaço livre."); return; }
        ativo.setText("");
        nota.setText("");
        for(CheckBox c:checks) c.setChecked(false);
        zerar();
        filtro=false;
        limite=20;
        mostrar(true);
        aviso("Inspeção salva no aparelho");
    }
    void mostrar(boolean hist) {
        historico=hist;
        body.removeViews(componentes,body.getChildCount()-componentes);
        for(int i=0;i<componentes;i++) body.getChildAt(i).setVisibility(hist?View.GONE:View.VISIBLE);
        LinearLayout root=(LinearLayout)body.getParent().getParent();
        LinearLayout tabs=(LinearLayout)root.getChildAt(1);
        for(int i=0;i<2;i++) {
            Button tab=(Button)tabs.getChildAt(i);
            boolean selected=hist==(i==1);
            tab.setBackground(fundo(selected?GREEN:CARD));
            tab.setTextColor(selected?BG:WHITE);
        }
        ((ScrollView)body.getParent()).scrollTo(0,0);
        if(hist) {
            manager.unregisterListener(this);
            listar();
        } else if(hasWindowFocus()) iniciar();
    }
    void listar() {
        LinearLayout top=cartao();
        try(Cursor totals=db.getReadableDatabase().rawQuery(
                "SELECT count(*),count(CASE WHEN "+db.pending+" THEN 1 END) FROM ronda",null)) {
            totals.moveToFirst();
            texto(top,totals.getInt(0)+" registros  ·  "+totals.getInt(1)+" pendentes",18,WHITE);
        }
        LinearLayout actions=bloco(top,true);
        botao(actions,filtro?"Mostrar todos":"Só pendentes",false,v->{ filtro=!filtro; mostrar(true); });
        botao(actions,"Exportar tudo",true,v->{
            try {
                startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE).setType("text/csv")
                        .putExtra(Intent.EXTRA_TITLE,"inspecoes.csv"),10);
            } catch(ActivityNotFoundException e) { aviso("Seletor de arquivos indisponível"); }
        });
        try(Cursor c=db.listar(filtro,limite+1)) {
            if(c.getCount()==0) texto(top,"Nenhum registro nesta lista.",15,SUB);
            while(c.moveToNext() && c.getPosition()<limite) {
                LinearLayout item=cartao();
                int bits=c.getInt(4);
                texto(item,Registro.data(c)+"   ·   #"+c.getLong(0),13,SUB);
                texto(item,c.getString(2),20,WHITE);
                texto(item,db.app.callAttr("resumo",bits)+"   ·   "+
                        (c.isNull(5)?"Sem leitura":format("Pico %.2f m/s²",c.getFloat(5))),15,
                        (bits & db.mask)==db.mask?GREEN:GOLD);
                for(int i=0;i<items.length;i++) if((bits&(1<<i))==0) texto(item,"Verificar · "+items[i],14,GOLD);
                if(!c.getString(3).isEmpty()) texto(item,c.getString(3),15,WHITE);
            }
            if(c.getCount()>limite) botao(body,"Ver mais",false,v->{ limite+=20; mostrar(true); });
        }
    }
    @Override protected void onActivityResult(int code,int result,Intent data) {
        super.onActivityResult(code,result,data);
        if(code==10 && result==RESULT_OK && data!=null && data.getData()!=null) {
            try {
                db.exportar(getContentResolver().openOutputStream(data.getData(),"wt"));
                aviso("CSV exportado");
            } catch(IOException | RuntimeException e) { aviso("Falha ao exportar CSV"); }
        }
    }
    void iniciar() {
        if(!historico && (sensor==null || !manager.registerListener(this,sensor,SensorManager.SENSOR_DELAY_UI)))
            leitura.setText("Sensor indisponível");
    }
    @Override protected void onResume() { super.onResume(); iniciar(); }
    @Override protected void onPause() { manager.unregisterListener(this); super.onPause(); }
    @Override protected void onDestroy() {
        if (movimento != null) movimento.close();
        if (db != null) db.close();
        super.onDestroy();
    }
    void zerar() {
        movimento.callAttr("reset");
        pico=-1;
        grafico.n=0;
        grafico.invalidate();
        leitura.setText(sensor==null?"Sensor indisponível":espera);
    }
    String format(String s,Object... args) { return String.format(new Locale("pt","BR"),s,args); }
    public void onAccuracyChanged(Sensor s,int accuracy) {}
    public void onSensorChanged(SensorEvent e) {
        if(historico) return;
        float[] a=e.values;
        amostra(a[0],a[1],a[2]);
    }
    void amostra(float x,float y,float z) {
        if(!Float.isFinite(x) || !Float.isFinite(y) || !Float.isFinite(z)) return;
        PyObject[] dados=movimento.callAttr("leitura",x,y,z).toJava(PyObject[].class);
        pico=dados[1].toFloat();
        leitura.setText(dados[2].toString());
        grafico.push(dados[0].toFloat());
    }
    class Grafico extends View {
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        final float[] y;
        final float escala;
        int n;
        Grafico(int samples,float scale) {
            super(CampoActivity.this);
            y=new float[samples];
            escala=scale;
        }
        void push(float a) {
            System.arraycopy(y,1,y,0,y.length-1);
            y[y.length-1]=a;
            n=Math.min(n+1,y.length);
            invalidate();
        }
        protected void onDraw(Canvas c) {
            float dx=getWidth()/(y.length-1f), h=getHeight(), scale=h/Math.max(escala,pico+1);
            p.setColor(0xff315061);
            p.setStrokeWidth(dp(1));
            for(int i=1;i<4;i++) c.drawLine(0,h*i/4,getWidth(),h*i/4,p);
            p.setColor(GREEN);
            p.setStrokeWidth(dp(2));
            for(int i=y.length-n+1;i<y.length;i++)
                c.drawLine((i-1)*dx,h-y[i-1]*scale,i*dx,h-y[i]*scale,p);
        }
    }
}
