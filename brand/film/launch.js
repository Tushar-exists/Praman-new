// The launch film. Every frame is a function of its time, so it can be drawn in any order.
// The question, the numbers, the passage and its proof are a recorded run of the real product.

const $ = (id) => document.getElementById(id);
const clamp = (x) => Math.min(1, Math.max(0, x));
const mix = (a, b, t) => a + (b - a) * t;
const part = (t, from, ms) => clamp((t - from) / ms);
const out = (x) => 1 - (1 - x) ** 4;
const ease = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);
const settle = (x) => (x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(9 * x)); // a little spring

export const SECONDS = 19;
const BAR = 2.2; // the light and the music breathe together
const AT = { icon: 3.3, click: 4.5, screen: 4.75, typed: 6.15, sent: 7.1, tunnel: 7.7, whip: 11, proof: 12.1, claim: 14.1, mark: 16.3, flash: 17.05 };

const { recordings, lengths } = await (await fetch("/v1/sample")).json();
const run = recordings.find((one) => one.reranked && one.proof);
const press = (await (await fetch("/film/apollo.md")).text()).split(/\n(?=## )/).slice(1);
const logo = await (await fetch("/film/logo.svg")).text();
const mark = await (await fetch("/film/mark.svg")).text();

// Light: three soft sources in a dark room. Silver, until the proof turns it yellow.
const gl = $("light").getContext("webgl", { preserveDrawingBuffer: true });
const shader = (kind, code) => {
  const one = gl.createShader(kind);
  gl.shaderSource(one, code);
  gl.compileShader(one);
  if (!gl.getShaderParameter(one, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(one));
  return one;
};
const program = gl.createProgram();
gl.attachShader(program, shader(gl.VERTEX_SHADER, "attribute vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }"));
gl.attachShader(
  program,
  shader(
    gl.FRAGMENT_SHADER,
    `precision highp float;
    uniform vec4 a, b, c; uniform vec3 power; uniform float warm, time;
    float spot(vec2 p, vec4 s) { vec2 d = (p - s.xy) / s.zw; return exp(-dot(d, d)); }
    float grain(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + time) * 43758.5453) - .5; }
    vec3 ramp(float f, vec3 k1, vec3 k2, vec3 k3, vec3 k4) {
      vec3 x = mix(vec3(.012, .012, .016), k1, smoothstep(0., .3, f));
      x = mix(x, k2, smoothstep(.22, .58, f));
      x = mix(x, k3, smoothstep(.5, .9, f));
      return mix(x, k4, smoothstep(.85, 1.35, f));
    }
    void main() {
      vec2 p = gl_FragCoord.xy / vec2(960., 540.) - 1.;
      p.x *= 1.6; p.x += .05 * sin(p.y * 2.4 + time * .9);
      float f = power.x * spot(p, a) + power.y * spot(p, b) + power.z * spot(p, c);
      vec3 cold = ramp(f, vec3(.06, .085, .14), vec3(.25, .34, .5), vec3(.62, .72, .87), vec3(.95, .97, 1.));
      vec3 gold = ramp(f, vec3(.17, .1, .0), vec3(.68, .42, .0), vec3(1., .82, .2), vec3(1., .97, .78));
      float near = smoothstep(0., .5, warm * 3.4 - length(p));
      gl_FragColor = vec4(mix(cold, gold, near) + grain(gl_FragCoord.xy) * .022, 1.);
    }`,
  ),
);
gl.linkProgram(program);
gl.useProgram(program);
gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);
gl.bindAttribLocation(program, 0, "p");
gl.vertexAttribPointer(gl.getAttribLocation(program, "p"), 2, gl.FLOAT, false, 0, 0);
const set = (name, ...v) => gl[`uniform${v.length}f`](gl.getUniformLocation(program, name), ...v);

// One breath: a horizon draws in to a ball, shoots up as a column, opens at the top, and sinks.
const BREATH = [
  // at, bottom [width, height, power], column [width, power], top [width, height, power]
  [0.0, 2.6, 0.62, 0.9, 0.5, 0, 1.2, 0.5, 0],
  [0.34, 0.85, 0.66, 0.85, 0.4, 0, 0.8, 0.5, 0],
  [0.5, 0.8, 0.95, 1.1, 0.5, 0.85, 0.9, 0.7, 0.5],
  [0.62, 1.4, 0.8, 1.15, 0.7, 0.35, 1.9, 0.62, 1.0],
  [0.76, 2.4, 0.72, 1.25, 1.1, 0, 2.5, 0.35, 0.35],
  [1.0, 2.6, 0.62, 0.9, 0.5, 0, 1.2, 0.5, 0],
];
function light(t) {
  const x = (t / BAR) % 1;
  const i = BREATH.findIndex((key) => key[0] > x);
  const [from, to] = [BREATH[i - 1], BREATH[i]];
  const u = (x - from[0]) / (to[0] - from[0]);
  const s = u * u * (3 - 2 * u);
  const [, w, h, p, cw, cp, tw, th, tp] = from.map((v, k) => mix(v, to[k], s));
  const rise = part(t, 0, 0.5);
  const calm = 1 - 0.45 * part(t, AT.tunnel, 0.5) * (1 - part(t, AT.whip, 0.4)); // the pages need the dark
  const bloom = Math.exp(-(((t - AT.proof - 0.45) / 0.5) ** 2)) * 0.7;
  set("a", 0, -1.15, w, h);
  set("b", 0, 0, cw, 1.6);
  set("c", 0, 1.2, tw, th);
  set("power", (p + bloom) * rise * calm, cp * rise * calm, tp * rise * calm);
  set("warm", ease(part(t, AT.proof + 0.1, 1.1)));
  set("time", t % 7);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

// Words: each arrives large and soft, settles, and the line then drifts away slowly.
const LINES = [
  { from: 0.35, to: 2.35, words: ["Ask", "your", "documents"], gap: 0.17 },
  { from: 2.6, to: AT.screen + 0.15, words: ["With", "ICON", "Praman"], gap: 0.17 },
  { from: AT.tunnel + 0.45, to: AT.tunnel + 1.45, words: [`${lengths.length}`, "passages"], gap: 0.09 },
  { from: AT.tunnel + 1.55, to: AT.tunnel + 2.4, words: [`${run.compared.length}`, "compared"], gap: 0.09 },
  { from: AT.tunnel + 2.5, to: AT.whip + 0.1, words: [`${run.read.length}`, "read"], gap: 0.09 },
  { from: AT.claim, to: AT.mark - 0.05, words: ["Every", "answer,", "with", "its", "proof."], gap: 0.15 },
];
for (const line of LINES) {
  const layer = document.createElement("div");
  layer.className = "layer";
  layer.innerHTML = `<div class="line">${line.words
    .map((word) => (word === "ICON" ? `<span id="icon" class="glass">${mark}</span>` : `<span>${word}</span>`))
    .join("")}</div>`;
  $("words").append(layer);
  line.layer = layer;
  line.box = layer.firstChild;
}
for (const path of $("icon").querySelectorAll("path")) path.setAttribute("fill", "#fff");
$("icon").querySelectorAll("path")[1].setAttribute("opacity", "0.55"); // yellow waits for the proof

function words(t) {
  for (const { from, to, layer, box, words: all, gap } of LINES) {
    const on = t > from && t < to + 0.3;
    layer.style.display = on ? "" : "none";
    if (!on) continue;
    const leave = ease(part(t, to, 0.28));
    box.style.transform = `scale(${1.04 - 0.05 * (t - from)})`;
    [...box.children].forEach((word, i) => {
      const icon = all[i] === "ICON";
      const begin = icon ? AT.icon : from + i * gap + (all[1] === "ICON" && i === 2 ? 0.02 : 0);
      const x = part(t, begin, icon ? 0.7 : 0.6);
      const come = icon ? settle(x) : out(x);
      const press = icon ? 0.1 * Math.exp(-(((t - AT.click) / 0.08) ** 2)) : 0;
      word.style.opacity = clamp(x * 3) * (1 - leave);
      word.style.transform = `translate(${(1 - come) * (icon ? 0 : 70)}px, ${-26 * leave}px) scale(${mix(icon ? 0.2 : 1.7, 1, come) - press})`;
      word.style.filter = `blur(${(1 - out(x)) * 16 + leave * 14}px)`;
      if (icon) word.style.width = word.style.maxWidth = `${172 * out(part(t, AT.icon - 0.1, 0.5))}px`;
      if (icon) word.style.margin = `0 ${14 * out(part(t, AT.icon - 0.1, 0.5))}px`;
    });
  }
}

// The glass screen, with the real question and one tile for each passage.
$("tiles").innerHTML = lengths
  .map((long) => `<i style="--long:${Math.round(mix(12, 60, clamp(long / Math.max(...lengths))))}px"></i>`)
  .join("");
const tiles = [...$("tiles").children];
function screen(t) {
  const on = t > AT.screen && t < AT.tunnel + 0.4;
  $("desk").style.display = on ? "" : "none";
  if (!on) return;
  const come = out(part(t, AT.screen, 1.1));
  const go = ease(part(t, AT.tunnel - 0.25, 0.6));
  const drift = t - AT.screen;
  $("screen").style.transform =
    `translate3d(0, ${mix(-900, 0, come)}px, ${mix(500, -130, come) + go * 1500}px) ` +
    `rotateX(${mix(78, 30, come) - drift * 3 - go * 24}deg) rotateZ(${mix(-10, -3, come) + drift * 1.2}deg)`;
  $("desk").style.opacity = clamp(come * 4) * (1 - go);
  const letters = Math.round(part(t, AT.screen + 0.55, AT.typed - AT.screen - 0.55) * run.question.length);
  $("ask").firstChild.textContent = run.question.slice(0, letters) || " ";
  $("ask").lastChild.style.transform = `scale(${1 - 0.16 * Math.exp(-(((t - AT.sent) / 0.07) ** 2))})`;
  const found = part(t, AT.sent + 0.05, 0.45) * tiles.length;
  tiles.forEach((tile, i) => {
    const lit = clamp(found - i);
    tile.style.background = `rgb(255 255 255 / ${0.13 + 0.45 * lit})`;
  });
}

// The cursor clicks the icon, then the arrow of the question.
function cursor(t) {
  const middle = (one) => {
    const box = one.getBoundingClientRect();
    return { x: box.x + box.width * 0.58, y: box.y + box.height * 0.55 };
  };
  const first = t < AT.screen + 0.4 ? middle($("icon")) : { x: 925, y: 575 };
  const arrow = t > AT.screen ? middle($("ask").lastChild) : first;
  const a = out(part(t, AT.icon + 0.45, 0.65));
  const b = ease(part(t, AT.typed - 0.25, 0.9));
  const x = mix(mix(2050, first.x, a), arrow.x, b);
  const y = mix(mix(900, first.y, a), arrow.y, b) - Math.sin(Math.PI * b) * 70;
  const press = Math.exp(-(((t - AT.click) / 0.08) ** 2)) + Math.exp(-(((t - AT.sent) / 0.07) ** 2));
  $("cursor").style.transform = `translate(${x}px, ${y}px) scale(${1 - 0.18 * press})`;
  $("cursor").style.opacity = part(t, AT.icon + 0.45, 0.15) * (1 - part(t, AT.sent + 0.3, 0.25));
}

// The tunnel: pages of the press kit on four sides.
const html = (text) =>
  text
    .split("\n\n")
    .map((block) => (block.startsWith("## ") ? `<h2>${block.slice(3)}</h2>` : `<p>${block}</p>`))
    .join("");
const WALLS = [
  [-1, 0],
  [1, 0],
  [0, -1],
  [0, 1],
].map(([x, y], i) => {
  const page = document.createElement("div");
  page.className = "page wall";
  page.innerHTML = `<div>${html([press[1], press[8], press[18], press[6]][i])}</div>`;
  $("tunnel").append(page);
  return { page, x, y };
});
function tunnel(t) {
  const on = t > AT.tunnel && t < AT.whip + 0.35;
  $("tunnel").style.display = on ? "" : "none";
  if (!on) return;
  const go = ease(part(t, AT.whip - 0.35, 0.6));
  const time = t - AT.tunnel;
  $("tunnel").style.transform = `rotate(${mix(-9, 3, out(part(t, AT.tunnel, 1.6))) + time * 1.3 + go * 40}deg) scale(${1 + go * 1.2})`;
  $("tunnel").style.opacity = 1 - part(t, AT.whip, 0.3);
  WALLS.forEach(({ page, x, y }, i) => {
    const come = out(part(t, AT.tunnel + 0.05 + i * 0.09, 0.9));
    const far = mix(2300, x ? 930 : 760, come);
    const turn = mix(20, 68, come);
    page.style.transform =
      `translate3d(${x * far}px, ${y * far}px, ${-420 + time * 95 + go * 900}px) ` +
      (x ? `rotateY(${-x * turn}deg)` : `rotateX(${y * turn}deg) rotateZ(${y < 0 ? 180 : 0}deg)`);
    page.firstChild.style.transform = `translateY(${-time * 120 - i * 60}px)`;
  });
}

// The page with the proof comes in like a thrown sheet of paper, and stops.
const { before, answer, after } = run.proof;
$("hero").innerHTML = `<h2>Recovery operations</h2><p>${before}<mark>${answer}</mark>${after}</p>`;
function close(t) {
  const on = t > AT.whip - 0.1 && t < AT.claim + 0.35;
  $("close").style.display = on ? "" : "none";
  if (!on) return;
  const come = out(part(t, AT.whip - 0.1, 0.95));
  const go = ease(part(t, AT.claim - 0.25, 0.55));
  const time = t - AT.whip;
  const near = ease(part(t, AT.proof - 0.35, 1.2)); // the camera leans in to the proof
  $("hero").style.transform =
    `translate3d(${mix(-1900, 0, come) + near * 130 + go * 1900}px, ${mix(900, 40, come) + near * 95 - go * 500}px, ${mix(900, -230, come) + near * 330 + time * 14}px) ` +
    `rotateX(${mix(50, 16, come) - near * 7}deg) rotateY(${mix(-65, -13, come) + near * 7 + go * 50}deg) rotateZ(${mix(-58, 3.5, come) - near * 2.5 + go * 24}deg)`;
  $("hero").querySelector("mark").style.backgroundSize = `${100 * ease(part(t, AT.proof, 0.42))}% 100%`;
}

// The end: the P, its block turns yellow, white flash, name.
$("logo").innerHTML = `${logo}<p>Free and open source</p>`;
$("logo").querySelector("svg").style.height = "150px";
const [stem, block, ...name] = $("logo").querySelectorAll("path");
function end(t) {
  const on = t > AT.mark;
  $("logo").style.display = on ? "" : "none";
  const flash = part(t, AT.flash, 0.16);
  $("flash").style.opacity = flash;
  if (!on) return;
  const come = settle(part(t, AT.mark, 0.8));
  const open = ease(part(t, AT.flash + 0.22, 0.65));
  const svg = $("logo").querySelector("svg");
  // Alone, the P stands in the middle. Then it moves aside for the name.
  svg.style.transform = `translateX(${mix(289, 0, open)}px) scale(${mix(0.3, 1.25, come) - 0.25 * open})`;
  svg.style.transformOrigin = "9% 50%";
  svg.style.opacity = part(t, AT.mark, 0.15);
  stem.setAttribute("fill", flash > 0.5 ? "#0c0c0d" : "#fff");
  block.setAttribute("fill", flash > 0.5 ? "#ffe14d" : "#fff");
  for (const letter of name) letter.style.opacity = part(t, AT.flash + 0.45, 0.45);
  const last = $("logo").querySelector("p");
  last.style.opacity = part(t, AT.flash + 0.8, 0.4);
  last.style.transform = `translateY(${12 * (1 - out(part(t, AT.flash + 0.8, 0.5)))}px)`;
}

await document.fonts.load("500 104px Geist");
await document.fonts.load("600 62px Geist");
window.__seconds = SECONDS;
window.__at = AT;
window.__draw = (t) => {
  light(t);
  words(t);
  screen(t);
  tunnel(t);
  close(t);
  cursor(t);
  end(t);
  $("small").style.opacity = part(t, AT.screen + 0.6, 0.4) * (1 - part(t, AT.tunnel - 0.2, 0.3));
};
