package org.pymtiger.demo;

import java.nio.ByteBuffer;

final class CodeScanner {
    static final class Result {
        final String format, text;
        Result(String format, String text) { this.format = format; this.text = text; }
        String getBarcodeFormat() { return format; }
        String getText() { return text; }
    }

    private boolean[] black = new boolean[0];
    private int[] runs = new int[0];

    Result scan(ByteBuffer y, int w, int h, int stride) {
        if (w < 1 || h < 1 || stride < w || (h-1L)*stride+w > y.remaining()) return null;
        if (black.length != w*h) black = new boolean[w*h];
        if (runs.length < Math.max(w,h)) runs = new int[Math.max(w,h)];
        int base = y.position(), lo = 255, hi = 0;
        for (int row=0; row<h; row+=2) for (int x=0; x<w; x+=2) {
            int v = y.get(base+row*stride+x) & 255;
            lo = Math.min(lo,v);
            hi = Math.max(hi,v);
        }
        if (hi-lo < 24) return null;
        int threshold = (lo+hi)/2;
        for (int row=0; row<h; row++) for (int x=0; x<w; x++)
            black[row*w+x] = (y.get(base+row*stride+x)&255) <= threshold;
        for (int i=0; i<25; i++) {
            int pos = 25 + (i%2==0 ? i : -i);
            Result code = line((h*pos/50)*w, 1, w);
            if (code == null) code = line(w*pos/50, w, h);
            if (code != null) return code;
        }
        Result qr=TigerQR.read(black,w,h);
        if(qr!=null) return qr;
        // Repetir com contraste local para sombras e reflexos na tela.
        for(int top=0;top<h;top+=32) for(int left=0;left<w;left+=32) {
            int low=255,high=0;
            for(int row=Math.max(0,top-16);row<Math.min(h,top+48);row+=2)
                for(int x=Math.max(0,left-16);x<Math.min(w,left+48);x+=2) {
                    int v=y.get(base+row*stride+x)&255;
                    low=Math.min(low,v);
                    high=Math.max(high,v);
                }
            if(high-low<24) continue;
            int local=(low+high)/2;
            for(int row=top;row<Math.min(h,top+32);row++)
                for(int x=left;x<Math.min(w,left+32);x++)
                    black[row*w+x]=(y.get(base+row*stride+x)&255)<=local;
        }
        return TigerQR.read(black,w,h);
    }

    private Result line(int start, int step, int size) {
        int count=0;
        boolean bar=false;
        for (int i=0; i<size; i++) {
            boolean bit = black[start+i*step];
            if (bit != bar) {
                bar = bit;
                runs[count++] = 0;
            }
            if (count>0) runs[count-1]++;
        }
        if (!bar) count--;
        if (count<29) return null;
        for (int direction=0; direction<2; direction++) {
            for (int i=0; i<=count-29; i+=2) {
                if (i>0 && runs[i-1]<4*runs[i]) continue;
                Result result = ean(i,count,59);
                if (result==null) result=ean(i,count,43);
                if (result==null) result=code39(i,count);
                if (result==null) result=code128(i,count);
                if (result!=null) return result;
            }
            for (int i=0; i<count/2; i++) {
                int t=runs[i]; runs[i]=runs[count-i-1]; runs[count-i-1]=t;
            }
        }
        return null;
    }

    private String pattern(int start, int length, int modules) {
        int sum=0;
        for (int i=0; i<length; i++) sum+=runs[start+i];
        StringBuilder out=new StringBuilder(length);
        for (int i=0; i<length; i++) {
            double width=(double)runs[start+i]*modules/sum;
            int n=(int)Math.round(width);
            if (n<1 || n>4 || Math.abs(width-n)>.49) return "";
            out.append(n);
        }
        return out.toString();
    }

    private static final String[] DIGITS="3211 2221 2122 1411 1132 1231 1114 1312 1213 3112".split(" ");
    private static final String[] PARITY="000000 001011 001101 001110 010011 011001 011100 010101 010110 011010".split(" ");
    private static int lookup(String[] table,String key) {
        for (int i=0;i<table.length;i++) if (table[i].equals(key)) return i;
        return -1;
    }

    private Result ean(int i,int count,int length) {
        if (i+length>count || !"111".equals(pattern(i,3,3)) ||
                !"111".equals(pattern(i+length-3,3,3))) return null;
        int half=length==59 ? 6 : 4;
        int mid=i+3+4*half;
        if (!"11111".equals(pattern(mid,5,5))) return null;
        String digits="", parity="";
        for (int k=0;k<half*2;k++) {
            String p=pattern(i+3+k*4+(k>=half?5:0),4,7);
            int d=lookup(DIGITS,p);
            if (k<half) {
                parity+=d<0?"1":"0";
                if (d<0 && half==6) d=lookup(DIGITS,new StringBuilder(p).reverse().toString());
            }
            if (d<0) return null;
            digits+=d;
        }
        if (half==6) {
            int lead=lookup(PARITY,parity);
            if (lead<0) return null;
            digits=lead+digits;
        }
        int sum=0;
        for (int n=0;n<digits.length();n++)
            sum+=(digits.charAt(digits.length()-1-n)-'0')*(n%2==0?1:3);
        if (sum%10!=0) return null;
        if (half==4) return new Result("EAN_8", digits);
        return digits.startsWith("0") ? new Result("UPC_A",digits.substring(1)) : new Result("EAN_13",digits);
    }

    private static final String ALPHABET="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. $/+%*";
    private static final int[] WIDE={
        0x034,0x121,0x061,0x160,0x031,0x130,0x070,0x025,0x124,0x064,
        0x109,0x049,0x148,0x019,0x118,0x058,0x00d,0x10c,0x04c,0x01c,
        0x103,0x043,0x142,0x013,0x112,0x052,0x007,0x106,0x046,0x016,
        0x181,0x0c1,0x1c0,0x091,0x190,0x0d0,0x085,0x184,0x0c4,
        0x0a8,0x0a2,0x08a,0x02a,0x094};

    private Result code39(int i,int count) {
        StringBuilder out=new StringBuilder();
        for (int p=i;p+9<=count;p+=10) {
            int sum=0, bits=0;
            for(int k=0;k<9;k++) sum+=runs[p+k];
            for(int k=0;k<9;k++) bits=bits*2+(runs[p+k]*8>sum?1:0);
            int n=0;
            while (n<WIDE.length && WIDE[n]!=bits) n++;
            if (n==WIDE.length) return null;
            char ch=ALPHABET.charAt(n);
            if (p==i) { if (ch!='*') return null; }
            else if (ch=='*') return out.length()>0 ? new Result("CODE_39",out.toString()) : null;
            else out.append(ch);
        }
        return null;
    }

    private static final String[] SYMBOLS=(
        "212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 "+
        "221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "+
        "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "+
        "212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "+
        "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 "+
        "231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "+
        "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "+
        "112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "+
        "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "+
        "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "+
        "114131 311141 411131 211412 211214 211232").split(" ");

    private Result code128(int i,int count) {
        int start=lookup(SYMBOLS,pattern(i,6,11));
        if (start<103) return null;
        int sum=start, set=start-103, weight=1;
        StringBuilder out=new StringBuilder();
        for(int p=i+6;p+13<=count;p+=6) {
            int code=lookup(SYMBOLS,pattern(p,6,11));
            if(code<0 || code>102) return null;
            if ("2331112".equals(pattern(p+6,7,13)))
                return sum%103==code && out.length()>0 ? new Result("CODE_128",out.toString()) : null;
            sum+=weight++*code;
            if(set==2 && code<100) out.append(code/10).append(code%10);
            else if(code<96) out.append((char)(set==0 && code>=64 ? code-64 : code+32));
            else if(code>=99 && code<=101) set=101-code;
            else if(code!=102) return null;
        }
        return null;
    }
}
