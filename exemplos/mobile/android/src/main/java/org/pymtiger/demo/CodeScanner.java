package org.pymtiger.demo;

import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.EnumMap;

final class CodeScanner {
    private final MultiFormatReader reader = new MultiFormatReader();
    private byte[] pixels = new byte[0];
    private byte[] rotated = new byte[0];

    CodeScanner() {
        EnumMap<DecodeHintType, Object> hints = new EnumMap<>(DecodeHintType.class);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, Arrays.asList(
                BarcodeFormat.QR_CODE, BarcodeFormat.EAN_13, BarcodeFormat.EAN_8,
                BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.UPC_A));
        reader.setHints(hints);
    }

    // Apenas o plano Y de YUV_420_888. A câmera pode alinhar cada linha.
    Result scan(ByteBuffer y, int width, int height, int stride) {
        if (pixels.length != width * height) {
            pixels = new byte[width * height];
            rotated = new byte[pixels.length];
        }
        int start = y.position();
        for (int row = 0; row < height; row++) {
            y.position(start + row * stride);
            y.get(pixels, row * width, width);
        }
        Result result = decode(pixels, width, height);
        if (result != null) return result;
        // Barras horizontais no referencial do sensor.
        for (int row = 0; row < height; row++) {
            for (int x = 0; x < width; x++) {
                rotated[x * height + height - 1 - row] = pixels[row * width + x];
            }
        }
        return decode(rotated, height, width);
    }

    private Result decode(byte[] data, int width, int height) {
        LuminanceSource source = new PlanarYUVLuminanceSource(data, width, height,
                0, 0, width, height, false);
        try {
            return reader.decodeWithState(new BinaryBitmap(new HybridBinarizer(source)));
        } catch (NotFoundException empty) {
            return null;
        } finally {
            reader.reset();
        }
    }
}
