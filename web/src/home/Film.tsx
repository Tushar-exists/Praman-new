import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, Dialog } from "../ui/basics";

const TEASER =
  "Praman finds the passage that names the navy vessel and marks the words. It refuses a question that the document can't answer. Reranking is turned off, and the next answer runs without it. The test results show every question, and the last scene shows the three ways to connect.";

/** Opens the teaser. It films the real product, and only the waiting time is cut. */
export function WatchFilm() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button big onClick={() => setOpen(true)}>
        <Play className="size-4" aria-hidden />
        Watch the film
      </Button>
      {open && (
        <Dialog title="Praman in one minute" size="film" close={() => setOpen(false)}>
          <video
            autoPlay
            controls
            playsInline
            poster="/film/teaser.jpg"
            src="/film/teaser.mp4"
            aria-label={TEASER}
            className="aspect-video w-full rounded-xl border border-line bg-white"
          />
          <p className="mt-3 text-left text-[13px] text-soft">
            This is the real product, filmed with version 0.2. Only the waiting time is cut, and a newer version can answer differently.
          </p>
        </Dialog>
      )}
    </>
  );
}

/** A short silent scene. It plays only in sight, and only for people who like motion. */
export function Clip({ name, about }: { name: string; about: string }) {
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [wanted, setWanted] = useState(() => !matchMedia("(prefers-reduced-motion: reduce)").matches);
  useEffect(() => {
    const clip = video.current!;
    if (!wanted) return clip.pause();
    const seen = new IntersectionObserver(
      ([entry]) => (entry.isIntersecting ? void clip.play().catch(() => {}) : clip.pause()),
      { threshold: 0.5 },
    );
    seen.observe(clip);
    return () => seen.disconnect();
  }, [wanted]);
  const Icon = playing ? Pause : Play;
  return (
    <div className="relative">
      <video
        ref={video}
        muted
        loop
        playsInline
        preload="none"
        poster={`/film/${name}.jpg`}
        src={`/film/${name}.mp4`}
        aria-label={about}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        className="aspect-video w-full rounded-xl border border-line bg-white"
      />
      <button
        type="button"
        aria-label={playing ? "Pause the clip" : "Play the clip"}
        onClick={() => {
          setWanted(!playing);
          if (!playing) void video.current!.play().catch(() => {});
        }}
        className="absolute right-3 bottom-3 grid size-9 place-items-center rounded-full border border-line bg-white text-ink shadow-lift transition-colors hover:bg-wash"
      >
        <Icon className="size-4" aria-hidden />
      </button>
    </div>
  );
}
