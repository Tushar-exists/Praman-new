# Praman brand

**The idea:** an answer is only finished when its proof is on the page.

The mark is a P followed by a marked block. In mathematics a solid block (∎) closes a proof. Here it is also the marked line in a document. The yellow block *is* the proof, which is why it may be yellow.

Praman is a global name. Introduce it as "Praman", say once that it means "proof", and never tie it to a country, script or flag.

## Tagline

**Every answer, with its proof.** (chosen: it says what you get)

Also considered: "The exact words, or an honest no." (good as a second line) and "Proof, not promises." (sharper, but says less).

## Voice

Plain, short, honest. Say what happens, then stop.

| Do | Don't |
|---|---|
| "I couldn't find this in your documents." | "Oops! Something went wrong." |
| "Reranking is off. Answers skip that step." | "Unlock smarter answers with AI reranking!" |
| "Not tested since you changed this." | Show an old score as if it still counts |
| "Upload a document, then ask." | "Supercharge your knowledge workflow" |
| "The test is too small to say." | "Industry-leading accuracy" |

## Logo

| File in `logo/` | Use |
|---|---|
| `logo.svg`, `logo-white.svg` | First choice: site header, README, video end card |
| `mark.svg`, `mark-white.svg` | Where the name is already on screen |
| `wordmark.svg` | Where yellow can't be printed, or the mark sits elsewhere |
| `icon.svg`, `icon-192.png`, `icon-512.png` | Favicon and app icon, redrawn for the 16 px grid |
| `icon-180.png` | Apple touch icon, square because iOS rounds it |

- **Grid:** 48 × 56 units. Stem 16, bars 12, gap 4, proof 28 × 16.
- **Clear space:** the width of the stem (a third of the mark) on every side.
- **Minimum size:** logo 20 px high, mark 16 px high. Below that use `icon.svg`.
- **Backgrounds:** white, `#fafafa` or ink only.
- **Don't** recolour or remove the block, outline it, round it, tilt it, add a shadow, or set the name in another font.
- `mark.svg`, `logo.svg` and `wordmark.svg` use `currentColor` with ink as the default. When inlining one, remove the `color` attribute on `<svg>` to inherit the text colour.

## Colour

Ink `#0c0c0d` · White `#ffffff` · Grey text `#5f5f66` · Lines `#e5e5e8` · Paper `#fafafa` · Proof `#ffe14d`

Yellow marks only words that prove an answer, and the block in the logo. Text on yellow is always ink. Never use yellow for buttons, links, charts or warnings.

## Type

- **Geist** for everything read. Headlines: 600, tracking -0.045em, line height 1.02. Titles: 600, -0.025em. Body: 400, 16 px, line height 1.6.
- **IBM Plex Mono** 400 for code, keys, file names and step times.
- Sentence case. No all-capitals labels.

## Motion

| What moves | How | Why |
|---|---|---|
| Proof mark | Wipes left to right, 420 ms, `cubic-bezier(.2, 0, 0, 1)`, once | Shows where the proof is |
| Panels and pop-ups | Fade and 8 px rise, 200 ms, same curve; out in 140 ms | Shows where they came from |
| Switches and buttons | Colour and position, 120 ms, ease-out | Confirms the press |
| The logo's block | Wipes in like the proof mark, only in video | One gesture, one meaning |

No loops, bounce, parallax on text, or counting-up numbers. A refusal gets no yellow and no animation. With `prefers-reduced-motion`, everything appears in its final state.

## Teaser, 27 seconds

**Concept: "Show me."** A close-cropped recording of the real product on the labelled sample documents, with hard cuts. The only colour is the proof. Then we ask something the document can't answer, and the product says no: that refusal is the memorable moment. No voiceover, stock footage or invented scores. If a wait is trimmed, cut visibly. Sound: key taps, one soft marker stroke, silence on the refusal.

| Time | Shot | Words on screen |
|---|---|---|
| 0–3 s | White page. A cursor types a question | none |
| 3–7 s | The answer appears; the camera moves to the passage; yellow wipes over the exact words | "Every answer, with its proof." |
| 7–12 s | A question the document can't answer. The refusal. Hold for two seconds | "Or an honest no." |
| 12–17 s | Settings pop-up: reranking off, Save, ask again. The step list no longer has reranking | "Every switch really changes the search." |
| 17–21 s | Evals page after a real test run, wrong ones first | "Every number is really measured." |
| 21–24 s | Connect: Prompt, API, MCP, one cut each | "Free and open source." |
| 24–27 s | White. The P, then the block wipes in, then the name | "Praman" and the site address |
