// A parametric light sculpture. Draw longitude rings with a moving wave.
export function animate(canvas) {
  const c = canvas.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let last = -100;
  function frame(time) {
    requestAnimationFrame(frame);
    if (document.hidden || !canvas.offsetWidth || time-last < (reduced.matches ? 1000 : 50)) return;
    last = time;
    const live = document.body.classList.contains("listening");
    const t = reduced.matches ? 0 : time / (live ? 540 : 2700);
    c.clearRect(0,0,660,660);
    c.save();
    c.translate(330,330);
    c.rotate(-.48+.11*Math.sin(t));
    const glow = c.createRadialGradient(0,0,0,0,0,325);
    for (const [p,color] of [[0,"#292b62"],[.58,"#212b5144"],[1,"#344db300"]])
      glow.addColorStop(p,color);
    c.fillStyle=glow; c.fillRect(-330,-330,660,660);
    const g=c.createLinearGradient(-155,-120,162,168);
    for(const [p,color] of [[0,"#5beedd"],[.36,"#6fb8ff"],[.68,"#917cff"],[1,"#f2a3f5"]])
      g.addColorStop(p,color);
    c.strokeStyle=g;
    c.globalCompositeOperation="lighter";
    for(let j=0;j<130;j++){
      const a = j/129*Math.PI;
      c.beginPath();
      for(let i=0;i<=160;i++){
        const u=i/160*Math.PI*2;
        const v=u+t;
        const r=199+(live?32:15)*Math.sin(3*v+2*a)+14*Math.sin(2*u-t+a);
        const x=r*Math.cos(u);
        const y=r*(Math.sin(u)*Math.cos(a)+.4*Math.sin(2*u+t)*Math.sin(a));
        c.lineTo(x,y);
      }
      c.closePath();
      c.lineWidth=j%5===0?1.9:.95;
      c.globalAlpha=.13+.26*Math.pow(Math.cos(a),8);
      c.stroke();
    }
    c.restore();
  }
  requestAnimationFrame(frame);
}
