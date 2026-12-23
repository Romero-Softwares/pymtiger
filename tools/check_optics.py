"""Gere a página de verificação com python -m tools.check_optics e abra .test-env/probe.html."""
from pathlib import Path

from exemplos.graficos.exemplo_optica import studio


PROBE = """
function sampleFrame(){
    draw(0);
    const pixels=new Uint8Array(canvas.width*canvas.height*4);
    gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    return pixels;
}
const original=sampleFrame();
function diff(i,j,value){
    const old=cfg.rows[i][j];
    cfg.rows[i][j]=value;
    gl.texSubImage2D(gl.TEXTURE_2D,0,0,i,4,1,gl.RGBA,gl.FLOAT,new Float32Array(cfg.rows[i]));
    let count=sampleFrame().reduce((n,x,k)=>n+(Math.abs(x-original[k])>2),0);
    cfg.rows[i][j]=old;
    gl.texSubImage2D(gl.TEXTURE_2D,0,0,i,4,1,gl.RGBA,gl.FLOAT,new Float32Array(cfg.rows[i]));
    return count;
}
const changes=[diff(5,3,0),diff(2,10,1),diff(1,7,0),diff(1,8,.95)];
gl.uniform1i(gl.getUniformLocation(program,'shadows'),0);
changes.push(sampleFrame().reduce((n,x,k)=>n+(Math.abs(x-original[k])>2),0));
gl.uniform1i(gl.getUniformLocation(program,'shadows'),1);
phase=1;
changes.push(sampleFrame().reduce((n,x,k)=>n+(Math.abs(x-original[k])>2),0));
document.querySelector('p').textContent="samples="+changes.join(",");
if(changes.every(n=>n>0)) document.body.style.background="#102030";
"""


if __name__ == "__main__":
    folder = Path(".test-env")
    folder.mkdir(exist_ok=True)
    html = studio().html(width=240, height=150)
    (folder / "probe.html").write_text(html.replace("</script>", PROBE+"</script>"), "utf8")
