// The scripts of the films. Each one uses the site as a person would: it points, clicks and types.

const $ = (id) => document.getElementById(id);
const site = $("site");
const sounds = [];
const sound = (name) => sounds.push({ name, at: performance.now() });
const wait = (ms) => new Promise((go) => setTimeout(go, ms));
const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const out = (t) => 1 - (1 - t) ** 4;

function play(ms, draw, curve = ease) {
  const from = performance.now();
  return new Promise((done) => {
    const step = (now) => {
      const t = Math.min(1, (now - from) / ms);
      draw(curve(t));
      if (t < 1) requestAnimationFrame(step);
      else done();
    };
    step(from);
  });
}

// Camera: which point of the window stands in the middle, and how close.
let view = { x: 960, y: 435, zoom: 1 };
function look({ x, y, zoom }) {
  view = { x, y, zoom };
  $("world").style.transform = `translate(${960 - x * zoom}px, ${435 - y * zoom}px) scale(${zoom})`;
}
const camera = (to, ms = 1100) => {
  const from = view;
  const mix = (a, b, t) => a + (b - a) * t;
  return play(ms, (t) => look({ x: mix(from.x, to.x, t), y: mix(from.y, to.y, t), zoom: mix(from.zoom, to.zoom, t) }));
};
const FULL = { x: 960, y: 435, zoom: 1 };

async function caption(text) {
  const box = $("caption");
  if (box.textContent) await play(180, (t) => (box.style.opacity = 1 - t));
  box.textContent = text;
  await play(420, (t) => {
    box.style.opacity = t;
    box.style.transform = `translateY(${(1 - t) * 14}px)`;
  }, out);
}
const cover = (to, ms = 260) => play(ms, (t) => ($("cover").style.opacity = to ? t : 1 - t));
const note = (show) => play(200, (t) => ($("note").style.opacity = show ? t : 1 - t));

// The site
const page = () => site.contentDocument;
async function until(find) {
  for (let i = 0; i < 900; i++) {
    const found = find();
    if (found) return found;
    await wait(16);
  }
  throw new Error(`Never appeared: ${find}`);
}
const named = (tag, text) => () =>
  [...page().querySelectorAll(tag)].find((one) => (one.ariaLabel || one.textContent).trim().startsWith(text));
async function open(path, key) {
  if (key) localStorage.setItem("praman-keys", JSON.stringify({ ...JSON.parse(localStorage.getItem("praman-keys")), current: key }));
  site.src = path;
  await wait(50);
  await until(() => page()?.readyState === "complete" && page().querySelector("h1"));
  await wait(120);
}
function place(element) {
  const { x, y, width, height } = element.getBoundingClientRect();
  return { x: 241 + x + width / 2, y: 7 + y + height / 2 };
}
let hand = { x: 1500, y: 760 };
function point(x, y) {
  hand = { x, y };
  $("cursor").style.transform = `translate(${x}px, ${y}px)`;
}
async function press(find, ms = 650) {
  const element = await until(find);
  const [from, to] = [hand, place(element)];
  await play(ms, (t) => point(from.x + (to.x - from.x) * t, from.y + (to.y - from.y) * t));
  await play(90, (t) => ($("cursor").style.scale = 1 - 0.14 * t));
  sound("click");
  element.click();
  await play(120, (t) => ($("cursor").style.scale = 0.86 + 0.14 * t));
}
async function type(find, text, speed = 26) {
  const input = await until(find);
  const set = Object.getOwnPropertyDescriptor(site.contentWindow.HTMLInputElement.prototype, "value").set;
  input.focus();
  for (let i = 1; i <= text.length; i++) {
    set.call(input, text.slice(0, i));
    input.dispatchEvent(new site.contentWindow.Event("input", { bubbles: true }));
    if (text[i - 1] !== " ") sound("key");
    await wait(speed + ((i * 7) % 5) * 5);
  }
}
const question = () => page().querySelector("input[aria-label=Question]");
const answer = () => page().querySelector("article");
async function ask(text, speed) {
  await type(question, text, speed);
  await wait(180);
  await press(named("button", "Ask"), 500);
  note(true);
  await until(answer);
  note(false);
}
/** The page without the menu on its left. */
const PAGE = { x: 1076, y: 345, zoom: 1.45 };

async function end() {
  $("end").innerHTML = await (await fetch("/film/logo.svg")).text();
  const svg = $("end").querySelector("svg");
  const [p, block, name] = svg.querySelectorAll("path");
  $("end").insertAdjacentHTML("beforeend", "<p>Free and open source.</p>");
  const line = $("end").querySelector("p");
  for (const one of [p, name, line]) one.style.opacity = 0;
  block.style.clipPath = "inset(0 100% 0 0)";
  $("end").style.visibility = "visible";
  await play(220, (t) => ($("end").style.opacity = t));
  await play(300, (t) => (p.style.opacity = t));
  await wait(160);
  sound("mark");
  await play(520, (t) => (block.style.clipPath = `inset(0 ${100 - 100 * t}% 0 0)`));
  await wait(120);
  await play(500, (t) => {
    name.style.opacity = t;
    name.style.transform = `translateX(${(t - 1) * 8}px)`;
  }, out);
  await wait(200);
  await play(400, (t) => (line.style.opacity = t));
  await wait(1900);
}

async function start(path, key, at) {
  $("cover").style.opacity = 1;
  await open(path, key);
  look(at);
}

const CAMERA = "¿Cuánto pesa la cámara de televisión que filmará en la superficie lunar?";

// A film is a list of scenes. Each one is rendered alone, so that they can run side by side.
const films = {
  teaser: [
    // The picture of the home page: a recorded real run
    async () => {
      $("cursor").style.opacity = 0;
      await start("/", "sample", { x: 960, y: 262, zoom: 1.33 });
      const box = await until(() => page().querySelector("canvas"));
      page().querySelector("header").style.display = "none";
      const top = box.getBoundingClientRect().top + site.contentWindow.scrollY;
      site.contentWindow.scrollTo({ top: top + 24, behavior: "instant" });
      named("button", "Replay")().click();
      $("caption").style.fontSize = "56px";
      const asked = page().querySelector("button[aria-checked=true] bdi").textContent;
      await cover(false, 300);
      await caption(asked);
      await wait(3500);
      sound("mark");
      await wait(900);
      $("caption").style.fontSize = "";
      await caption("Every answer, with its proof.");
      await wait(2000);
      await cover(true);
    },
    // A question that the document can't answer
    async () => {
      point(1230, 620);
      await start("/app/ask", "sample", PAGE);
      await cover(false);
      caption("Ask what it can't know.");
      await wait(500);
      await ask("How many parachutes does the capsule have?");
      await caption("Or an honest no.");
      await wait(1900);
      await cover(true);
    },
    // A switch that really changes the search
    async (key) => {
      point(1200, 660);
      await start("/app", key, { x: 960, y: 390, zoom: 1.25 });
      await cover(false);
      caption("Every switch really changes the search.");
      await press(named("button", "Change"));
      const reranking = await until(named("button[role=switch]", "Reranking"));
      await wait(300);
      const { x, y } = place(reranking);
      await camera({ x: x - 270, y, zoom: 1.6 }, 700);
      await press(named("button[role=switch]", "Reranking"), 500);
      await wait(500);
      named("button", "Save as")().scrollIntoView({ block: "center" });
      await press(named("button", "Save as"), 500);
      await wait(350);
      await cover(true, 160);
      point(1230, 400);
      await start("/app/ask", key, PAGE);
      await cover(false, 160);
      await ask(CAMERA, 12);
      await wait(900);
      caption("Reranking is off, so that step is gone.");
      const steps = place(named("article section", "How it got there")());
      await camera({ x: steps.x - 210, y: steps.y, zoom: 1.7 }, 900);
      await wait(2300);
      await cover(true);
    },
    // Measured
    async () => {
      $("cursor").style.opacity = 0;
      await start("/app/evals", "sample", PAGE);
      await cover(false);
      caption("Every number is really measured.");
      await wait(1500);
      const frame = site.contentWindow;
      await play(2600, (t) => frame.scrollTo({ top: t * 860, behavior: "instant" }));
      await wait(900);
      await cover(true);
    },
    // Connect, and the end card
    async (key) => {
      point(1300, 640);
      await start("/app/connect", key, PAGE);
      await cover(false);
      caption("Connect it in one paste.");
      await wait(900);
      await press(named("button[role=tab]", "API"), 500);
      await wait(800);
      await press(named("button[role=tab]", "MCP"), 400);
      await wait(1300);
      await end();
    },
  ],
};

window.__start = (name, scene, key) => {
  films[name][scene](key).then(
    () => (window.__done = { sounds }),
    (error) => (window.__done = { error: String(error?.stack ?? error), sounds }),
  );
};
window.__scenes = (name) => films[name].length;
