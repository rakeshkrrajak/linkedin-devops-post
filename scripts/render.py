"""Render generated posts into one self-contained HTML page with animated image cards."""

from html import escape
import json
import sys
from pathlib import Path

THEMES = {
    "aiops": ("AIOps", "#4f46e5", "#9333ea"),
    "kubernetes": ("Kubernetes", "#0ea5e9", "#1d4ed8"),
    "cloud": ("Cloud & FinOps", "#f59e0b", "#dc2626"),
    "security": ("DevSecOps", "#059669", "#0f766e"),
    "observability": ("Observability", "#db2777", "#7c3aed"),
    "devops": ("DevOps", "#0f172a", "#2563eb"),
}


def hashtags(text, max_chars=52):
    tags = []
    for word in (w for w in text.split() if w.startswith("#")):
        if len("  ".join(tags + [word])) > max_chars:
            break
        tags.append(word)
    return tags


def card_data(post, author, role):
    theme = post.get("theme") if post.get("theme") in THEMES else "devops"
    label, start, end = THEMES[theme]
    return {
        "theme": theme, "label": label.upper(), "c1": start, "c2": end,
        "title": post["image"]["title"], "points": post["image"]["points"][:3],
        "tags": "  ".join(hashtags(post["text"])), "author": author, "role": role,
    }


def safe_json(value):
    # Inline <script> data: escape characters that could close the tag or start markup.
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


PAGE_CSS = """
body{margin:0;background:#f3f2ef;font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#1d2226}
header{background:#fff;border-bottom:1px solid #ddd;padding:20px 32px;display:flex;gap:24px;align-items:center;flex-wrap:wrap}
header h1{margin:0;font-size:22px}header p{margin:6px 0 0;color:#666;font-size:14px}
.photo{margin-left:auto;font-size:13px;font-weight:600;color:#0a66c2;border:1px dashed #0a66c2;border-radius:16px;padding:8px 14px;cursor:pointer}
.photo input{display:none}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:24px;padding:24px 32px;max-width:1700px;margin:auto}
.post{background:#fff;border-radius:10px;box-shadow:0 0 0 1px #e0dfdc;overflow:hidden;display:flex;flex-direction:column}
.head{display:flex;gap:12px;align-items:center;padding:14px 16px 6px}
.avatar{width:48px;height:48px;border-radius:50%;background:#0a66c2;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700}
.name{font-weight:600;font-size:14px}.role{color:#666;font-size:12px}
.badge{margin-left:auto;font-size:11px;font-weight:700;padding:4px 10px;border-radius:12px;background:#eef3f8;color:#0a66c2;text-transform:uppercase}
.text{white-space:pre-wrap;font-size:14px;line-height:1.45;padding:6px 16px 12px;margin:0;font-family:inherit;max-height:260px;overflow:auto}
.img canvas{display:block;width:100%;height:auto}
.actions{display:flex;gap:8px;padding:12px 16px;border-top:1px solid #eee;align-items:center;flex-wrap:wrap}
button{border:1px solid #0a66c2;background:#fff;color:#0a66c2;border-radius:16px;padding:6px 14px;font-weight:600;cursor:pointer}
button.primary{background:#0a66c2;color:#fff}button:disabled{opacity:.6;cursor:wait}
.meta{margin-left:auto;font-size:12px;color:#666}.meta a{color:#0a66c2}
"""

PAGE_JS = r"""
const W=1080,T=6,TAU=Math.PI*2,FONT="'Segoe UI',Helvetica,Arial,sans-serif";
const POSTS=JSON.parse(document.getElementById('post-data').textContent);
let photo=null;
const ease=x=>{x=Math.min(1,Math.max(0,x));return 1-Math.pow(1-x,3);};
function rand(seed){return()=>{seed=(seed*16807)%2147483647;return seed/2147483647;};}
function wrapText(ctx,text,maxW,maxLines){
  const lines=[];let line='';
  for(const w of text.split(/\s+/)){const c=line?line+' '+w:w;
    if(ctx.measureText(c).width<=maxW){line=c;continue;} if(line)lines.push(line); line=w;}
  if(line)lines.push(line);
  if(lines.length>maxLines){lines.length=maxLines;lines[maxLines-1]=lines[maxLines-1].replace(/[.,;:]$/,'')+'…';}
  return lines;
}
function glow(ctx,x,y,r,a){const g=ctx.createRadialGradient(x,y,0,x,y,r);
  g.addColorStop(0,`rgba(255,255,255,${a})`);g.addColorStop(1,'rgba(255,255,255,0)');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,2*r,2*r);}
function hex(ctx,x,y,r){ctx.beginPath();for(let k=0;k<6;k++){const a=Math.PI/6+k*Math.PI/3;ctx.lineTo(x+r*Math.cos(a),y+r*Math.sin(a));}ctx.closePath();}

const MOTIFS={
  aiops(ctx,ph){
    const R=rand(7),nodes=[...Array(16)].map(()=>[R()*W,R()*W]);
    ctx.lineWidth=2;
    nodes.forEach((a,i)=>nodes.forEach((b,j)=>{if(j<=i||Math.hypot(a[0]-b[0],a[1]-b[1])>330)return;
      ctx.strokeStyle='rgba(255,255,255,.08)';ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();
      const s=(ph*2+(i*7+j)*0.13)%1;glow(ctx,a[0]+(b[0]-a[0])*s,a[1]+(b[1]-a[1])*s,14,.5);}));
    nodes.forEach(n=>{ctx.fillStyle='rgba(255,255,255,.25)';ctx.beginPath();ctx.arc(n[0],n[1],5,0,TAU);ctx.fill();});
    const x0=770,y0=70,w=240,h=130,N=24,shift=ph*40,f=k=>{k=((k%40)+40)%40;
      return .45+.15*Math.sin(k*TAU/10)+.08*Math.sin(k*TAU/8)+(k===30?.5:0);};
    ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.roundRect(x0,y0,w,h,18);ctx.fill();
    ctx.strokeStyle='#fff';ctx.lineWidth=4;ctx.beginPath();let spike=null;
    for(let j=0;j<=N;j++){const k=j+Math.floor(shift),x=x0+15+(j-(shift%1))*(w-30)/N,y=y0+h-15-f(k)*(h-40);
      if(x<x0+12)continue;ctx.lineTo(x,y);if(((k%40)+40)%40===30)spike=[x,y];}
    ctx.stroke();
    if(spike){const p=.5+.5*Math.sin(ph*TAU*6);ctx.fillStyle='#fb7185';ctx.beginPath();ctx.arc(...spike,9+6*p,0,TAU);ctx.fill();
      ctx.strokeStyle=`rgba(251,113,133,${1-p})`;ctx.lineWidth=3;ctx.beginPath();ctx.arc(...spike,18+20*p,0,TAU);ctx.stroke();}
  },
  kubernetes(ctx,ph){
    const r=56,R=rand(3);
    for(let y=0,row=0;y<W+r;y+=r*1.5,row++)for(let x=(row%2)*r*0.866;x<W+r;x+=r*1.732){
      const lit=Math.pow(.5+.5*Math.sin(ph*TAU+R()*TAU),8);hex(ctx,x,y,r-4);
      ctx.strokeStyle='rgba(255,255,255,.06)';ctx.lineWidth=2;ctx.stroke();ctx.fillStyle=`rgba(255,255,255,${.12*lit})`;ctx.fill();}
    const cx=900,cy=135,a=ph*TAU;
    ctx.save();ctx.translate(cx,cy);ctx.rotate(a);ctx.strokeStyle='#fff';ctx.lineWidth=7;
    ctx.beginPath();ctx.arc(0,0,48,0,TAU);ctx.stroke();
    for(let k=0;k<7;k++){const t=k*TAU/7;ctx.beginPath();ctx.moveTo(14*Math.cos(t),14*Math.sin(t));ctx.lineTo(62*Math.cos(t),62*Math.sin(t));ctx.stroke();
      ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(66*Math.cos(t),66*Math.sin(t),8,0,TAU);ctx.fill();}
    ctx.restore();
    for(let k=0;k<3;k++){const t=-a*2+k*TAU/3;hex(ctx,cx+100*Math.cos(t),cy+100*Math.sin(t),15);ctx.fillStyle='rgba(255,255,255,.85)';ctx.fill();}
  },
  cloud(ctx,ph){
    const cloud=(x,y,s,a)=>{ctx.fillStyle=`rgba(255,255,255,${a})`;ctx.beginPath();
      [[0,0,1],[.9,-.35,.8],[1.7,0,.9],[.9,.2,.9]].forEach(([dx,dy,r])=>{ctx.moveTo(x+dx*s+r*s,y+dy*s);ctx.arc(x+dx*s,y+dy*s,r*s,0,TAU);});ctx.fill();};
    for(let k=0;k<5;k++)cloud(((ph+k/5)%1)*1500-300,180+k*190,40+k%3*20,.08);
    const x0=780,y0=70,w=230,h=140;ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.roundRect(x0,y0,w,h,18);ctx.fill();
    const drop=.5+.5*Math.cos(ph*TAU);
    for(let k=0;k<5;k++){const bh=(95-k*14*(1-drop*0.2))*(k<2?1:(0.55+0.45*drop));
      ctx.fillStyle='rgba(255,255,255,.9)';ctx.beginPath();ctx.roundRect(x0+22+k*40,y0+h-18-bh,26,bh,6);ctx.fill();}
    ctx.strokeStyle='#fde68a';ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(x0+30,y0+30);ctx.lineTo(x0+w-34,y0+h-50);ctx.stroke();
    ctx.fillStyle='#fde68a';ctx.beginPath();ctx.moveTo(x0+w-20,y0+h-38);ctx.lineTo(x0+w-52,y0+h-46);ctx.lineTo(x0+w-34,y0+h-72);ctx.fill();
  },
  security(ctx,ph){
    for(let y=40;y<W;y+=60)for(let x=40;x<W;x+=60){ctx.fillStyle='rgba(255,255,255,.07)';ctx.fillRect(x,y,3,3);}
    const sx=ph*(W+300)-150,g=ctx.createLinearGradient(sx-150,0,sx+10,0);
    g.addColorStop(0,'rgba(255,255,255,0)');g.addColorStop(1,'rgba(255,255,255,.16)');ctx.fillStyle=g;ctx.fillRect(sx-150,0,160,W);
    const cx=900,cy=135;
    const p=(ph*2)%1;ctx.strokeStyle=`rgba(255,255,255,${1-p})`;ctx.lineWidth=3;ctx.beginPath();ctx.arc(cx,cy,60+p*70,0,TAU);ctx.stroke();
    ctx.fillStyle='rgba(255,255,255,.95)';ctx.beginPath();ctx.moveTo(cx,cy-70);ctx.lineTo(cx+58,cy-48);ctx.lineTo(cx+52,cy+15);
    ctx.quadraticCurveTo(cx+40,cy+55,cx,cy+75);ctx.quadraticCurveTo(cx-40,cy+55,cx-52,cy+15);ctx.lineTo(cx-58,cy-48);ctx.closePath();ctx.fill();
    const c=ease((ph%0.5)/0.3);ctx.strokeStyle='#059669';ctx.lineWidth=12;ctx.lineCap='round';ctx.beginPath();
    const pts=[[cx-26,cy+2],[cx-6,cy+24],[cx+30,cy-22]],l1=Math.min(1,c*2),l2=Math.max(0,c*2-1);
    ctx.moveTo(...pts[0]);ctx.lineTo(pts[0][0]+(pts[1][0]-pts[0][0])*l1,pts[0][1]+(pts[1][1]-pts[0][1])*l1);
    if(l2>0)ctx.lineTo(pts[1][0]+(pts[2][0]-pts[1][0])*l2,pts[1][1]+(pts[2][1]-pts[1][1])*l2);ctx.stroke();ctx.lineCap='butt';
  },
  observability(ctx,ph){
    for(let k=0;k<4;k++){const y0=200+k*230,amp=50+k*12,path=x=>y0+amp*Math.sin(x/170+k);
      ctx.strokeStyle='rgba(255,255,255,.07)';ctx.lineWidth=3;ctx.beginPath();for(let x=0;x<=W;x+=20)ctx.lineTo(x,path(x));ctx.stroke();
      for(let d=0;d<5;d++){const x=((ph+d/5+k*.07)%1)*W;glow(ctx,x,path(x),18,.55);}}
    const x0=770,y0=70,w=240,h=140;ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.roundRect(x0,y0,w,h,18);ctx.fill();
    const spans=[[0,1],[.05,.45],[.5,.4],[.15,.25],[.6,.25]];
    spans.forEach(([s,l],k)=>{const g=ease((ph*1.4-k*.08)/.35),x=x0+18+s*(w-36);
      ctx.fillStyle=k?'rgba(255,255,255,.75)':'#fde68a';ctx.beginPath();ctx.roundRect(x,y0+16+k*23,Math.max(4,l*(w-36)*g),15,7);ctx.fill();});
  },
  devops(ctx,ph){
    const R=rand(11);for(let k=0;k<30;k++){const x=R()*W,y=((R()*W-ph*W*(.5+R()))%W+W)%W;glow(ctx,x,y,10+R()*14,.25);}
    const cx=895,cy=135,a=105,pt=t=>{const s=Math.sin(t),c=Math.cos(t),d=1+s*s;return[cx+a*c/d,cy+a*s*c/d];};
    ctx.strokeStyle='rgba(255,255,255,.45)';ctx.lineWidth=10;ctx.beginPath();for(let t=0;t<=TAU+.05;t+=.05)ctx.lineTo(...pt(t));ctx.stroke();
    for(let k=0;k<18;k++){const p=pt(ph*TAU*2-k*.06);ctx.fillStyle=`rgba(255,255,255,${1-k/18})`;ctx.beginPath();ctx.arc(...p,11-k*.4,0,TAU);ctx.fill();}
  },
};

function draw(ctx,p,t){
  const ph=(t%T)/T,A=ph*TAU;
  const g=ctx.createLinearGradient(540+540*Math.cos(A),540+540*Math.sin(A),540-540*Math.cos(A),540-540*Math.sin(A));
  g.addColorStop(0,p.c1);g.addColorStop(1,p.c2);ctx.fillStyle=g;ctx.fillRect(0,0,W,W);
  glow(ctx,880+90*Math.cos(A),160+70*Math.sin(A),380,.18);glow(ctx,140-80*Math.sin(A),930+60*Math.cos(A),340,.12);
  MOTIFS[p.theme](ctx,ph);
  const enter=(d,fn)=>{const e=ease((t-d)/.7);if(e<=0)return;ctx.save();ctx.globalAlpha=e;ctx.translate(0,(1-e)*40);fn();ctx.restore();};
  ctx.textBaseline='alphabetic';
  enter(0,()=>{ctx.font=`700 28px ${FONT}`;const bw=ctx.measureText(p.label).width+44;
    ctx.fillStyle='rgba(255,255,255,.2)';ctx.beginPath();ctx.roundRect(90,90,bw,52,26);ctx.fill();ctx.fillStyle='#fff';ctx.fillText(p.label,112,126);});
  ctx.font=`800 68px ${FONT}`;const title=wrapText(ctx,p.title,880,3);
  ctx.font=`400 34px ${FONT}`;const rows=p.points.map(s=>wrapText(ctx,s,780,2)),ph2=60+rows.reduce((s,r)=>s+r.length*44+34,0);
  // Centre title + panel + hashtags vertically between the badge and the footer.
  let y=280+Math.max(0,(910-(225+title.length*82+40+ph2+50))/2);const y0=y;
  title.forEach((line,i)=>{enter(.15+i*.1,()=>{ctx.font=`800 68px ${FONT}`;ctx.fillStyle='#fff';ctx.fillText(line,90,y0+i*82);});});
  y+=(title.length-1)*82+40;
  const panelY=y;enter(.45,()=>{ctx.fillStyle='rgba(0,0,0,.22)';ctx.beginPath();ctx.roundRect(70,panelY,940,ph2,28);ctx.fill();});
  let ty=panelY+70;
  rows.forEach((row,n)=>{const ry=ty;enter(.6+n*.15,()=>{
      ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(122,ry-12,22,0,TAU);ctx.fill();
      ctx.fillStyle=p.c2;ctx.font=`800 26px ${FONT}`;ctx.textAlign='center';ctx.fillText(n+1,122,ry-2);ctx.textAlign='left';
      ctx.fillStyle='#fff';ctx.font=`400 34px ${FONT}`;row.forEach((l,k)=>ctx.fillText(l,166,ry+k*44));});
    ty+=row.length*44+34;});
  enter(1.1,()=>{ctx.font=`600 30px ${FONT}`;ctx.fillStyle='rgba(255,255,255,.9)';ctx.fillText(p.tags,90,Math.min(ty+40,920));});
  enter(1.25,()=>{ctx.fillStyle='rgba(255,255,255,.3)';ctx.fillRect(90,950,900,2);let nx=90;
    if(photo){ctx.save();ctx.beginPath();ctx.arc(124,1004,34,0,TAU);ctx.clip();
      const s=Math.max(68/photo.width,68/photo.height);ctx.drawImage(photo,124-photo.width*s/2,1004-photo.height*s/2,photo.width*s,photo.height*s);ctx.restore();nx=176;}
    ctx.fillStyle='#fff';ctx.font=`700 30px ${FONT}`;ctx.fillText(p.author,nx,1014);
    ctx.globalAlpha*=.85;ctx.font=`400 26px ${FONT}`;ctx.textAlign='right';ctx.fillText(p.role,990,1014);ctx.textAlign='left';});
}

function frame(i,t,size){const c=document.createElement('canvas');c.width=c.height=size||W;const ctx=c.getContext('2d');
  ctx.scale(c.width/W,c.width/W);draw(ctx,POSTS[i-1],t);return c;}
function save(blob,name){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();}
function downloadPng(i){frame(i,T-0.01).toBlob(b=>save(b,'linkedin-post-'+i+'.png'));}
function recordVideo(i,seconds){
  const type=['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp9','video/webm'].find(t=>MediaRecorder.isTypeSupported(t));
  const c=document.createElement('canvas');c.width=c.height=W;const ctx=c.getContext('2d');
  const rec=new MediaRecorder(c.captureStream(30),{mimeType:type,videoBitsPerSecond:8e6}),chunks=[];
  rec.ondataavailable=e=>chunks.push(e.data);
  return new Promise(res=>{rec.onstop=()=>res(new Blob(chunks,{type}));
    const t0=performance.now();draw(ctx,POSTS[i-1],0);rec.start();
    (function tick(){const t=(performance.now()-t0)/1000;draw(ctx,POSTS[i-1],t);
      if(t<seconds)requestAnimationFrame(tick);else rec.stop();})();});
}
function downloadVideo(i){const b=document.getElementById('vid-'+i);b.disabled=true;b.textContent='Recording 12s…';
  recordVideo(i,T*2).then(blob=>{save(blob,'linkedin-post-'+i+(blob.type.includes('mp4')?'.mp4':'.webm'));b.disabled=false;b.textContent='Download video';});}
function copyPost(i){navigator.clipboard.writeText(document.getElementById('text-'+i).textContent).then(()=>{
  const b=document.getElementById('copy-'+i);b.textContent='Copied!';setTimeout(()=>b.textContent='Copy text',1500);});}
document.getElementById('photo-input').addEventListener('change',e=>{const f=e.target.files[0];if(!f)return;
  const img=new Image();img.onload=()=>{photo=img;};img.src=URL.createObjectURL(f);});
const live=[...document.querySelectorAll('.img canvas')].map(c=>c.getContext('2d')),start=performance.now();
(function loop(){const t=(performance.now()-start)/1000;live.forEach((ctx,k)=>draw(ctx,POSTS[k],t));requestAnimationFrame(loop);})();
"""


def render_page(posts, author, role, generated_at):
    initials = "".join(word[0] for word in author.split()[:2]).upper()
    cards = []
    for index, post in enumerate(posts, 1):
        source = post.get("source")
        source_html = (
            f'Source: <a href="{escape(source)}" target="_blank" rel="noopener">{escape(source.split("/")[2])}</a>'
            if source and source.startswith("https://")
            else escape(post.get("topic", ""))
        )
        text = post["text"] + (f"\n\nSource: {source}" if source else "")
        cards.append(
            f'<article class="post"><div class="head"><div class="avatar">{escape(initials)}</div>'
            f'<div><div class="name">{escape(author)}</div><div class="role">{escape(role)} · Post option {index}</div></div>'
            f'<span class="badge">{escape(post.get("kind", "topic"))}</span></div>'
            f'<pre class="text" id="text-{index}">{escape(text)}</pre>'
            f'<div class="img"><canvas width="1080" height="1080" aria-label="{escape(post["image"]["title"])}"></canvas></div>'
            f'<div class="actions"><button class="primary" id="copy-{index}" onclick="copyPost({index})">Copy text</button>'
            f'<button id="vid-{index}" onclick="downloadVideo({index})">Download video</button>'
            f'<button onclick="downloadPng({index})">Download PNG</button>'
            f'<span class="meta">{source_html}</span></div></article>'
        )
    data = [card_data(post, author, role) for post in posts]
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>LinkedIn post options – {escape(generated_at)}</title><style>{PAGE_CSS}</style></head><body>"
        f"<header><div><h1>Your {len(posts)} LinkedIn post options</h1>"
        f"<p>Generated {escape(generated_at)}. Pick one, click <b>Copy text</b>, paste into LinkedIn, then attach the video or PNG. Review facts before posting.</p></div>"
        '<label class="photo">Add your photo to the cards<input type="file" accept="image/*" id="photo-input"></label></header>'
        f"<main>{''.join(cards)}</main>"
        f'<script type="application/json" id="post-data">{safe_json(data)}</script>'
        f"<script>{PAGE_JS}</script></body></html>"
    )


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 2:
        print("Usage: render.py posts.json out.html", file=sys.stderr)
        return 1
    data = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    html = render_page(data["posts"], data["author"], data["role"], data["generated_at"])
    Path(argv[1]).write_text(html, encoding="utf-8")
    print(f"Wrote {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
