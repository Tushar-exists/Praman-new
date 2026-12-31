import { Play } from "lucide-react";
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
            This is the real product, not a mock-up. Only the waiting time is cut.
          </p>
        </Dialog>
      )}
    </>
  );
}

/** A short silent scene. It plays only in sight, and only for people who like motion. */
export function Clip({ name, about }: { name: string; about: string }) {
  const video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const clip = video.current!;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const seen = new IntersectionObserver(
      ([entry]) => (entry.isIntersecting ? void clip.play().catch(() => {}) : clip.pause()),
      { threshold: 0.5 },
    );
    seen.observe(clip);
    return () => seen.disconnect();
  }, []);
  return (
    <video
      ref={video}
      muted
      loop
      controls
      playsInline
      preload="none"
      poster={`/film/${name}.jpg`}
      src={`/film/${name}.mp4`}
      aria-label={about}
      className="aspect-video w-full rounded-xl border border-line bg-white"
    />
  );
}
