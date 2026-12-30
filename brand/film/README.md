# Films

Every film is the real product, driven by a script in headless Chrome. A controlled clock makes each frame exact. The only things added are the captions, the cursor and the end card. While the server works on an answer the clock stands still, so the wait is shorter than in real life. The film says so.

```bash
npm install
# Start Praman with a new data folder and the site built, then:
node render.mjs teaser http://127.0.0.1:8000
```

Then `uv run python brand/film/finish.py` joins the scenes, adds the sound and puts the films into `web/public/film`. Needs Chrome and ffmpeg. The scripts are in `shots.js`. Scenes render one at a time, so that the answer times on the screen are not slowed down by the camera. `TOGETHER=3` is faster, for a rough cut.
