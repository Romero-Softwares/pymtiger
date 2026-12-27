package org.pymtiger.demo;

import android.animation.ObjectAnimator;
import android.animation.StateListAnimator;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.BitmapDrawable;
import android.view.View;
import android.widget.CompoundButton;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import java.util.ArrayList;
import java.util.HashMap;

/** Applied per render, so a Python session can change theme between pages. */
public final class AppTheme {
    private final float density;
    final int surface, ink, muted, accent, line, disabled, success, error;
    final int fieldRadius, fieldElevation, cardRadius, cardElevation;

    AppTheme(float density, String surface, String ink, String muted, String accent, String line,
             String disabled, String success, String error, int fieldRadius, int fieldElevation,
             int cardRadius, int cardElevation) {
        this.density = density;
        this.surface = Color.parseColor(surface);
        this.ink = Color.parseColor(ink);
        this.muted = Color.parseColor(muted);
        this.accent = Color.parseColor(accent);
        this.line = Color.parseColor(line);
        this.disabled = Color.parseColor(disabled);
        this.success = Color.parseColor(success);
        this.error = Color.parseColor(error);
        this.fieldRadius = fieldRadius;
        this.fieldElevation = fieldElevation;
        this.cardRadius = cardRadius;
        this.cardElevation = cardElevation;
    }

    void card(View view, boolean outline) {
        GradientDrawable background = new GradientDrawable();
        background.setColor(surface);
        background.setCornerRadius(cardRadius * density);
        if (outline) background.setStroke(Math.round(density), line);
        view.setBackground(background);
        view.setElevation(cardElevation * density);
    }

    void check(CompoundButton view) {
        view.setTextColor(view.isEnabled() ? ink : muted);
        view.setButtonTintList(new ColorStateList(new int[][]{
            {-android.R.attr.state_enabled}, {android.R.attr.state_checked}, {}
        }, new int[]{line, accent, muted}));
    }

    private static final class Edge {
        String style;
        int color, width;
        float[] corners;
    }

    public final class Control {
        private final View view;
        private int fill, hover, pressed;
        private boolean styled, verticalIcon;
        private final ArrayList<GradientDrawable> finishes = new ArrayList<>();
        private final HashMap<String, Edge> borders = new HashMap<>();

        Control(View view, int fill) {
            this.view = view;
            this.fill = fill;
        }

        public void style(String normal, String over, String down, String ink) {
            fill = Color.parseColor(normal);
            hover = Color.parseColor(over);
            pressed = Color.parseColor(down);
            styled = true;
            if (view.isEnabled()) ((Button)view).setTextColor(Color.parseColor(ink));
        }

        public void depth(int units) {
            float distance = density * units;
            view.setElevation(distance);
            StateListAnimator states = new StateListAnimator();
            for (boolean down : new boolean[]{true, false}) {
                ObjectAnimator press = ObjectAnimator.ofPropertyValuesHolder(view,
                    android.animation.PropertyValuesHolder.ofFloat(View.TRANSLATION_Z, down ? -distance : 0f),
                    android.animation.PropertyValuesHolder.ofFloat(View.TRANSLATION_Y, down ? distance : 0f));
                press.setDuration(down ? 65 : 110);
                states.addState(down ? new int[]{android.R.attr.state_pressed} : new int[]{}, press);
            }
            view.setStateListAnimator(states);
        }

        public void navigation(boolean selected, boolean enabled, boolean horizontal) {
            Button button = (Button)view;
            button.setSelected(selected);
            button.setTextColor(!enabled ? muted : selected ? Color.WHITE : ink);
            button.setBackgroundTintList(ColorStateList.valueOf(selected ? accent : surface));
            if (horizontal) {
                verticalIcon = true;
                button.setSingleLine(true);
                button.setMinWidth(Math.round(76 * density));
                button.setLayoutParams(new LinearLayout.LayoutParams(-2, -2, 1));
                if (selected) button.post(() -> {
                    if (button.getParent() instanceof LinearLayout) {
                        LinearLayout row = (LinearLayout)button.getParent();
                        if (row.getParent() instanceof android.widget.HorizontalScrollView) {
                            View strip = (View)row.getParent();
                            strip.scrollTo(button.getLeft() - (strip.getWidth()-button.getWidth())/2, 0);
                        }
                    }
                });
            }
        }

        public void icon(String commands) throws org.json.JSONException {
            Button button = (Button)view;
            int side = Math.round(24 * density);
            BitmapDrawable image = new BitmapDrawable(view.getResources(),
                    AppIcon.render(commands, side));
            image.setBounds(0, 0, side, side);
            if (verticalIcon) {
                button.setCompoundDrawablesRelative(null, image, null, null);
            } else {
                button.setCompoundDrawablesRelative(image, null, null, null);
                button.setCompoundDrawablePadding(Math.round(8 * density));
            }
        }

        public void glass(String color, float alpha) {
            int tint = (Color.parseColor(color) & 0xffffff) | (Math.round(alpha*255) << 24);
            if (finishes.isEmpty()) fill = tint;
            else {
                GradientDrawable film = new GradientDrawable();
                film.setColor(tint);
                finishes.add(film);
            }
        }

        public void gradient(String[] colors, float[] opacity, float angle, boolean radial) {
            int[] stops = new int[colors.length];
            for (int i=0; i<stops.length; i++) {
                stops[i] = (Color.parseColor(colors[i]) & 0xffffff) | (Math.round(opacity[i]*255) << 24);
            }
            GradientDrawable.Orientation[] directions = GradientDrawable.Orientation.values();
            GradientDrawable layer = new GradientDrawable(
                    directions[Math.floorMod(6 + Math.round(angle/45), 8)], stops);
            if (radial) {
                layer.setGradientType(GradientDrawable.RADIAL_GRADIENT);
                layer.setGradientRadius(100 * density);
            }
            finishes.add(layer);
        }

        public void border(String state, String style, String color, float opacity,
                           float width, float[] radii) {
            Edge edge = new Edge();
            edge.style = style;
            edge.color = (Color.parseColor(color) & 0xffffff) | (Math.round(255 * opacity) << 24);
            edge.width = width == 0 || style.equals("none") ? 0 : Math.max(1, Math.round(width * density));
            edge.corners = new float[8];
            for (int i = 0; i < 4; i++) {
                edge.corners[2*i] = edge.corners[2*i+1] = radii[i] * density;
            }
            borders.put(state, edge);
        }

        private Drawable shape(String state, boolean invalid) {
            GradientDrawable shape = new GradientDrawable();
            boolean off = state.equals("disabled");
            boolean active = !off && !state.equals("normal");
            int base = off ? disabled : fill;
            if (styled && active) base = state.equals("pressed") ? pressed : hover;
            shape.setColor(base);
            Edge edge = borders.get(state);
            if (edge == null) edge = borders.get("normal");
            if (edge == null) shape.setCornerRadius(fieldRadius * density);
            else shape.setCornerRadii(edge.corners);
            if (invalid && !off) {
                shape.setStroke(Math.round(2 * density), error);
            } else if (edge == null || (state.equals("focus") && !borders.containsKey(state)
                       && !edge.style.equals("none") && edge.width > 0)) {
                shape.setStroke(Math.round((active ? 2 : 1) * density), active ? accent : line);
            } else if (edge.width > 0) {
                if (edge.style.equals("dashed") || edge.style.equals("dotted")) {
                    float dash = edge.style.equals("dotted") ? edge.width : 5 * density;
                    shape.setStroke(edge.width, edge.color, dash, 3 * density);
                } else {
                    shape.setStroke(edge.width, edge.color);
                }
            }
            if (off || finishes.isEmpty() || (styled && active)) return shape;
            GradientDrawable background = new GradientDrawable();
            background.setColor(base);
            ArrayList<Drawable> stack = new ArrayList<>();
            stack.add(background);
            for (GradientDrawable layer : finishes) {
                stack.add(layer.getConstantState().newDrawable().mutate());
            }
            for (Drawable layer : stack) {
                GradientDrawable gradient = (GradientDrawable)layer;
                if (edge != null) gradient.setCornerRadii(edge.corners);
                else gradient.setCornerRadius(fieldRadius * density);
            }
            shape.setColor(Color.TRANSPARENT);
            stack.add(shape);
            return new LayerDrawable(stack.toArray(new Drawable[0]));
        }

        public void apply(boolean invalid) {
            if (view instanceof ScrollView) {
                GradientDrawable base = new GradientDrawable();
                base.setColor(fill);
                finishes.add(0, base);
                view.setBackground(new LayerDrawable(finishes.toArray(new Drawable[0])));
                return;
            }
            StateListDrawable states = new StateListDrawable();
            states.addState(new int[]{-android.R.attr.state_enabled}, shape("disabled", false));
            if (styled || borders.isEmpty() || borders.containsKey("pressed")) {
                states.addState(new int[]{android.R.attr.state_pressed}, shape("pressed", invalid));
            }
            states.addState(new int[]{android.R.attr.state_focused}, shape("focus", invalid));
            states.addState(new int[]{android.R.attr.state_hovered}, shape("hover", invalid));
            states.addState(new int[]{}, shape("normal", invalid));
            view.setBackgroundTintList(null);
            view.setBackground(states);
            int pad = Math.round(12 * density);
            view.setPaddingRelative(pad, pad / 2, pad, pad / 2);
            view.setMinimumHeight(Math.round(48 * density));
            view.setElevation(view.isEnabled() ? fieldElevation * density : 0);
        }
    }
}
