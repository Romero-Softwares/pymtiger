package org.pymtiger.demo;

import java.util.*;
import java.nio.charset.StandardCharsets;

/** QR Model 2, versões 1 a 40. Grade projetiva e correção dos blocos RS. */
final class TigerQR {
    private static final class Center {
        double x,y,unit;
        int hits=1;
        Center(double x,double y,double unit) { this.x=x; this.y=y; this.unit=unit; }
        double distance(Center b) { return Math.hypot(b.x-x,b.y-y); }
    }

    static CodeScanner.Result read(boolean[] image,int w,int h) {
        List<Center> centers=new ArrayList<>();
        int[] widths=new int[5];
        for (int y=0;y<h;y++) {
            Arrays.fill(widths,0);
            boolean dark=false;
            for (int x=0;x<w;x++) {
                if (image[y*w+x]!=dark) {
                    if (dark && widths[0]>0) {
                        double unit=(widths[0]+widths[1]+widths[2]+widths[3]+widths[4])/7.0;
                        if (unit>=1 && Math.abs(widths[2]-3*unit)<unit && near(widths[0],unit) && near(widths[1],unit)
                                && near(widths[3],unit) && near(widths[4],unit)) {
                            double cx=x-widths[4]-widths[3]-widths[2]/2.0;
                            int col=(int)cx, top=y, bottom=y;
                            while(top>0 && image[(top-1)*w+col]) top--;
                            while(bottom<h && image[bottom*w+col]) bottom++;
                            if (Math.abs(bottom-top-3*unit)<unit &&
                                    flank(image,w,h,col,top-1,-1,unit) &&
                                    flank(image,w,h,col,bottom,1,unit)) {
                                Center c=new Center(cx,(top+bottom)/2.0,unit);
                                boolean found=false;
                                for(Center old:centers) if(old.distance(c)<unit) {
                                    old.hits++;
                                    old.x+=(c.x-old.x)/old.hits;
                                    old.y+=(c.y-old.y)/old.hits;
                                    old.unit+=(c.unit-old.unit)/old.hits;
                                    found=true; break;
                                }
                                if(!found && centers.size()<256) centers.add(c);
                            }
                        }
                    }
                    System.arraycopy(widths,1,widths,0,4);
                    widths[4]=0;
                    dark=!dark;
                }
                widths[4]++;
            }
        }
        centers.sort((a,b)->Integer.compare(b.hits,a.hits));
        if(centers.size()>12) centers=centers.subList(0,12);
        for (Center a:centers) for(Center b:centers) for(Center c:centers) {
            double dx=b.x-a.x,dy=b.y-a.y,ex=c.x-a.x,ey=c.y-a.y;
            if(dx*ey-dy*ex<=0 || Math.abs(dx*ex+dy*ey)>.2*a.distance(b)*a.distance(c)) continue;
            double ratio=a.distance(b)/a.distance(c);
            if(ratio<.65 || ratio>1.55 || Math.max(a.unit,Math.max(b.unit,c.unit))>
                    2*Math.min(a.unit,Math.min(b.unit,c.unit))) continue;
            double span=(Math.max(Math.abs(dx),Math.abs(dy))+Math.max(Math.abs(ex),Math.abs(ey)))*0.5;
            int estimate=(int)Math.round((span*3/(a.unit+b.unit+c.unit)-10)/4);
            for(int delta:new int[]{0,-1,1,-2,2}) {
                int version=estimate+delta;
                if(version<1 || version>40) continue;
                String value=sample(image,w,h,a,dx,dy,ex,ey,version,0,0);
                if(value==null && version>1 && Math.abs(delta)<=1)
                    value=aligned(image,w,h,a,dx,dy,ex,ey,version);
                if(value!=null && !value.isEmpty()) return new CodeScanner.Result("QR_CODE",value);
            }
        }
        return null;
    }

    // O centro do padrão inferior direito fornece o quarto ponto da projeção.
    private static String aligned(boolean[] image,int w,int h,Center a,double dx,double dy,
                                  double ex,double ey,int version) {
        int span=10+4*version;
        double t=1-3.0/span, det=dx*ey-dy*ex;
        double cx=a.x+t*(dx+ex), cy=a.y+t*(dy+ey);
        double step=Math.max(1,Math.sqrt(det)/span/3);
        int radius=Math.min(36,(int)Math.ceil(.16*Math.sqrt(det)/step));
        double best=5, gx=0, gy=0;
        for(int i=-radius;i<=radius;i++) for(int j=-radius;j<=radius;j++) {
            double x=cx+i*step,y=cy+j*step;
            if(x<0 || y<0 || x>=w || y>=h || !image[(int)y*w+(int)x]) continue;
            double u=((x-a.x)*ey-(y-a.y)*ex)/det;
            double v=((y-a.y)*dx-(x-a.x)*dy)/det;
            double den=(1-2*t)/(1-u-v);
            double g=u*den/t-1, k=v*den/t-1;
            if(!(Math.abs(g)<.25 && Math.abs(k)<.25)) continue;
            double error=.001*(i*i+j*j);
            // Alvo de 5x5 módulos com anel branco e centro preto.
            for(int r=-2;r<=2 && error<best;r++) for(int c=-2;c<=2;c++) {
                double col=x+(c*dx+r*ex)/span, row=y+(c*dy+r*ey)/span;
                if(col<0 || row<0 || col>=w || row>=h ||
                        image[(int)row*w+(int)col] != (Math.max(Math.abs(c),Math.abs(r))!=1)) error++;
            }
            if(error<best) { best=error; gx=g; gy=k; }
        }
        return best<5 ? sample(image,w,h,a,dx,dy,ex,ey,version,gx,gy) : null;
    }

    private static String sample(boolean[] image,int w,int h,Center a,double dx,double dy,
                                 double ex,double ey,int version,double g,double k) {
            int n=17+4*version;
            boolean[][] grid=new boolean[n][n];
            boolean valid=true;
            for(int y=0;y<n && valid;y++) for(int x=0;x<n;x++) {
                double den=n-7+g*(x-3)+k*(y-3);
                double u=(x-3)*(1+g),v=(y-3)*(1+k);
                int col=(int)(a.x+(u*dx+v*ex)/den);
                int row=(int)(a.y+(u*dy+v*ey)/den);
                if(col<0 || row<0 || col>=w || row>=h) { valid=false; break; }
                grid[y][x]=image[row*w+col];
            }
            return valid ? decode(grid,version) : null;
    }

    private static boolean near(int n,double u) { return Math.abs(n-u)<.6*u; }
    private static boolean flank(boolean[] img,int w,int h,int x,int y,int step,double unit) {
        int white=0,black=0;
        while(y>=0 && y<h && !img[y*w+x]) { white++; y+=step; }
        while(y>=0 && y<h && img[y*w+x]) { black++; y+=step; }
        return near(white,unit) && near(black,unit);
    }

    private static boolean mask(int id,int x,int y) {
        switch(id) {
            case 0: return (x+y)%2==0;
            case 1: return y%2==0;
            case 2: return x%3==0;
            case 3: return (x+y)%3==0;
            case 4: return (y/2+x/3)%2==0;
            case 5: return x*y%2+x*y%3==0;
            case 6: return (x*y%2+x*y%3)%2==0;
            default: return ((x+y)%2+x*y%3)%2==0;
        }
    }

    // Ordem dos dois bits de nível no campo de formato: M, L, H, Q.
    private static final int[][] BLOCKS={
            {1,1,1,1},{1,1,1,1},{1,1,2,2},{2,1,4,2},{2,1,4,4},
            {4,2,4,4},{4,2,5,6},{4,2,6,6},{5,2,8,8},{5,4,8,8},
            {5,4,11,8},{8,4,11,10},{9,4,16,12},{9,4,16,16},{10,6,18,12},
            {10,6,16,17},{11,6,19,16},{13,6,21,18},{14,7,25,21},{16,8,25,20},
            {17,8,25,23},{17,9,34,23},{18,9,30,25},{20,10,32,27},{21,12,35,29},
            {23,12,37,34},{25,12,40,34},{26,13,42,35},{28,14,45,38},{29,15,48,40},
            {31,16,51,43},{33,17,54,45},{35,18,57,48},{37,19,60,51},{38,19,63,53},
            {40,20,66,56},{43,21,70,59},{45,22,74,62},{47,24,77,65},{49,25,81,68}};
    private static final int[][] ECC={
            {10,7,17,13},{16,10,28,22},{26,15,22,18},{18,20,16,26},{24,26,22,18},
            {16,18,28,24},{18,20,26,18},{22,24,26,22},{22,30,24,20},{26,18,28,24},
            {30,20,24,28},{22,24,28,26},{22,26,22,24},{24,30,24,20},{24,22,24,30},
            {28,24,30,24},{28,28,28,28},{26,30,28,28},{26,28,26,26},{26,28,28,30},
            {26,28,30,28},{28,28,24,30},{28,30,30,30},{28,30,30,30},{28,26,30,30},
            {28,28,30,28},{28,30,30,30},{28,30,30,30},{28,30,30,30},{28,30,30,30},
            {28,30,30,30},{28,30,30,30},{28,30,30,30},{28,30,30,30},{28,30,30,30},
            {28,30,30,30},{28,30,30,30},{28,30,30,30},{28,30,30,30},{28,30,30,30}};

    private static boolean[][] reserved(int version,int n) {
        boolean[][] map=new boolean[n][n];
        for(int y=0;y<n;y++) for(int x=0;x<n;x++)
            map[y][x]=x==6 || y==6 || (x<9 && (y<9 || y>=n-8)) || (x>=n-8 && y<9)
                    || (version>=7 && ((x<6 && y>=n-11) || (y<6 && x>=n-11)));
        if(version==1) return map;
        int count=version/7+2;
        int step=version==32?26:2*((n-13+2*count-3)/(2*count-2));
        for(int i=0;i<count;i++) for(int j=0;j<count;j++) {
            if((i==0 && (j==0 || j==count-1)) || (j==0 && i==count-1)) continue;
            int cx=i==0?6:n-7-step*(count-1-i);
            int cy=j==0?6:n-7-step*(count-1-j);
            for(int y=cy-2;y<=cy+2;y++) Arrays.fill(map[y],cx-2,cx+3,true);
        }
        return map;
    }

    private static String decode(boolean[][] grid,int version) {
        int n=grid.length,format=0,copy=0;
        for(int i=0;i<15;i++) {
            int x=i<8?8:(i==8?7:14-i), y=i<6?i:(i<8?i+1:8);
            if(grid[y][x]) format|=1<<i;
            if(i<8 ? grid[8][n-1-i] : grid[n-15+i][8]) copy|=1<<i;
        }
        int best=4,info=-1;
        for(int id=0;id<32;id++) {
            int remainder=id<<10;
            for(int i=14;i>=10;i--) if((remainder&(1<<i))!=0) remainder^=0x537<<(i-10);
            int word=(id<<10)^remainder^0x5412;
            int distance=Math.min(Integer.bitCount(word^format),Integer.bitCount(word^copy));
            if(distance<best) { best=distance; info=id; }
        }
        if(info<0) return null;
        int level=info>>3, mask=info&7;
        boolean[][] reserved=reserved(version,n);
        int[] bytes=new int[n*n/8+1];
        int bits=0;
        boolean up=true;
        for(int right=n-1;right>0;right-=2) {
            if(right==6) right--;
            for(int r=0;r<n;r++) for(int k=0;k<2;k++) {
                int x=right-k,y=up?n-1-r:r;
                if(reserved[y][x]) continue;
                if(grid[y][x]^mask(mask,x,y)) bytes[bits/8]|=128>>(bits%8);
                bits++;
            }
            up=!up;
        }
        int blocks=BLOCKS[version-1][level], ecc=ECC[version-1][level];
        int total=bits/8, data=total-blocks*ecc;
        int[] payload=new int[data];
        int at=0,shortBlocks=blocks-total%blocks;
        for(int b=0;b<blocks;b++) {
            int length=data/blocks+(b>=shortBlocks?1:0);
            int[] block=new int[length+ecc];
            for(int i=0;i<length;i++) block[i]=bytes[i*blocks+b-(i==data/blocks?shortBlocks:0)];
            for(int i=0;i<ecc;i++) block[length+i]=bytes[data+i*blocks+b];
            if(!correct(block,ecc)) return null;
            System.arraycopy(block,0,payload,at,length);
            at+=length;
        }
        return new TigerQR(payload).text(version);
    }

    private static int[] syndromes(int[] block,int ecc) {
        int[] s=new int[ecc];
        int any=0;
        for(int i=0,root=1;i<ecc;i++,root=multiply(root,2)) {
            for(int v:block) s[i]=multiply(s[i],root)^v;
            any|=s[i];
        }
        return any==0?null:s;
    }

    private static int inverse(int x) {
        int result=1;
        for(int i=254;i>0;i>>=1) {
            if((i&1)!=0) result=multiply(result,x);
            x=multiply(x,x);
        }
        return result;
    }

    // Berlekamp-Massey localiza os erros. Revalidar o bloco depois da correção.
    private static boolean correct(int[] block,int ecc) {
        int[] s=syndromes(block,ecc);
        if(s==null) return true;
        int[] locator=new int[ecc+1],previous=new int[ecc+1];
        locator[0]=previous[0]=1;
        int degree=0,shift=1,last=1;
        for(int k=0;k<ecc;k++) {
            int d=s[k];
            for(int i=1;i<=degree;i++) d^=multiply(locator[i],s[k-i]);
            if(d==0) { shift++; continue; }
            int[] saved=locator.clone();
            int factor=multiply(d,inverse(last));
            for(int i=shift;i<=ecc;i++) locator[i]^=multiply(factor,previous[i-shift]);
            if(2*degree<=k) {
                degree=k+1-degree;
                previous=saved;
                last=d;
                shift=1;
            } else shift++;
        }
        if(degree==0 || 2*degree>ecc) return false;
        int[] omega=new int[degree];
        for(int i=0;i<degree;i++) for(int j=0;j<=i;j++)
            omega[i]^=multiply(locator[j],s[i-j]);
        int found=0;
        for(int i=block.length-1,x=1;i>=0;i--,x=multiply(x,142)) {
            int value=0,derivative=0,magnitude=0;
            for(int j=degree;j>=0;j--) {
                derivative=multiply(derivative,x)^value;
                value=multiply(value,x)^locator[j];
            }
            if(value!=0) continue;
            if(derivative==0) return false;
            for(int j=degree-1;j>=0;j--) magnitude=multiply(magnitude,x)^omega[j];
            block[i]^=multiply(magnitude,inverse(multiply(x,derivative)));
            found++;
        }
        return found==degree && syndromes(block,ecc)==null;
    }

    private static int multiply(int a,int b) {
        int result=0;
        while(b!=0) {
            if((b&1)!=0) result^=a;
            a<<=1;
            if(a>=256) a^=0x11d;
            b>>=1;
        }
        return result;
    }

    private final int[] data;
    private int pos;
    private TigerQR(int[] data) { this.data=data; }
    private int take(int n) {
        if(pos+n>data.length*8) return -1;
        int v=0;
        while(n-->0) { v=2*v+((data[pos/8]>>(7-pos%8))&1); pos++; }
        return v;
    }

    private String text(int version) {
        String alphabet="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:";
        StringBuilder out=new StringBuilder();
        while(pos+4<=data.length*8) {
            int mode=take(4);
            if(mode==0) break;
            if(mode==7) { if(take(8)!=26) return null; continue; }
            if(mode!=1 && mode!=2 && mode!=4) return null;
            int extra=version<10?0:version<27?2:4;
            int count=take(mode==4?(version<10?8:16):(mode==1?10:9)+extra);
            if(count<0) return null;
            if(mode==4) {
                if(pos+8*count>data.length*8) return null;
                byte[] bytes=new byte[count];
                for(int i=0;i<count;i++) bytes[i]=(byte)take(8);
                out.append(new String(bytes,StandardCharsets.UTF_8));
            } else while(count>0) {
                int length=Math.min(count,mode==1?3:2);
                if(mode==1) {
                    int value=take(length*3+1);
                    if(value<0 || value>=Math.pow(10,length)) return null;
                    out.append(Integer.toString(1000+value).substring(4-length));
                } else {
                    int value=take(length==2?11:6);
                    if(value<0 || value>=(length==2?2025:45)) return null;
                    if(length==2) out.append(alphabet.charAt(value/45));
                    out.append(alphabet.charAt(value%45));
                }
                count-=length;
            }
        }
        return out.toString();
    }
}
