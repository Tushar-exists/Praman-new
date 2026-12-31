// Runs in every page before its own code: time moves only when the camera takes a frame.
(() => {
  let now = 0;
  let id = 0;
  let frames = new Map();
  const timers = new Map();
  const began = new Map();
  const base = Date.now();
  const later = (every) => (run, ms = 0, ...rest) => {
    timers.set(++id, { run: () => run(...rest), at: now + ms, every: every ? Math.max(1, ms) : 0 });
    return id;
  };
  performance.now = () => now;
  Date.now = () => base + now;
  window.setTimeout = later(false);
  window.setInterval = later(true);
  window.clearTimeout = window.clearInterval = (one) => timers.delete(one);
  window.requestAnimationFrame = (run) => (frames.set(++id, run), id);
  window.cancelAnimationFrame = (one) => frames.delete(one);

  // An answer takes the server seconds. The film shows WAIT of them, then holds the clock.
  const WAIT = 1100;
  const open = new Set();
  const realFetch = window.fetch;
  window.fetch = async (...request) => {
    const slow = String(request[0]).endsWith("/ask");
    const one = { from: now, wait: slow ? WAIT : 0 };
    open.add(one);
    try {
      const reply = await realFetch(...request);
      const body = await reply.clone().arrayBuffer();
      if (slow && now - one.from < WAIT) {
        open.delete(one);
        await new Promise((go) => window.setTimeout(go, WAIT - (now - one.from)));
      }
      return new Response(reply.status === 204 ? null : body, reply);
    } finally {
      open.delete(one);
    }
  };

  window.__busy = () => [...open].some((one) => now - one.from >= one.wait);
  window.__tick = (time) => {
    now = time;
    for (const [key, timer] of [...timers].sort((a, b) => a[1].at - b[1].at)) {
      if (timer.at > now || !timers.has(key)) continue;
      if (timer.every) timer.at = now + timer.every;
      else timers.delete(key);
      timer.run();
    }
    const due = frames;
    frames = new Map();
    for (const run of due.values()) run(now);
    for (const animation of document.getAnimations()) {
      if (animation.playState === "finished") continue;
      if (!began.has(animation)) {
        animation.pause();
        began.set(animation, now);
      }
      const at = now - began.get(animation);
      if (at >= animation.effect.getComputedTiming().endTime) animation.finish();
      else animation.currentTime = at;
    }
  };
})();
