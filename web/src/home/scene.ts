import {
  BoxGeometry,
  BufferGeometry,
  CanvasTexture,
  Color,
  DoubleSide,
  Group,
  InstancedMesh,
  LineBasicMaterial,
  LineSegments,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  PerspectiveCamera,
  PlaneGeometry,
  Quaternion,
  Scene,
  SRGBColorSpace,
  Vector3,
  WebGLRenderer,
} from "three";
import type { Recording } from "../api";

/** The sample's passages as cards in a catalogue. Every movement comes from a recorded real run:
 * a card's height is its place in the list, and the card that comes out holds the proof. */

const CARD = { width: 1.5, height: 1, depth: 0.012 };
const DRAWERS = 4;
const GAP = 0.17;
const COLUMN = 1.72;
const [LOW, HIGH] = [new Color("#e9e9ec"), new Color("#ffffff")];

export type Moment = "search" | "compare" | "read" | "end";
type Stage = { moment: Moment; at: number };
type Card = { x: number; z: number; y: number; from: number; to: number; start: number };

export class Catalogue {
  private readonly renderer: WebGLRenderer;
  private readonly scene = new Scene();
  private readonly camera = new PerspectiveCamera(26, 1, 0.1, 60);
  private readonly mesh: InstancedMesh;
  private readonly cards: Card[];
  private readonly proof: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly paper = new PassagePaper();
  private readonly pointer = { x: 0, y: 0, wantedX: 0, wantedY: 0 };
  private readonly cleanUp: (() => void)[] = [];
  private stages: Stage[] = [];
  private recording?: Recording;
  private started = 0;
  private frame = 0;
  private visible = true;
  private narrow = false;

  constructor(
    private readonly box: HTMLElement,
    count: number,
    private readonly still: boolean,
    private readonly tell: (moment: Moment) => void,
  ) {
    this.renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.domElement.setAttribute("aria-hidden", "true");
    box.append(this.renderer.domElement);

    const deep = Math.ceil(count / DRAWERS);
    this.cards = Array.from({ length: count }, (_, i) => ({
      x: (Math.floor(i / deep) - (DRAWERS - 1) / 2) * COLUMN,
      z: ((deep - 1) / 2 - (i % deep)) * GAP,
      ...{ y: 0, from: 0, to: 0, start: 0 },
    }));
    const front = new MeshBasicMaterial({ map: cardFace() });
    const side = new MeshBasicMaterial({ color: "#d2d2d7" });
    this.mesh = new InstancedMesh(
      new BoxGeometry(CARD.width, CARD.height, CARD.depth),
      [side, side, side, side, front, front],
      count,
    );
    this.mesh.frustumCulled = false;
    this.proof = new Mesh(
      new PlaneGeometry(CARD.width, CARD.height),
      new MeshBasicMaterial({ map: this.paper.texture, side: DoubleSide }),
    );
    this.proof.visible = false;
    this.scene.add(this.mesh, this.proof, drawers(deep, count));
    this.listen();
    this.resize();
  }

  play(recording: Recording): void {
    this.recording = recording;
    this.started = performance.now();
    this.stages = [
      { moment: "search", at: 350 },
      ...(recording.compared.length ? [{ moment: "compare" as const, at: 1750 }] : []),
      { moment: "read", at: recording.compared.length ? 3050 : 1900 },
      { moment: "end", at: recording.compared.length ? 4100 : 2950 },
    ];
    this.proof.visible = false;
    if (recording.proof) this.paper.write(recording.proof);
    this.move(() => 0, 0);
    if (this.still) {
      for (const { moment } of this.stages) this.enter(moment);
      for (const card of this.cards) card.y = card.from = card.to;
      this.stages = [];
      this.started = -1e9;
    }
    this.wake();
  }

  dispose(): void {
    cancelAnimationFrame(this.frame);
    for (const undo of this.cleanUp) undo();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }

  private listen(): void {
    const sized = new ResizeObserver(() => this.resize());
    sized.observe(this.box);
    const seen = new IntersectionObserver(([entry]) => {
      this.visible = entry.isIntersecting;
      if (this.visible) this.wake();
    });
    seen.observe(this.box);
    const moved = (event: PointerEvent) => {
      this.pointer.wantedX = event.clientX / innerWidth - 0.5;
      this.pointer.wantedY = event.clientY / innerHeight - 0.5;
      this.wake();
    };
    if (!this.still) addEventListener("pointermove", moved, { passive: true });
    this.cleanUp.push(
      () => sized.disconnect(),
      () => seen.disconnect(),
      () => removeEventListener("pointermove", moved),
    );
  }

  private resize(): void {
    const { clientWidth: width, clientHeight: height } = this.box;
    if (!width || !height) return;
    this.narrow = width < 700;
    this.renderer.setSize(width, height);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.wake();
  }

  /** Draws only while something moves, and never out of sight. */
  private wake(): void {
    if (!this.frame && this.visible) this.frame = requestAnimationFrame(this.draw);
  }

  private readonly draw = (now: number): void => {
    this.frame = 0;
    const since = now - this.started;
    while (this.stages.length && since >= this.stages[0].at) this.enter(this.stages.shift()!.moment);
    const cardsMove = this.drawCards(now);
    const proofMoves = this.drawProof(since);
    const cameraMoves = this.drawCamera();
    this.renderer.render(this.scene, this.camera);
    if (this.stages.length || cardsMove || proofMoves || cameraMoves) this.wake();
  };

  private enter(moment: Moment): void {
    const { found, compared, read, proof } = this.recording!;
    if (moment === "search") this.rise(found, 0.62, 9);
    if (moment === "compare") this.rise(compared, 0.74, 14);
    if (moment === "read") this.move((i) => (read.includes(i) ? 0.86 : 0), 30, read);
    if (moment === "end") {
      this.move((i) => (proof ? (read.includes(i) ? 0.3 : 0) : 0), 0);
      this.proof.visible = proof !== null;
    }
    this.tell(moment);
  }

  /** The first place stands highest. */
  private rise(ranking: number[], top: number, delay: number): void {
    const place = new Map(ranking.map((card, rank) => [card, rank]));
    this.move(
      (i) => {
        const rank = place.get(i);
        return rank === undefined ? 0 : 0.05 + top * (1 - rank / ranking.length) ** 1.8;
      },
      delay,
      ranking,
    );
  }

  private move(height: (card: number) => number, delay: number, order: number[] = []): void {
    const now = performance.now();
    const place = new Map(order.map((card, rank) => [card, rank]));
    for (const [i, card] of this.cards.entries()) {
      card.from = card.y;
      card.to = height(i);
      card.start = now + (place.get(i) ?? 0) * delay;
    }
  }

  private drawCards(now: number): boolean {
    const matrix = new Matrix4();
    const color = new Color();
    const out = this.proof.visible ? this.recording?.proof?.position : undefined;
    let moving = false;
    for (const [i, card] of this.cards.entries()) {
      const t = Math.min(1, Math.max(0, (now - card.start) / 650));
      card.y = card.from + (card.to - card.from) * settle(t);
      moving ||= t < 1;
      if (i === out) matrix.makeScale(0, 0, 0);
      else matrix.makeTranslation(card.x, card.y, card.z);
      this.mesh.setMatrixAt(i, matrix);
      this.mesh.setColorAt(i, color.lerpColors(LOW, HIGH, Math.min(1, card.y / 0.35)));
    }
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.instanceColor!.needsUpdate = true;
    return moving;
  }

  /** The card with the proof leaves the drawer, turns to the reader, and gets its mark. */
  private drawProof(since: number): boolean {
    const proof = this.recording?.proof;
    if (!this.proof.visible || !proof) return false;
    const start = this.recording!.compared.length ? 4100 : 2950;
    const t = this.still ? 1 : Math.min(1, (since - start) / 1100);
    const eased = smooth(t);
    const home = this.cards[proof.position];
    const near = new Vector3(0, 0.02, -5.4).applyMatrix4(this.camera.matrixWorld);
    const from = new Vector3(home.x, 0.86, home.z);
    this.proof.position.lerpVectors(from, near, eased);
    this.proof.position.y += Math.sin(eased * Math.PI) * 0.55;
    this.proof.quaternion.slerpQuaternions(new Quaternion(), this.camera.quaternion, eased);
    this.proof.scale.setScalar(1 + eased * (this.narrow ? 0.05 : 0.85));
    const marked = this.still ? 1 : Math.min(1, Math.max(0, (since - start - 1050) / 550));
    this.paper.mark(smooth(marked));
    return marked < 1;
  }

  private drawCamera(): boolean {
    const { pointer } = this;
    pointer.x += (pointer.wantedX - pointer.x) * 0.06;
    pointer.y += (pointer.wantedY - pointer.y) * 0.06;
    const far = this.narrow ? 15.5 : 9.4;
    this.camera.position.set(-2.4 + pointer.x * 1.4, far * 0.42 - pointer.y * 0.7, far);
    this.camera.lookAt(0, 0.08, 0);
    this.camera.updateMatrixWorld();
    return Math.abs(pointer.wantedX - pointer.x) + Math.abs(pointer.wantedY - pointer.y) > 0.002;
  }
}

/** Overshoots a little and settles, like a card pulled up by hand. */
const settle = (t: number) => 1 + 1.9 * (t - 1) ** 3 + 0.9 * (t - 1) ** 2;
const smooth = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);

function drawers(deep: number, count: number): Group {
  const group = new Group();
  const [w, back, front] = [COLUMN / 2 - 0.04, (-deep / 2 - 1) * GAP, (deep / 2 + 0.6) * GAP];
  const [bottom, rim] = [-CARD.height / 2 - 0.03, 0.2];
  const ink = new LineBasicMaterial({ color: "#b9b9c0" });
  for (let i = 0; i < DRAWERS; i++) {
    const x = (i - (DRAWERS - 1) / 2) * COLUMN;
    const corners = [
      [x - w, front],
      [x + w, front],
      [x + w, back],
      [x - w, back],
    ];
    const points = corners.flatMap(([cx, cz], n) => {
      const [nx, nz] = corners[(n + 1) % 4];
      return [new Vector3(cx, rim, cz), new Vector3(nx, rim, nz), new Vector3(cx, rim, cz), new Vector3(cx, bottom, cz)];
    });
    group.add(new LineSegments(new BufferGeometry().setFromPoints(points), ink));
    const last = Math.min(count, (i + 1) * deep);
    const face = new Mesh(
      new PlaneGeometry(w * 2, rim - bottom),
      new MeshBasicMaterial({ map: label(`${i * deep + 1}–${last}`, (w * 2) / (rim - bottom)) }),
    );
    face.position.set(x, (rim + bottom) / 2, front);
    group.add(face);
  }
  return group;
}

function canvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const element = document.createElement("canvas");
  [element.width, element.height] = [width, height];
  return [element, element.getContext("2d")!];
}

function texture(element: HTMLCanvasElement): CanvasTexture {
  const made = new CanvasTexture(element);
  made.colorSpace = SRGBColorSpace;
  made.anisotropy = 8;
  return made;
}

function label(text: string, shape: number): CanvasTexture {
  const [element, pen] = canvas(Math.round(400 * shape), 400);
  const { width } = element;
  pen.fillStyle = "#ffffff";
  pen.fillRect(0, 0, width, 400);
  pen.strokeStyle = "#b9b9c0";
  pen.lineWidth = 5;
  pen.strokeRect(2, 2, width - 4, 396);
  pen.strokeRect(width / 2 - 130, 130, 260, 92);
  pen.fillStyle = "#0c0c0d";
  pen.font = "500 46px 'IBM Plex Mono', monospace";
  pen.textAlign = "center";
  pen.fillText(text, width / 2, 193);
  pen.beginPath();
  pen.arc(width / 2, 290, 17, 0, 7);
  pen.stroke();
  return texture(element);
}

function cardFace(): CanvasTexture {
  const [element, pen] = canvas(384, 256);
  pen.fillStyle = "#ffffff";
  pen.fillRect(0, 0, 384, 256);
  pen.strokeStyle = "#a9a9b2";
  pen.lineWidth = 4;
  pen.strokeRect(1, 1, 382, 254);
  pen.fillStyle = "#c9c9d0";
  for (const [i, width] of [310, 330, 290, 322, 300, 334, 180].entries()) pen.fillRect(26, 34 + i * 29, width, 6);
  return texture(element);
}

/** The card with the proof shows its real text. */
class PassagePaper {
  readonly texture: CanvasTexture;
  private readonly pen: CanvasRenderingContext2D;
  private words: { text: string; x: number; y: number; width: number; proof: boolean }[] = [];
  private size = 40;
  private marked = -1;

  constructor() {
    const [element, pen] = canvas(1536, 1024);
    this.pen = pen;
    this.texture = texture(element);
  }

  write({ before, answer, after }: NonNullable<Recording["proof"]>): void {
    this.size = 52;
    do this.size -= 2;
    while (!this.fits(before, answer, after) && this.size > 24);
    this.marked = -1;
    this.mark(0);
  }

  private fits(before: string, answer: string, after: string): boolean {
    const { pen, size } = this;
    pen.font = `${size}px 'Geist Variable', system-ui, sans-serif`;
    const line = size * 1.5;
    let [x, y] = [96, 110];
    this.words = [];
    for (const [part, proof] of [
      [before, false],
      [answer, true],
      [after, false],
    ] as const) {
      for (const text of part.match(/\n|\S+[^\S\n]*|[^\S\n]+/g) ?? []) {
        const width = pen.measureText(text).width;
        if (text === "\n" || x + pen.measureText(text.trimEnd()).width > 1440) [x, y] = [96, y + line];
        if (text === "\n") continue;
        this.words.push({ text, x, y, width, proof });
        x += width;
      }
    }
    return y < 1024 - line * 0.8;
  }

  /** How much of the proof is marked, from 0 to 1. */
  mark(share: number): void {
    if (share === this.marked) return;
    this.marked = share;
    const { pen, size } = this;
    pen.fillStyle = "#ffffff";
    pen.fillRect(0, 0, 1536, 1024);
    pen.strokeStyle = "#0c0c0d";
    pen.lineWidth = 5;
    pen.strokeRect(2, 2, 1532, 1020);
    const proof = this.words.filter((word) => word.proof);
    let left = proof.reduce((sum, word) => sum + word.width, 0) * share;
    pen.fillStyle = "#ffe14d";
    for (const word of proof) {
      const width = pen.measureText(word === proof.at(-1) ? word.text.trimEnd() : word.text).width;
      pen.fillRect(word.x - 5, word.y - size * 0.95, Math.max(0, Math.min(left, width + 10)), size * 1.3);
      left -= word.width;
    }
    for (const word of this.words) {
      pen.fillStyle = word.proof ? "#0c0c0d" : "#4a4a52";
      pen.fillText(word.text, word.x, word.y);
    }
    this.texture.needsUpdate = true;
  }
}
