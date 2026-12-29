package org.pymtiger.demo;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Bitmap;
import android.app.Dialog;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.ViewConfiguration;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebResourceRequest;
import java.util.ArrayList;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.util.HashMap;
import java.util.Arrays;

public final class AppActivity extends Activity {
    private PyObject bridge, session;
    private LinearLayout body;
    private LinearLayout screen, main;
    private ScrollView scroll;
    private RefreshFrame refresh;
    private Dialog panel;
    private final HashMap<String, WebView> vectors = new HashMap<>();
    private AppTheme palette;
    private final HashMap<String, View> fields = new HashMap<>();
    private boolean rendered;
    private int page = -1;

    @Override public void onCreate(Bundle state) {
        setTheme(android.R.style.Theme_Material_Light_NoActionBar);
        super.onCreate(state);
        bridge = PyObject.module("pymtiger.mobile.android_ui");
        session = (PyObject)getLastNonConfigurationInstance();
        if (session == null) {
            PyObject module = PyObject.module(BuildConfig.APP_MODULE);
            session = bridge.callAttr("start", module, getFilesDir().getAbsolutePath());
        }
        drawPage();
    }

    @Override public Object onRetainNonConfigurationInstance() {
        if (rendered) bridge.callAttr("capture", session, this);
        return session;
    }

    @Override public void onBackPressed() {
        if (session != null && session.callAttr("back").toBoolean()) {
            drawPage();
        } else if (session == null || session.get("dialog") == null) {
            super.onBackPressed();
        }
    }

    private void releaseVectors(boolean all) {
        for (String key : new ArrayList<>(vectors.keySet())) {
            WebView view = vectors.get(key);
            if (!all && view.getParent() != null) continue;
            if (view.getParent() != null) ((ViewGroup)view.getParent()).removeView(view);
            view.destroy();
            vectors.remove(key);
        }
    }

    @Override protected void onDestroy() {
        if (refresh != null) refresh.removeCallbacks(refresh);
        if (panel != null) panel.dismiss();
        releaseVectors(true);
        super.onDestroy();
    }

    private void drawPage() {
        if (refresh != null) refresh.removeCallbacks(refresh);
        refresh = null;
        for (WebView view : vectors.values()) ((ViewGroup)view.getParent()).removeView(view);
        fields.clear();
        screen = new LinearLayout(this);
        screen.setOrientation(LinearLayout.VERTICAL);
        scroll = new ScrollView(this);
        screen.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        scroll.setPadding(dp(8), dp(10), dp(8), dp(10));
        scroll.setClipToPadding(false);
        scroll.addView(body);
        main = body;
        rendered = false;
        try {
            bridge.callAttr("render", session, this);
            rendered = true;
        } catch (IllegalStateException error) {
            body = main;
            body.removeAllViews();
            TextView message = new TextView(this);
            message.setText(error.getMessage());
            body.addView(message);
        }
        releaseVectors(false);
        setContentView(screen);
    }

    public void pullToRefresh(String color, int threshold, int duration, boolean busy) {
        refresh = new RefreshFrame(color, threshold, duration);
        ViewGroup.LayoutParams params = scroll.getLayoutParams();
        screen.removeView(scroll);
        refresh.addView(scroll, 0, new FrameLayout.LayoutParams(-1, -1));
        screen.addView(refresh, 0, params);
        if (busy) refresh.spin();
    }

    private final class RefreshFrame extends FrameLayout implements Runnable {
        final ProgressBar spinner;
        final int distance, duration, slop;
        float x, y;
        boolean eligible, busy;

        RefreshFrame(String color, int threshold, int ms) {
            super(AppActivity.this);
            distance = dp(threshold);
            duration = ms;
            slop = ViewConfiguration.get(getContext()).getScaledTouchSlop();
            spinner = new ProgressBar(getContext());
            spinner.setIndeterminateTintList(ColorStateList.valueOf(Color.parseColor(color)));
            spinner.setContentDescription("Atualizando");
            spinner.setVisibility(INVISIBLE);
            addView(spinner, new FrameLayout.LayoutParams(dp(38), dp(38),
                    Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        }

        @Override public boolean onInterceptTouchEvent(MotionEvent e) {
            if (busy) return false;
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    x = e.getX();
                    y = e.getY();
                    eligible = !scroll.canScrollVertically(-1);
                    break;
                case MotionEvent.ACTION_POINTER_DOWN:
                    eligible = false;
                    break;
                case MotionEvent.ACTION_MOVE:
                    float dy = e.getY() - y;
                    if (Math.abs(e.getX() - x) > slop || dy < -slop ||
                            scroll.canScrollVertically(-1)) eligible = false;
                    return eligible && dy > slop;
            }
            return false;
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            float dy = e.getY() - y;
            if (e.getPointerCount() > 1) eligible = false;
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_MOVE:
                    if (eligible) {
                        float progress = Math.max(0f, Math.min(1f, dy / distance));
                        spinner.setVisibility(VISIBLE);
                        spinner.setAlpha(progress);
                        spinner.setTranslationY(dp(12) * progress);
                    }
                    break;
                case MotionEvent.ACTION_CANCEL:
                case MotionEvent.ACTION_UP:
                    spinner.setVisibility(INVISIBLE);
                    if (eligible && e.getActionMasked() == MotionEvent.ACTION_UP &&
                            dy >= distance && !scroll.canScrollVertically(-1) &&
                            bridge.callAttr("start_refresh", session).toBoolean()) spin();
                    eligible = false;
            }
            return true;
        }

        void spin() {
            busy = true;
            spinner.setVisibility(VISIBLE);
            spinner.animate().alpha(1f).translationY(dp(18)).setDuration(duration).start();
            postDelayed(this, 50);
        }

        @Override public void run() {
            if (refresh != this || isDestroyed() || isFinishing()) return;
            if (bridge.callAttr("finish_refresh", session, AppActivity.this).toBoolean())
                drawPage();
            else postDelayed(this, 50);
        }
    }

    public AppTheme.Control backdrop() {
        return palette.new Control(scroll, palette.surface);
    }

    public void pageTransition(int index, int duration) {
        if (page >= 0 && page != index && duration > 0) {
            main.setAlpha(0f);
            main.setTranslationX(dp(index > page ? 18 : -18));
            main.animate().alpha(1f).translationX(0f).setDuration(duration).start();
        }
        page = index;
    }

    private void showPanel(String title, boolean side) {
        Button trigger = new Button(this);
        trigger.setText(title + (side ? "  ☰" : "  ▾"));
        trigger.setAllCaps(false);
        trigger.setTextColor(palette.ink);
        trigger.setBackgroundTintList(ColorStateList.valueOf(palette.surface));
        main.addView(trigger);
        ScrollView container = new ScrollView(this);
        container.setBackgroundColor(palette.surface);
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(12), dp(12), dp(12), dp(12));
        container.addView(body);
        Dialog dialog = new Dialog(this);
        dialog.requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);
        dialog.setContentView(container);
        trigger.setOnClickListener(v -> {
            panel = dialog;
            dialog.show();
            if (side) {
                dialog.getWindow().setGravity(Gravity.START);
                dialog.getWindow().setLayout(dp(Math.min(contentWidth(), 288)), -1);
            }
        });
    }

    public void beginMenu(String title) { showPanel(title, false); }
    public void endMenu() { body = main; }

    public void beginNavigation(boolean side, String title) {
        if (side) {
            showPanel(title, true);
        } else {
            HorizontalScrollView bar = new HorizontalScrollView(this);
            bar.setFillViewport(true);
            bar.setBackgroundColor(palette.surface);
            bar.setElevation(dp(6));
            screen.addView(bar, -1, -2);
            body = new LinearLayout(this);
            body.setPadding(dp(4), dp(4), dp(4), dp(4));
            bar.addView(body);
        }
    }

    public void endNavigation() { body = main; }

    private void submit(String command) {
        if (panel != null) panel.dismiss();
        int offset = scroll.getScrollY();
        bridge.callAttr("submit", session, this, command);
        drawPage();
        if (command.startsWith("tab")) {
            ScrollView current = scroll;
            current.post(() -> current.scrollTo(0, offset));
        }
    }

    public void beginTabs() {
        LinearLayout parent = body;
        HorizontalScrollView strip = new HorizontalScrollView(this);
        strip.setFillViewport(true);
        parent.addView(strip, -1, -2);
        body = new LinearLayout(this);
        strip.addView(body);
    }

    public void tab(String title, String command, boolean selected, boolean enabled) {
        button(title, command, enabled && !selected).navigation(selected, enabled, true);
    }

    public AppTheme.Control picture(String label, int w, int h, byte[] rgba, String fit) {
        int[] colors = new int[w*h];
        for (int i=0, j=0; i<colors.length; i++, j+=4) {
            colors[i] = Color.argb(rgba[j+3]&255, rgba[j]&255, rgba[j+1]&255, rgba[j+2]&255);
        }
        ImageView image = new ImageView(this);
        image.setImageBitmap(Bitmap.createBitmap(colors, w, h, Bitmap.Config.ARGB_8888));
        image.setContentDescription(label);
        image.setScaleType(fit.equals("cover") ? ImageView.ScaleType.CENTER_CROP :
                           fit.equals("stretch") ? ImageView.ScaleType.FIT_XY : ImageView.ScaleType.FIT_CENTER);
        body.addView(image, -1, dp(152));
        return palette.new Control(image, palette.surface);
    }

    public AppTheme.Control vector(String key, String label, int height, String document,
                                   boolean interactive, boolean exclusive) {
        WebView view = vectors.get(key);
        if (view == null) {
            view = new WebView(this);
            vectors.put(key, view);
        }
        view.setBackgroundColor(Color.TRANSPARENT);
        view.setContentDescription(label);
        view.getSettings().setAllowFileAccess(false);
        view.getSettings().setAllowContentAccess(false);
        view.getSettings().setBlockNetworkLoads(true);
        view.getSettings().setJavaScriptEnabled(interactive);
        view.setOnTouchListener(exclusive ? (v, event) -> {
            int action = event.getActionMasked();
            v.getParent().requestDisallowInterceptTouchEvent(
                    action != android.view.MotionEvent.ACTION_UP &&
                    action != android.view.MotionEvent.ACTION_CANCEL);
            return false;
        } : null);
        view.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest request) {
                return true;
            }
        });
        if (!document.equals(view.getTag())) {
            view.setTag(document);
            view.loadDataWithBaseURL(null, document, "text/html", "UTF-8", null);
        }
        body.addView(view, -1, dp(height));
        return palette.new Control(view, palette.surface);
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    public void theme(String background, String surface, String ink, String muted, String accent,
                      String line, String disabled, String success, String error, int fieldRadius,
                      int fieldElevation, int cardRadius, int cardElevation) {
        palette = new AppTheme(getResources().getDisplayMetrics().density, surface, ink, muted,
                accent, line, disabled, success, error, fieldRadius, fieldElevation,
                cardRadius, cardElevation);
        ((View)body.getParent()).setBackgroundColor(Color.parseColor(background));
        palette.card(body, false);
        int pad = dp(12);
        body.setPadding(pad, pad, pad, pad);
        body.setClipToPadding(false);
        body.setFocusableInTouchMode(true);
    }

    public int contentWidth() {
        return Math.max(1, getResources().getConfiguration().screenWidthDp - 40);
    }

    public void space(int gap) {
        body.addView(new Space(this), 1, dp(gap));
    }

    public void beginRow(int gap) {
        if (gap > 0) space(gap);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setBaselineAligned(false);
        row.setClipChildren(false);
        row.setGravity(android.view.Gravity.BOTTOM);
        body.addView(row);
        body = row;
    }

    public void beginCell(int width, int gap) {
        LinearLayout cell = new LinearLayout(this);
        cell.setOrientation(LinearLayout.VERTICAL);
        cell.setClipChildren(false);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                dp(width), LinearLayout.LayoutParams.WRAP_CONTENT);
        params.setMarginStart(dp(gap));
        body.addView(cell, params);
        body = cell;
    }

    public void endGroup() {
        ViewGroup parent = (ViewGroup)body.getParent();
        if (parent instanceof HorizontalScrollView) parent = (ViewGroup)parent.getParent();
        body = (LinearLayout)parent;
    }

    private TextView label(String title, int size) {
        TextView v = new TextView(this);
        v.setText(title);
        v.setTextSize(size);
        v.setTextColor(palette.ink);
        v.setPadding(0, dp(4), 0, dp(4));
        body.addView(v);
        return v;
    }

    public void appTitle(String title) {
        label(title, 15).setTextColor(palette.muted);
    }
    public void heading(String title) {
        label(title, 24).setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
    }
    public void text(String title) { label(title, 16); }

    public void feedback(String title, boolean error) {
        TextView message = label(title, 16);
        message.setTextColor(error ? palette.error : palette.success);
        message.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
    }

    public void record(String content) {
        TextView row = new TextView(this);
        row.setText(content);
        row.setTextSize(16);
        row.setTextColor(palette.ink);
        palette.card(row, true);
        int gap = dp(12);
        row.setPadding(gap, gap, gap, gap);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        params.topMargin = gap;
        body.addView(row, params);
    }

    public AppTheme.Control button(String title, String command, boolean enabled) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(title);
        b.setEnabled(enabled);
        boolean primary = command.equals("a0");
        int fill = !enabled ? palette.disabled : primary ? palette.accent : palette.surface;
        b.setBackgroundTintList(ColorStateList.valueOf(fill));
        b.setTextColor(!enabled ? palette.muted : primary ? Color.WHITE : palette.ink);
        b.setOnClickListener(v -> submit(command));
        body.addView(b);
        return palette.new Control(b, fill);
    }

    public AppTheme.Control input(String key, String title, String value, boolean enabled, boolean multiline) {
        TextView caption = label(title, 14);
        caption.setTextColor(palette.muted);
        EditText v = new EditText(this);
        v.setId(View.generateViewId());
        caption.setLabelFor(v.getId());
        v.setSingleLine(!multiline);
        if (multiline) v.setMinLines(3);
        v.setTextColor(enabled ? palette.ink : palette.muted);
        v.setHighlightColor((palette.accent & 0xffffff) | 0x55000000);
        v.setText(value);
        v.setEnabled(enabled);
        fields.put(key, v);
        body.addView(v);
        return palette.new Control(v, palette.surface);
    }

    public AppTheme.Control check(String key, String title, boolean value, boolean enabled) {
        CheckBox v = new CheckBox(this);
        v.setText(title);
        v.setChecked(value);
        v.setEnabled(enabled);
        palette.check(v);
        fields.put(key, v);
        body.addView(v);
        return palette.new Control(v, palette.surface);
    }

    public AppTheme.Control choice(String key, String title, String[] options, String value,
                       boolean enabled, boolean radio, String prompt) {
        TextView caption = label(title, 14);
        caption.setTextColor(palette.muted);
        if (radio) {
            RadioGroup group = new RadioGroup(this);
            group.setEnabled(enabled);
            for (String option : options) {
                RadioButton button = new RadioButton(this);
                button.setId(View.generateViewId());
                button.setText(option);
                button.setEnabled(enabled);
                palette.check(button);
                group.addView(button);
                if (option.equals(value)) group.check(button.getId());
            }
            fields.put(key, group);
            body.addView(group);
            return palette.new Control(group, palette.surface);
        } else {
            Spinner spinner = new Spinner(this, Spinner.MODE_DROPDOWN);
            spinner.setId(View.generateViewId());
            caption.setLabelFor(spinner.getId());
            spinner.setPrompt(title);
            spinner.setPopupBackgroundDrawable(new ColorDrawable(palette.surface));
            ArrayAdapter<String> adapter = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item) {
                @Override public View getView(int position, View recycled, ViewGroup parent) {
                    TextView row = (TextView)super.getView(position, recycled, parent);
                    row.setTextColor(enabled && position > 0 ? palette.ink : palette.muted);
                    Drawable arrow = getDrawable(android.R.drawable.arrow_down_float).mutate();
                    arrow.setTint(palette.muted);
                    arrow.setBounds(0, 0, dp(18), dp(18));
                    row.setCompoundDrawablesRelative(null, null, arrow, null);
                    row.setCompoundDrawablePadding(dp(6));
                    row.setPadding(0, 0, 0, 0);
                    return row;
                }

                @Override public View getDropDownView(int position, View recycled, ViewGroup parent) {
                    TextView row = (TextView)super.getDropDownView(position, recycled, parent);
                    row.setTextColor(position == 0 ? palette.muted : palette.ink);
                    return row;
                }
            };
            adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
            adapter.add(prompt);
            adapter.addAll(options);
            spinner.setAdapter(adapter);
            spinner.setSelection(Arrays.asList(options).indexOf(value) + 1);
            spinner.setEnabled(enabled);
            spinner.setMinimumHeight(dp(48));
            fields.put(key, spinner);
            body.addView(spinner);
            return palette.new Control(spinner, palette.surface);
        }
    }

    public String value(String key) {
        View field = fields.get(key);
        if (field instanceof Spinner) {
            Spinner spinner = (Spinner)field;
            return spinner.getSelectedItemPosition() <= 0 ? "" : spinner.getSelectedItem().toString();
        }
        if (field instanceof RadioGroup) {
            RadioGroup group = (RadioGroup)field;
            int id = group.getCheckedRadioButtonId();
            if (id == View.NO_ID) return "";
            field = group.findViewById(id);
        }
        return ((TextView)field).getText().toString();
    }
    public boolean checked(String key) { return ((CheckBox)fields.get(key)).isChecked(); }
}
