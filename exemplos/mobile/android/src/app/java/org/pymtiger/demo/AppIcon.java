package org.pymtiger.demo;

import android.graphics.*;
import org.json.JSONArray;
import org.json.JSONException;

/** Paint the same catalog geometry and relief layers as Drawing.icon. */
final class AppIcon {
    private static float at(JSONArray a, int i) throws JSONException {
        return (float)a.getDouble(i);
    }

    static Bitmap render(String commands, int side) throws JSONException {
        Bitmap image = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(image);
        canvas.scale(side / 24f, side / 24f);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setStrokeJoin(Paint.Join.ROUND);
        JSONArray list = new JSONArray(commands);
        for (int i=0; i<list.length(); i++) {
            JSONArray cmd = list.getJSONArray(i);
            String op = cmd.getString(0);
            JSONArray args = cmd.getJSONArray(1);
            paint.setStyle(Paint.Style.FILL);
            if (op.equals("circle")) {
                paint.setColor(Color.parseColor(args.getString(3)));
                canvas.drawCircle(at(args,0), at(args,1), at(args,2), paint);
                continue;
            }
            boolean face = op.equals("polygon");
            if (!face && !op.equals("line") && !op.equals("bezier")) continue;
            JSONArray points = args.getJSONArray(0);
            Path path = new Path();
            for (int j=0; j<points.length(); j++) {
                JSONArray p = points.getJSONArray(j);
                if (j == 0) path.moveTo(at(p,0), at(p,1));
                else if (op.equals("bezier")) {
                    JSONArray q = points.getJSONArray(++j);
                    if (points.length() == 3) path.quadTo(at(p,0), at(p,1), at(q,0), at(q,1));
                    else {
                        JSONArray r = points.getJSONArray(++j);
                        path.cubicTo(at(p,0), at(p,1), at(q,0), at(q,1), at(r,0), at(r,1));
                    }
                } else path.lineTo(at(p,0), at(p,1));
            }
            if (face) {
                path.close();
                paint.setColor(Color.parseColor(args.getString(1)));
                canvas.drawPath(path, paint);
            }
            String stroke = args.getString(face ? 2 : 1);
            if (!stroke.equals("none")) {
                paint.setStyle(Paint.Style.STROKE);
                paint.setStrokeWidth(at(args, face ? 3 : 2));
                paint.setColor(Color.parseColor(stroke));
                canvas.drawPath(path, paint);
            }
        }
        return image;
    }
}
