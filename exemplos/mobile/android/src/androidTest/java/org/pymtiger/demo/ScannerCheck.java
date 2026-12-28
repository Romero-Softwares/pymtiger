package org.pymtiger.demo;

import java.nio.ByteBuffer;
import java.util.Arrays;

// Amostras independentes geradas uma vez com ReportLab e python-qrcode.
public final class ScannerCheck {
    public static void main(String[] args) {
        check("EAN_13","7891234567895","10101101110010111001100100110110111101001110101010100111010100001000100100100011101001001110101");
        check("EAN_8","96385074","1010001011010111101111010110111010101001110111001010001001011100101");
        check("UPC_A","036000291452","10100011010111101010111100011010001101000110101010110110011101001100110101110010011101101100101");
        check("CODE_128","TIGER-320","11010010000110111000101100010001011010001000100011010001100010111010011011100110010111001100111001010011101100100111011001100011101011");
        check("CODE_39","TIGER-320","1000101110111010101011101110001010111010001110101010100011101110111010111000101011101010111000101000101011101110111011100010101010111000101011101010001110111010100010111011101");
        check("QR_CODE","TIGER-320","111111101001101111111/100000101000101000001/101110101010101011101/101110100111001011101/101110101111101011101/100000100010001000001/111111101010101111111/000000000100000000000/100111111011010010111/000101001001110011110/111111110001100100100/110110000110111011001/000000111001111110011/000000001010111001001/111111101001000111101/100000101100001010101/101110101100011110011/101110101110111011000/101110100111110011011/100000100111100000110/111111101000110010110");
        check(null,null,"1010001011010111101111010110111010101001110111001010001001110010101");
        check(null,null,"000000000000000000000000");
        perspective();
    }

    // QR de teste v8 gerado com ZXing. Cada bit representa uma coluna.
    private static void perspective() {
        long[] rows={
            0x1fd06b068437fL, 0x105e85e828241L, 0x175a0d6924a5dL, 0x174aa7d24bd5dL,
            0x1743f2fe1a75dL, 0x10471c46ca741L, 0x1fd555555557fL, 0x60d47e1900L,
            0x13e3587d659d1L, 0x18b9f287931baL, 0xda8e392b18faL, 0x6e60d6033a30L,
            0x13cb58315daf5L, 0xf41f299bc72eL, 0x1a30e38c85475L, 0x18d86b6678221L,
            0x118d3e33f3d43L, 0x1b2794981f2a8L, 0xc32c18d44a71L, 0x258e387e8097L,
            0x170ca7d3f2968L, 0x17a60d78386a7L, 0x13f3587f123fdL, 0x1918e3c5bb91bL,
            0x954a7d5d9f5dL, 0x17160d4455f13L, 0x13f3587f01bf5L, 0x18b8e3ab85421L,
            0x954a7f9ca8cbL, 0x19e60d5429da9L, 0x14bb580718c41L, 0xe0e85a99b012L,
            0x1bcac1f764e6bL, 0x16586b4bfd39aL, 0x15317a1abbfc7L, 0x1fae0d343b1acL,
            0xfcb58774ffe9L, 0x1879f2cbd87beL, 0xd30e39ae69e2L, 0x78e0d342448eL,
            0x13fb587f08a47L, 0x1911f2c7f5300L, 0xd50e3d6c417fL, 0x7160d443bc41L,
            0x13fb587f1515dL, 0x17c1f291d365dL, 0xa00e3d0b365dL, 0x19286b7a51c41L,
            0x10fd3e6ffb97fL,
        };
        int stride=432;
        byte[] pixels=new byte[stride*400];
        Arrays.fill(pixels,(byte)235);
        for(int y=0;y<400;y++) for(int x=0;x<400;x++) {
            double v=(200.-x)/240;
            int col=(int)Math.floor(24.5+49*(y-200)/(240*(1+.08*v)));
            int row=(int)Math.floor(24.5+49*v/(1+.08*v));
            if(row>=0 && row<49 && col>=0 && col<49 && ((rows[row]>>col)&1)!=0)
                pixels[y*stride+x]=16;
        }
        CodeScanner.Result r=new CodeScanner().scan(ByteBuffer.wrap(pixels),400,400,stride);
        if(r==null || !"QR_CODE".equals(r.format) || !"TIGER-320".equals(r.text))
            throw new AssertionError("QR v8 em perspectiva");
    }

    private static void check(String format,String text,String fixture) {
        CodeScanner scanner=new CodeScanner();
        String[] rows=fixture.split("/");
        int scale=rows.length==1?3:8;
        int w=rows[0].length()*scale+80,h=rows.length==1?160:w;
        for(int angle=0;angle<4;angle++) {
            int width=angle%2==0?w:h,height=angle%2==0?h:w,stride=width+16;
            byte[] pixels=new byte[stride*height+7];
            Arrays.fill(pixels,(byte)235);
            for(int y=40;y<h-40;y++) for(int x=40;x<w-40;x++) {
                int row=rows.length==1?0:(y-40)/scale;
                if(rows[row].charAt((x-40)/scale)=='0') continue;
                int u=angle==0?x:angle==1?h-y-1:angle==2?w-x-1:y;
                int v=angle==0?y:angle==1?x:angle==2?h-y-1:w-x-1;
                pixels[7+v*stride+u]=16;
            }
            ByteBuffer plane=ByteBuffer.wrap(pixels);
            plane.position(7);
            CodeScanner.Result result=scanner.scan(plane,width,height,stride);
            if (format==null ? result!=null : result==null ||
                    !text.equals(result.text) || !format.equals(result.format))
                throw new AssertionError(format+" angle="+angle+" got="+(result==null?"null":result.text));
            if ("QR_CODE".equals(format)) {
                // Danificar um módulo de dados e simular uma sombra lateral.
                for(int y=0;y<height;y++) for(int x=0;x<width;x++) {
                    int index=7+y*stride+x;
                    boolean dark=pixels[index]==16;
                    int u=angle==0?x:angle==1?y:angle==2?w-1-x:w-1-y;
                    int v=angle==0?y:angle==1?h-1-x:angle==2?h-1-y:x;
                    if(u>=w-40-scale && u<w-40 && v>=h-40-scale && v<h-40) dark=!dark;
                    pixels[index]=(byte)((dark?10:105)+140*x/width);
                }
                result=scanner.scan(plane,width,height,stride);
                if(result==null || !text.equals(result.text) || !format.equals(result.format))
                    throw new AssertionError("QR com sombra e erro, angle="+angle);
            }
        }
    }
}
