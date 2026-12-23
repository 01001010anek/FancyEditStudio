/* Kompozytor WebGL2. Konwencja: v=0 to górny wiersz (jak w wideo i canvasie), kolory z przemnożoną alfą. */
const VS = `#version 300 es
layout(location=0) in vec2 q; uniform mat3 M; uniform vec2 R; uniform vec4 C; uniform float flip; out vec2 uv; out vec2 lp;
void main(){ vec3 p=M*vec3(q-.5,1.); vec2 n=p.xy/R*2.-1.; gl_Position=vec4(n.x,n.y*flip,0,1); lp=q; uv=mix(C.xy,C.zw,q); }`;
const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler3D; in vec2 uv; in vec2 lp; out vec4 o; uniform sampler2D T; uniform vec2 R;
float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float lum(vec3 c){ return dot(c,vec3(.2126,.7152,.0722)); }
`;
const GRADE = `uniform float g[16]; uniform sampler3D L; uniform float lutA; uniform float time;
vec3 hueR(vec3 c,float a){ const vec3 k=vec3(.57735); float s=sin(a),q=cos(a); return c*q+cross(k,c)*s+k*dot(k,c)*(1.-q); }
/* 0 ekspozycja 1 kontrast 2 nasycenie 3 temperatura 4 tinta 5 światła 6 cienie 7 czerń 8 hue 9 winieta 10 ziarno 11 ostrość 12 wyblakłość 13 teal/orange 14 żywość */
vec3 grade(vec3 c, vec2 cp){
  c=pow(max(c,0.),vec3(2.2)); c*=exp2(g[0]); c*=vec3(1.+.22*g[3]+.06*g[4],1.-.10*g[4],1.-.22*g[3]+.06*g[4]); c=pow(max(c,0.),vec3(1./2.2));
  float l=lum(c); c+=g[6]*.35*pow(1.-clamp(l,0.,1.),3.)*(c*.8+.2); c+=g[5]*.32*pow(clamp(l,0.,1.),2.)*(1.2-c*.6); c=c+g[7]*.18*(1.-c);
  c=(c-.45)*(1.+(g[1]>0.?g[1]*.9:g[1]*.6))+.45; if(abs(g[8])>.001) c=hueR(c,g[8]*3.14159);
  l=lum(c); float sat=max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b)); c=mix(vec3(l),c,max(0.,1.+g[2]+g[14]*(1.-clamp(sat*1.6,0.,1.))));
  if(abs(g[13])>.001){ vec3 sh=vec3(-.05,.03,.07),hi=vec3(.08,.02,-.07); c+=g[13]*mix(sh,hi,smoothstep(.15,.8,l))*(1.-abs(l*2.-1.)*.5); }
  c=mix(c,c*.82+.09,g[12]); c=clamp(c,0.,1.); if(lutA>0.) { float n=float(textureSize(L,0).x); c=mix(c,texture(L,c*(n-1.)/n+.5/n).rgb,lutA); }
  if(g[9]>0.){ vec2 d=(cp-.5)*vec2(1.,1.05); c*=1.-g[9]*smoothstep(.12,.62,dot(d,d)*1.7); }
  if(g[10]>0.) c+=(hash(floor(cp*vec2(540.,960.))+fract(time*7.13)*91.)-.5)*g[10]*.28*(1.-l*.6);
  return clamp(c,0.,1.); }
`;
const FS = {
  /* kadr klipu: korekta, klucz koloru, maska osoby + tło, zaokrąglone rogi */
  clip: HEAD + GRADE + `uniform sampler2D K,B; uniform int cut; uniform vec4 bg1,bg2; uniform vec2 kp; uniform vec4 key; uniform vec3 keyC; uniform vec2 px; uniform float rad,op,spill; uniform int premul;
  void main(){ vec4 s=texture(T,uv); float a=s.a; vec3 c=premul==1&&a>0.?s.rgb/a:s.rgb;
    if(g[11]>0.){ vec2 e=1./vec2(textureSize(T,0)); vec3 n=(texture(T,uv+vec2(e.x,0)).rgb+texture(T,uv-vec2(e.x,0)).rgb+texture(T,uv+vec2(0,e.y)).rgb+texture(T,uv-vec2(0,e.y)).rgb)*.25; c=clamp(c+(c-n)*g[11]*2.2,0.,1.); }
    if(key.x>0.){ vec2 cc=vec2(dot(c,vec3(-.1146,-.3854,.5)),dot(c,vec3(.5,-.4542,-.0458))),kc=vec2(dot(keyC,vec3(-.1146,-.3854,.5)),dot(keyC,vec3(.5,-.4542,-.0458))); float d=distance(cc,kc); a*=smoothstep(key.y,key.y+max(.004,key.z),d); float sp=max(0.,dot(normalize(kc),cc)-.02)*key.w; c=clamp(c-(keyC-lum(keyC))*sp*2.,0.,1.); }
    vec2 cp=gl_FragCoord.xy/R; c=grade(c,cp);
    if(cut>0){ float m=smoothstep(kp.x-kp.y,kp.x+kp.y,texture(K,uv).r); if(cut==1) a*=m; else { vec3 b=cut==2?grade(texture(B,uv).rgb,cp):mix(bg1.rgb,bg2.rgb,clamp(cp.y,0.,1.)); c=mix(b,c,m); } }
    if(rad>0.){ vec2 d=abs((lp-.5)*px)-(px*.5-rad); a*=1.-smoothstep(-.7,.7,length(max(d,0.))+min(max(d.x,d.y),0.)-rad); }
    a*=op; o=vec4(c*a,a); }`,
  copy: HEAD + `uniform float op; void main(){ o=texture(T,uv)*op; }`,
  /* maska 256 px -> gładka maska przyklejona do krawędzi w obrazie (joint bilateral) */
  refine: HEAD + `uniform sampler2D K; void main(){ vec2 e=1./vec2(textureSize(K,0)); vec3 c=textureLod(T,uv,2.).rgb; float s=0.,w=0.; for(int y=-3;y<=3;y++)for(int x=-3;x<=3;x++){ vec2 d=vec2(x,y); vec2 q=uv+d*e*.9; vec3 n=textureLod(T,q,2.).rgb-c; float k=exp(-dot(d,d)*.12-dot(n,n)*70.); s+=texture(K,q).r*k; w+=k; } o=vec4(s/w); }`,
  blur: HEAD + `uniform vec2 dir; void main(){ vec4 s=texture(T,uv)*.19648; s+=(texture(T,uv+dir*1.41177)+texture(T,uv-dir*1.41177))*.29691; s+=(texture(T,uv+dir*3.29412)+texture(T,uv-dir*3.29412))*.09447; s+=(texture(T,uv+dir*5.17647)+texture(T,uv-dir*5.17647))*.01038; o=s; }`,
  /* obrys, cień i poświata z alfy warstwy */
  edge: HEAD + `uniform sampler2D B; uniform vec4 oc,sc; uniform float ow; uniform vec2 so; void main(){ vec4 s=texture(T,uv); float a=s.a; vec4 r=vec4(0);
    if(sc.a>0.) r=vec4(sc.rgb,1.)*texture(B,uv-so).a*sc.a; if(ow>0.){ float m=0.; for(int i=0;i<24;i++){ float t=float(i)*.2618; vec2 d=vec2(cos(t),sin(t))/R*ow; m=max(m,max(texture(T,uv+d).a,texture(T,uv+d*.55).a)); } r=mix(r,vec4(oc.rgb,1.),smoothstep(.3,.7,m)); } o=s+r*(1.-a); }`,
  /* efekty warstwy; k = rodzaj, a = siła, time */
  fx: HEAD + `uniform int k; uniform float a,time; uniform vec4 c1,c2;
    float n1(float x){ float i=floor(x),f=fract(x); f=f*f*(3.-2.*f); return mix(hash(vec2(i,3.7)),hash(vec2(i+1.,3.7)),f); }
    vec4 S(vec2 p){ return texture(T,p); }
    void main(){ vec2 p=uv; float as=R.y/R.x; vec4 c=S(p);
    if(k==1){ vec2 n=max(vec2(8.),vec2(R.x,R.y)/(R.x/1080.*mix(6.,70.,a))); c=S((floor(p*n)+.5)/n); }
    else if(k==2){ vec2 d=(p-.5)*a*.05+vec2(a*.008,0); vec4 r=S(p+d),b=S(p-d); c=vec4(r.r,c.g,b.b,max(c.a,max(r.a,b.a))); }
    else if(k==3){ float st=floor(time*12.),on=step(.45,hash(vec2(st,1.))); float b=floor(p.y*mix(8.,26.,hash(vec2(st,9.)))); float sh=(hash(vec2(b,st))-.5)*step(.6,hash(vec2(b,st+7.)))*a*.32*on; vec2 q=vec2(fract(p.x+sh),p.y); float d=a*.018*on; vec4 r=S(q+vec2(d,0)),m=S(q),l=S(q-vec2(d,0)); c=vec4(r.r,m.g,l.b,m.a); }
    else if(k==4){ float w=(n1(p.y*38.+time*9.)-.5)*.006*a+(p.y>.96-.04*a?(hash(vec2(floor(p.y*400.),floor(time*24.)))-.5)*.06*a:0.); p.x+=w; vec4 r=S(p+vec2(.004*a,0)),b=S(p-vec2(.004*a,0)); c=vec4(r.r,S(p).g,b.b,S(p).a); c.rgb*=1.-.16*a*step(.5,fract(p.y*R.y/R.x*270.)); c.rgb+=(hash(p*R+time)-.5)*.12*a*c.a; c.rgb=mix(c.rgb,vec3(lum(c.rgb)),.25*a); }
    else if(k==5){ vec4 s=vec4(0); float w=0.,j=hash(p*R); for(int i=0;i<18;i++){ float f=(float(i)+j)/18.; s+=S(mix(p,vec2(.5),f*a*.28))*(1.-f*.5); w+=1.-f*.5; } c=s/w; }
    else if(k==6){ p.x=.5-abs(p.x-.5); c=mix(c,S(p),step(.02,a)); }
    else if(k==7){ float l=lum(c.rgb/max(c.a,.001)); c.rgb=mix(c.rgb,mix(c1.rgb,c2.rgb,smoothstep(.08,.85,l))*c.a,a); }
    else if(k==8){ float z=mix(140.,45.,a); vec2 q=mat2(.866,-.5,.5,.866)*(p*vec2(1.,as))*z; vec2 g=fract(q)-.5; vec2 cc=(mat2(.866,.5,-.5,.866)*((floor(q)+.5)/z))/vec2(1.,as); vec4 s=S(cc); float r=sqrt(1.-lum(s.rgb))*.72; float d=smoothstep(r+.08,r-.08,length(g)); c.rgb=mix(c1.rgb,c2.rgb,1.-d)*c.a; }
    else if(k==9){ vec2 q=(p-vec2(.5+.55*sin(time*.6),.2+.3*cos(time*.43)))*vec2(1.,as*.6); float f=exp(-dot(q,q)*3.2),h=exp(-dot(p-vec2(.05,.9),p-vec2(.05,.9))*5.)*(.6+.4*sin(time*.9)); c.rgb=1.-(1.-c.rgb)*(1.-(vec3(1.,.42,.12)*f+vec3(1.,.2,.28)*h)*a*.85*c.a); }
    else if(k==10){ float fl=1.-.10*a*hash(vec2(floor(time*18.),2.)); float sc=step(.9985-.001*a,hash(vec2(floor(p.x*600.),floor(time*8.)))); float ds=step(.99985-.0002*a,hash(floor(p*R/3.)+floor(time*14.))); c.rgb=mix(c.rgb,vec3(lum(c.rgb))*vec3(1.08,.97,.8),.55*a)*fl; c.rgb+=(sc*.22+ds*.7)*a*c.a; vec2 d=p-.5; c.rgb*=1.-a*.7*smoothstep(.15,.6,dot(d,d)*1.6); }
    else if(k==11){ vec2 d=p-.5; float r=dot(d,d); p=.5+d*(1.+a*.55*(r-.18)); vec4 q=(p.x<0.||p.y<0.||p.x>1.||p.y>1.)?vec4(0,0,0,1):S(p); q.rgb*=1.-.28*a*(.5+.5*sin(p.y*R.y/R.x*270.*6.283)); c=q; }
    else if(k==12){ vec2 e=1.6/R; float gx=lum(S(p+vec2(e.x,0)).rgb)-lum(S(p-vec2(e.x,0)).rgb),gy=lum(S(p+vec2(0,e.y)).rgb)-lum(S(p-vec2(0,e.y)).rgb); float l=smoothstep(.05,.35,length(vec2(gx,gy))*1.6); c.rgb=mix(c.rgb,mix(c1.rgb,c2.rgb,l)*c.a,a); }
    o=c; }`,
  adjust: HEAD + GRADE + `uniform float op; void main(){ vec4 s=texture(T,uv); vec3 c=s.a>0.?s.rgb/s.a:s.rgb; o=mix(s,vec4(grade(c,uv)*s.a,s.a),op); }`,
  /* przejścia: T = klip schodzący, B = wchodzący */
  trans: HEAD + `uniform sampler2D B; uniform int k; uniform float p; uniform vec4 c1;
    vec4 A(vec2 q){ return q.x<0.||q.y<0.||q.x>1.||q.y>1.?vec4(0):texture(T,q); } vec4 D(vec2 q){ return q.x<0.||q.y<0.||q.x>1.||q.y>1.?vec4(0):texture(B,q); }
    vec4 Am(vec2 q){ return texture(T,1.-abs(1.-mod(q,2.))); } vec4 Dm(vec2 q){ return texture(B,1.-abs(1.-mod(q,2.))); }
    void main(){ float e=p*p*(3.-2.*p),io=p<.5?8.*p*p*p*p:1.-pow(-2.*p+2.,4.)/2.; vec2 u=uv; float as=R.y/R.x;
    if(k==0) o=mix(A(u),D(u),e);
    else if(k==1){ vec4 s=p<.5?A(u):D(u); o=mix(s,vec4(c1.rgb,1.)*max(s.a,step(.001,s.a)),1.-abs(2.*p-1.)); }
    else if(k==2){ vec2 d=c1.xy; o=A(u+d*io)+D(u-d*(1.-io)); }
    else if(k==3){ vec2 d=c1.xy; vec4 b=D(u-d*(1.-io)); vec4 a=A(u+d*io*.3); a.rgb*=1.-.5*io; o=b+a*(1.-b.a); }
    else if(k==4){ vec4 s=vec4(0); float bl=sin(p*3.14159)*.22; vec2 d=c1.xy; for(int i=0;i<16;i++){ vec2 q=u+d*(float(i)/15.-.5)*bl; s+=io<.5?Am(q+d*io*2.):Dm(q+d*(io*2.-2.)); } o=s/16.; }
    else if(k==5){ float za=1.+io*2.2,zb=.35+.65*io; vec4 a=vec4(0),b=vec4(0); for(int i=0;i<10;i++){ float f=1.+float(i)*.022*sin(p*3.14159); a+=Am((u-.5)/(za*f)+.5); b+=Dm((u-.5)/(zb*f)+.5); } o=mix(a,b,smoothstep(.35,.65,p))/10.; }
    else if(k==6){ float st=floor(p*14.),b=floor(u.y*mix(6.,30.,hash(vec2(st,4.)))); float am=sin(p*3.14159); float sh=(hash(vec2(b,st))-.5)*am*.5*step(.35,hash(vec2(b,st+3.))); vec2 q=vec2(fract(u.x+sh),u.y); vec2 d=vec2(am*.035,0); bool f=hash(vec2(b,st+11.))<p; vec4 r=f?D(q+d):A(q+d),m=f?D(q):A(q),l=f?D(q-d):A(q-d); o=vec4(r.r,m.g,l.b,m.a); }
    else if(k==7){ float x=dot(u-.5,normalize(vec2(1.,-.35)))+.5; float w=smoothstep(-.02,.02,io*1.3-.15-x); o=mix(A(u),D(u),w); float ln=1.-smoothstep(.0,.012,abs(io*1.3-.15-x)); o.rgb=mix(o.rgb,c1.rgb,ln*o.a); }
    else if(k==8){ float r=length((u-.5)*vec2(1.,as)); float m=length(vec2(.5,.5*as)); o=mix(A(u),D(u),smoothstep(io*m*1.05+.004,io*m*1.05-.004,r)); }
    else if(k==9){ vec4 a=A(u),b=D(u); float f=1.-abs(2.*p-1.); o=mix(a,b,smoothstep(.4,.6,p)); o.rgb=min(vec3(1),o.rgb+f*f*o.a*1.1); }
    else if(k==10){ float n=hash(floor(u*vec2(14.,14.*as))); o=mix(A(u),D(u),step(n,p*1.02-.01)); }
    else if(k==11){ float an=(io-(p<.5?0.:1.))*1.9; vec2 q=(u-.5)*vec2(1.,as); float s=1.+sin(p*3.14159)*.7; q=mat2(cos(an),-sin(an),sin(an),cos(an))*q/s; q=q/vec2(1.,as)+.5; o=p<.5?Am(q):Dm(q); }
    else { float l=lum(D(u).rgb); o=mix(A(u),D(u),smoothstep(l*.8,l*.8+.2,p*1.0)); } }`,
  /* tryby mieszania: T = warstwa, B = to, co pod spodem */
  blend: HEAD + `uniform sampler2D B; uniform int k; uniform float op; void main(){ vec4 s=texture(T,uv)*op,d=texture(B,uv); vec3 a=s.a>0.?s.rgb/s.a:vec3(0),b=d.a>0.?d.rgb/d.a:vec3(0),r=a;
    if(k==1) r=a*b; else if(k==2) r=1.-(1.-a)*(1.-b); else if(k==3) r=mix(2.*a*b,1.-2.*(1.-a)*(1.-b),step(.5,b)); else if(k==4) r=min(a+b,1.); else if(k==5) r=mix(2.*a*b+b*b*(1.-2.*a),sqrt(b)*(2.*a-1.)+2.*b*(1.-a),step(.5,a)); else if(k==6) r=abs(a-b); else if(k==7) r=min(a,b); else if(k==8) r=max(a,b);
    vec3 m=mix(a,r,d.a); o=vec4(m*s.a+d.rgb*(1.-s.a),s.a+d.a*(1.-s.a)); }`,
  /* RGB -> I420 (bt709, zakres tv) upakowane po 4 bajty w RGBA: jeden odczyt zamiast czterech bajtów na piksel */
  yuv: `#version 300 es
precision highp float; precision highp int; uniform sampler2D T; uniform ivec2 Z; out vec4 o;
float Y(int n){ vec3 c=texelFetch(T,ivec2(n%Z.x,n/Z.x),0).rgb; return (16.+219.*dot(c,vec3(.2126,.7152,.0722)))/255.; }
float UV(int n,bool u){ int w=Z.x/2; ivec2 p=ivec2(n%w,n/w)*2; vec3 c=(texelFetch(T,p,0).rgb+texelFetch(T,p+ivec2(1,0),0).rgb+texelFetch(T,p+ivec2(0,1),0).rgb+texelFetch(T,p+ivec2(1,1),0).rgb)*.25; float y=dot(c,vec3(.2126,.7152,.0722)); return (128.+224.*(u?(c.b-y)/1.8556:(c.r-y)/1.5748))/255.; }
float B(int n){ int s=Z.x*Z.y,q=s/4; return n<s?Y(n):n<s+q?UV(n-s,true):UV(n-s-q,false); }
void main(){ ivec2 f=ivec2(gl_FragCoord.xy); int n=(f.y*(Z.x/4)+f.x)*4; o=vec4(B(n),B(n+1),B(n+2),B(n+3)); }`,
};
export const TRANS = { dissolve: [0], black: [1, [0, 0, 0]], white: [1, [1, 1, 1]], pushL: [2, [1, 0]], pushU: [2, [0, 1]], coverL: [3, [1, 0]], coverU: [3, [0, 1]], whipL: [4, [1, 0]], whipU: [4, [0, 1]], zoom: [5], glitch: [6], wipe: [7, [1, 1, 1]], circle: [8], flash: [9], blocks: [10], spin: [11], luma: [12] };
export const FX = { pixel: 1, rgb: 2, glitch: 3, vhs: 4, zoomblur: 5, mirror: 6, duo: 7, halftone: 8, leak: 9, film: 10, crt: 11, lines: 12 };
export const BLEND = { multiply: 1, screen: 2, overlay: 3, add: 4, soft: 5, diff: 6, darken: 7, lighten: 8 };
export const GKEYS = ["exp", "con", "sat", "temp", "tint", "hi", "sh", "blk", "hue", "vig", "grain", "sharp", "fade", "split", "vib"];
export const rgb = (h, a = 1) => { h = (h || "#000000").replace("#", ""); if (h.length === 3) h = [...h].map(c => c + c).join(""); const n = parseInt(h, 16) || 0; return [(n >> 16) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, a]; };

export class GL {
  constructor(canvas) {
    this.canvas = canvas; const gl = this.gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("Ta karta graficzna albo sterownik nie obsługuje WebGL 2. Zaktualizuj sterowniki karty graficznej.");
    this.pr = {}; this.pool = []; this.W = this.H = 0; const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); this.maxTex = gl.getParameter(gl.MAX_TEXTURE_SIZE); this.white = this.tex(); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));
    this.lut0 = gl.createTexture(); gl.bindTexture(gl.TEXTURE_3D, this.lut0); gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA8, 1, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  }
  prog(name) {
    if (this.pr[name]) return this.pr[name]; const gl = this.gl, p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS[name]]]) { const sh = gl.createShader(t); gl.shaderSource(sh, s); gl.compileShader(sh); if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(`Shader ${name}: ${gl.getShaderInfoLog(sh)}`); gl.attachShader(p, sh); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(`Program ${name}: ${gl.getProgramInfoLog(p)}`);
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name.replace("[0]", "")] = [gl.getUniformLocation(p, a.name), a.type, a.size]; } return this.pr[name] = { p, u };
  }
  tex(filter) { const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, filter || gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return t; }
  upload(t, src, mip) { const gl = this.gl; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); if (mip) { gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.generateMipmap(gl.TEXTURE_2D); } }
  uploadMask(t, data, w, h) { const gl = this.gl; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, w, h, 0, gl.RED, gl.UNSIGNED_BYTE, data); }
  lut(size, data) { const gl = this.gl, t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_3D, t); for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(gl.TEXTURE_3D, k, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA8, size, size, size, 0, gl.RGBA, gl.UNSIGNED_BYTE, data); return t; }
  target(w = this.W, h = this.H) { // bufor z puli; zwróć przez free()
    const gl = this.gl; let f = this.pool.find(f => !f.used && f.w === w && f.h === h);
    if (!f) { if (this.pool.length > 24) { const i = this.pool.findIndex(f => !f.used); if (i >= 0) { const [o] = this.pool.splice(i, 1); gl.deleteTexture(o.t); gl.deleteFramebuffer(o.fb); } } const t = this.tex(); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); f = { t, fb, w, h }; this.pool.push(f); }
    f.used = true; return f;
  }
  free(...fs) { for (const f of fs) if (f) f.used = false; }
  clear(f, c = [0, 0, 0, 0]) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, f ? f.fb : null); gl.viewport(0, 0, f ? f.w : this.canvas.width, f ? f.h : this.canvas.height); gl.clearColor(...c); gl.clear(gl.COLOR_BUFFER_BIT); }
  /* Rysuje prostokąt. M = {x, y, w, h, r (stopnie), fx, fy}; brak = cały bufor. tex: {T, K, B, L}. */
  draw(name, dst, tex, u = {}, M, blend = false, crop = [0, 0, 1, 1]) {
    const gl = this.gl, { p, u: U } = this.prog(name), w = dst ? dst.w : this.canvas.width, h = dst ? dst.h : this.canvas.height; gl.useProgram(p); gl.bindFramebuffer(gl.FRAMEBUFFER, dst ? dst.fb : null); gl.viewport(0, 0, w, h);
    let i = 0; for (const k of ["T", "K", "B", "L"]) { if (!U[k]) continue; const t3 = k === "L"; gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(t3 ? gl.TEXTURE_3D : gl.TEXTURE_2D, tex[k] || (t3 ? this.lut0 : this.white)); gl.uniform1i(U[k][0], i++); }
    const m = M || { x: w / 2, y: h / 2, w, h, r: 0 }, a = (m.r || 0) * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), sx = m.w * (m.fx ? -1 : 1), sy = m.h * (m.fy ? -1 : 1);
    if (U.M) gl.uniformMatrix3fv(U.M[0], false, [c * sx, s * sx, 0, -s * sy, c * sy, 0, m.x, m.y, 1]); if (U.R) gl.uniform2f(U.R[0], w, h); if (U.C) gl.uniform4f(U.C[0], ...crop); if (U.flip) gl.uniform1f(U.flip[0], dst ? 1 : -1);
    for (const k in u) { const q = U[k]; if (!q) continue; const [loc, ty, n] = q, v = u[k]; if (ty === gl.FLOAT) n > 1 ? gl.uniform1fv(loc, v) : gl.uniform1f(loc, v); else if (ty === gl.INT) gl.uniform1i(loc, v); else if (ty === gl.FLOAT_VEC2) gl.uniform2f(loc, v[0], v[1]); else if (ty === gl.FLOAT_VEC3) gl.uniform3f(loc, v[0], v[1], v[2]); else if (ty === gl.FLOAT_VEC4) gl.uniform4f(loc, v[0], v[1], v[2] || 0, v[3] ?? 1); else if (ty === gl.INT_VEC2) gl.uniform2i(loc, v[0], v[1]); }
    if (blend) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); } else gl.disable(gl.BLEND); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  /* Rozmycie: zmniejszenie + kilka przebiegów Gaussa. sigma w pikselach bufora źródłowego. */
  blur(t, w, h, sigma) {
    const k = Math.max(1, Math.min(16, Math.floor(sigma / 3))), bw = Math.max(4, Math.round(w / k)), bh = Math.max(4, Math.round(h / k)); let a = this.target(bw, bh), b = this.target(bw, bh); this.draw("copy", a, { T: t }, { op: 1 });
    const s = sigma / k, n = Math.max(1, Math.min(8, Math.ceil((s / 1.8) ** 2))), r = s / Math.sqrt(n) / 1.8; for (let i = 0; i < n; i++) { this.draw("blur", b, { T: a.t }, { dir: [r / bw, 0] }); this.draw("blur", a, { T: b.t }, { dir: [0, r / bh] }); } this.free(b); return a;
  }
  readYUV(f, out) { const gl = this.gl, y = this.target(f.w / 4, f.h * 3 / 2); this.draw("yuv", y, { T: f.t }, { Z: [f.w, f.h] }); gl.readPixels(0, 0, y.w, y.h, gl.RGBA, gl.UNSIGNED_BYTE, out); this.free(y); return out; }
  readRGBA(f, out) { const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, f.fb); gl.readPixels(0, 0, f.w, f.h, gl.RGBA, gl.UNSIGNED_BYTE, out); return out; }
}
/* .cube -> tekstura 3D */
export function parseCube(txt) { let n = 0; const v = []; for (const l of txt.split(/\r?\n/)) { const m = l.match(/^LUT_3D_SIZE\s+(\d+)/); if (m) { n = +m[1]; continue; } if (/^\s*[-\d.]/.test(l)) { const p = l.trim().split(/\s+/).map(Number); if (p.length >= 3) v.push(p); } } if (!n || v.length < n ** 3) throw new Error("To nie jest poprawny LUT 3D (.cube)."); const d = new Uint8Array(n ** 3 * 4); for (let i = 0; i < n ** 3; i++) { for (let k = 0; k < 3; k++) d[i * 4 + k] = Math.round(Math.max(0, Math.min(1, v[i][k])) * 255); d[i * 4 + 3] = 255; } return { size: n, data: d }; }
