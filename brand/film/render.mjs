// node render.mjs FILM ADDRESS [frames per second] [only this scene]
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const [name, address, fps = "60", only] = process.argv.slice(2);
const TOGETHER = Number(process.env.TOGETHER ?? 1); // more is faster, but slows the answers down
const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "../..");
const files = {
  "/film/stage.html": [join(here, "stage.html"), "text/html"],
  "/film/shots.js": [join(here, "shots.js"), "text/javascript"],
  "/film/logo.svg": [join(root, "brand/logo/logo.svg"), "image/svg+xml"],
  "/film/geist.woff2": [
    join(root, "web/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2"),
    "font/woff2",
  ],
};
mkdirSync(join(here, "out"), { recursive: true });
const to = (end) => join(here, "out", `${name}${end}`);

/** A project of its own, with the press kit, for the shots that change settings. */
async function project() {
  const post = async (path, key, body, type = "application/json") => {
    const reply = await fetch(`${address}/v1${path}`, {
      method: "POST",
      headers: { "Content-Type": type, ...(key && { Authorization: `Bearer ${key}` }) },
      body,
    });
    if (!reply.ok) throw new Error(`${path}: ${await reply.text()}`);
    return reply.json();
  };
  const made = await post("/keys", "", JSON.stringify({ name: "Apollo 11" }));
  const text = readFileSync(join(root, "praman/sample/apollo-11.md"));
  await post("/documents?name=Apollo%2011%20press%20kit.md", made.key, text, "text/markdown");
  return made;
}

const browserFor = () =>
  puppeteer.launch({
    executablePath: process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
    // Software drawing: reading frames back from a graphics chip is five times slower.
    args: ["--hide-scrollbars", "--force-color-profile=srgb", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
  });

async function stage(browser) {
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080 });
  page.on("pageerror", (error) => console.log("page:", error.message));
  await page.evaluateOnNewDocument(readFileSync(join(here, "clock.js"), "utf8"));
  await page.setRequestInterception(true);
  page.on("request", async (request) => {
    const file = files[new URL(request.url()).pathname];
    if (file) return request.respond({ contentType: file[1], body: readFileSync(file[0]) });
    if (!request.isNavigationRequest()) return request.continue();
    // The site forbids other pages to show it in a frame, as it should. Only the film may.
    const reply = await fetch(request.url());
    await request.respond({ contentType: "text/html", body: await reply.text() });
  });
  await page.goto(`${address}/film/stage.html`, { waitUntil: "load" });
  await page.waitForFunction("window.__scenes", { polling: 50 });
  return page;
}

/** One moment: run what is due in every page, and wait until each has drawn it. */
function tick(part, time) {
  return part
    .evaluate(async (now) => {
      const rest = () =>
        new Promise((go) => {
          const channel = new MessageChannel();
          channel.port1.onmessage = go;
          channel.port2.postMessage(0);
        });
      window.__tick(now);
      await rest();
      await rest();
      while (window.__busy()) await rest();
      await rest();
    }, time)
    .catch(() => {}); // a page that is being left
}

async function render(scene) {
  const own = await project();
  const browser = await browserFor();
  const page = await stage(browser);
  await page.evaluate(async (made) => {
    const mine = { id: made.id, name: made.name, secret: made.key };
    localStorage.setItem("praman-keys", JSON.stringify({ keys: [mine], current: mine.id }));
    await document.fonts.load("600 76px Geist");
  }, own);
  const file = to(`-${scene}.mp4`);
  const ffmpeg = spawn(
    "ffmpeg",
    [
      ...["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", fps, "-i", "-"],
      ...["-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", file],
    ],
    { stdio: ["pipe", "inherit", "inherit"] },
  );
  const camera = await page.createCDPSession();
  await page.evaluate((film, number, key) => window.__start(film, number, key), name, scene, own.id);
  let done;
  let frame = 0;
  for (; !done && frame < 60 * fps; frame++) {
    for (const part of page.frames()) await tick(part, (frame * 1000) / fps);
    const shot = { format: "jpeg", quality: 96, optimizeForSpeed: true };
    const { data } = await camera.send("Page.captureScreenshot", shot);
    if (!ffmpeg.stdin.write(Buffer.from(data, "base64"))) {
      await new Promise((go) => ffmpeg.stdin.once("drain", go));
    }
    done = await page.evaluate("window.__done");
  }
  ffmpeg.stdin.end();
  await new Promise((go) => ffmpeg.on("close", go));
  await browser.close();
  await fetch(`${address}/v1/key`, { method: "DELETE", headers: { Authorization: `Bearer ${own.key}` } });
  if (!done || done.error) throw new Error(`Scene ${scene}: ${done?.error ?? "it never ended"}`);
  console.log(`Scene ${scene}: ${(frame / fps).toFixed(1)} s`);
  return { file, seconds: frame / fps, sounds: done.sounds };
}

const first = await browserFor();
const count = await (await stage(first)).evaluate((film) => window.__scenes(film), name);
await first.close();
const waiting = only === undefined ? [...Array(count).keys()] : [Number(only)];
const scenes = [];
await Promise.all(
  Array.from({ length: TOGETHER }, async () => {
    while (waiting.length) {
      const scene = waiting.shift();
      scenes[scene] = await render(scene);
    }
  }),
);
const ready = scenes.filter(Boolean);
let from = 0;
const sounds = ready.flatMap((scene) => {
  const mine = scene.sounds.map((sound) => ({ ...sound, at: sound.at / 1000 + from }));
  from += scene.seconds;
  return mine;
});
writeFileSync(to("-sounds.json"), JSON.stringify({ seconds: from, sounds }));
writeFileSync(to("-scenes.txt"), ready.map(({ file }) => `file '${file.replaceAll("\\", "/")}'`).join("\n"));
