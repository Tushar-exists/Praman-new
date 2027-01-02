// node launch.mjs ADDRESS [frames per second] [times each frame is drawn, for motion blur]
// node launch.mjs ADDRESS look 1.2 3.4 …   draws single moments, to look at
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import puppeteer from "puppeteer-core";

const [address, fps = "60", blur = "4", ...rest] = process.argv.slice(2);
const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "../..");
const files = {
  "/film/launch.html": [join(here, "launch.html"), "text/html"],
  "/film/launch.js": [join(here, "launch.js"), "text/javascript"],
  "/film/logo.svg": [join(root, "brand/logo/logo.svg"), "image/svg+xml"],
  "/film/mark.svg": [join(root, "brand/logo/mark.svg"), "image/svg+xml"],
  "/film/apollo.md": [join(root, "praman/sample/apollo-11.md"), "text/plain; charset=utf-8"],
  "/film/geist.woff2": [join(root, "web/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2"), "font/woff2"],
};
const out = join(here, "out");
mkdirSync(out, { recursive: true });
const WORKERS = 4;

async function open() {
  const browser = await puppeteer.launch({
    executablePath: process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
    args: ["--hide-scrollbars", "--force-color-profile=srgb", "--ignore-gpu-blocklist"],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080 });
  page.on("pageerror", (error) => console.log("page:", error.message));
  await page.setRequestInterception(true);
  page.on("request", (request) => {
    const file = files[new URL(request.url()).pathname];
    if (file) request.respond({ contentType: file[1], body: readFileSync(file[0]) });
    else request.continue();
  });
  await page.goto(`${address}/film/launch.html`);
  await page.waitForFunction("window.__draw");
  const camera = await page.createCDPSession();
  const shot = async (time) => {
    await page.evaluate((t) => window.__draw(t), time);
    const { data } = await camera.send("Page.captureScreenshot", { format: "jpeg", quality: 95, optimizeForSpeed: true });
    return Buffer.from(data, "base64");
  };
  return { browser, page, shot };
}

if (fps === "look") {
  const { browser, shot } = await open();
  for (const time of [blur, ...rest]) writeFileSync(join(out, `look-${time}.jpg`), await shot(Number(time)));
  await browser.close();
  process.exit();
}

const first = await open();
const seconds = await first.page.evaluate("window.__seconds");
writeFileSync(join(out, "launch-at.json"), JSON.stringify({ seconds, ...(await first.page.evaluate("window.__at")) }));
await first.browser.close();
const frames = Math.round(seconds * Number(fps));
const draws = Number(blur);

async function piece(number) {
  const from = Math.round((frames * number) / WORKERS);
  const to = Math.round((frames * (number + 1)) / WORKERS);
  const { browser, shot } = await open();
  const file = join(out, `launch-${number}.mp4`);
  // Several moments of each frame are laid over each other, as the open shutter of a camera does.
  const filter = draws > 1 ? ["-vf", `tmix=frames=${draws},select='eq(mod(n,${draws}),${draws - 1})',setpts=N/${fps}/TB`] : [];
  const ffmpeg = spawn(
    "ffmpeg",
    [
      ...["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(fps * draws), "-i", "-"],
      ...[...filter, "-r", fps, "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", file],
    ],
    { stdio: ["pipe", "inherit", "inherit"] },
  );
  for (let frame = from; frame < to; frame++) {
    for (let k = 0; k < draws; k++) {
      const picture = await shot((frame + (0.6 * k) / draws) / fps);
      if (!ffmpeg.stdin.write(picture)) await new Promise((go) => ffmpeg.stdin.once("drain", go));
    }
  }
  ffmpeg.stdin.end();
  await new Promise((go) => ffmpeg.on("close", go));
  await browser.close();
  return file;
}
const pieces = await Promise.all([...Array(WORKERS).keys()].map(piece));
writeFileSync(join(out, "launch-pieces.txt"), pieces.map((file) => `file '${file.replaceAll("\\", "/")}'`).join("\n"));
console.log(`${frames} frames`);
