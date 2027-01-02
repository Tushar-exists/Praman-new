# Films

Every film is the real product, driven by a script in headless Chrome. A controlled clock makes each frame exact. The only things added are the captions, the cursor and the end card. While the server works on an answer the clock stands still, so the wait is shorter than in real life. The film says so.

```bash
npm install
# Start Praman with a new data folder and the site built, then:
node render.mjs teaser http://127.0.0.1:8000
```

Then `uv run python brand/film/finish.py` joins the scenes, adds the sound and puts the films into `web/public/film`. Needs Chrome and ffmpeg. The scripts are in `shots.js`. Scenes render one at a time, so that the answer times on the screen are not slowed down by the camera. `TOGETHER=3` is faster, for a rough cut.

## The launch film

19 seconds for social media: light, large words and glass. Unlike the teaser it is drawn, not filmed. The question, the numbers, the passage and the proof are the recorded run that the home page shows.

```bash
node launch.mjs http://127.0.0.1:8000 look 5.4 12.3   # single moments, in out/
node launch.mjs http://127.0.0.1:8000                 # every frame, about half an hour
uv run python brand/film/launch.py                    # the music, and out/praman-launch.mp4
```

`node launch.mjs http://127.0.0.1:8000 30 1` is a quick draft. The times of all scenes are in `AT` in `launch.js`.
