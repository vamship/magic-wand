// The Attunement: color calibration told as finding the wand's color. Pose
// during the countdown, tap or drag over the frosted tiles that show the
// wand (five tiles, then the page goes on by itself), then click on the
// picture (the wand is green, other regions red) until the meter is full.

import { useEffect, useRef, useState } from "preact/hooks";

import { api } from "../api.js";
import {
  coversTile,
  gridFor,
  tileAt,
  tileColors,
  tileRect,
} from "../frost.js";
import { html } from "../html.js";
import { Star } from "../icons.js";
import { LiveView } from "../live.js";
import { playSound } from "../sound.js";

export const PARTS = [
  { key: "foundPart", name: "Found", hint: "the color of your wand" },
  { key: "alonePart", name: "Alone", hint: "nothing else shines like it" },
];

const DEFAULT_TILE = 0.04;

// Fractions of the picture, from 0 to 1, for a point in the picture's box.
export function clickPoint(box, x, y) {
  const fraction = (value, start, size) =>
    Math.min(1, Math.max(0, (value - start) / size));
  return {
    x: fraction(x, box.left, box.width),
    y: fraction(y, box.top, box.height),
  };
}

export function secondsLeft(endsAt, now) {
  return Math.max(0, Math.ceil(endsAt - now));
}

function Countdown({ endsAt }) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() / 1000), 100);
    return () => clearInterval(timer);
  }, []);
  return html`<div class="countdown" aria-live="polite">
    ${endsAt ? secondsLeft(endsAt, now) : ""}
  </div>`;
}

function Meter({ attunement }) {
  return html`<div class="meter-block">
    <div class="meter" role="meter" aria-valuemin="0" aria-valuemax="1"
      aria-valuenow=${attunement.meter} aria-label="Attunement">
      <div class="fill" style=${`width:${attunement.meter * 100}%`}></div>
    </div>
    <ul class="parts">
      ${PARTS.map(
        (part) => html`<li class=${attunement[part.key] >= 1 ? "full" : ""}>
          <${Star} size=${22} />
          <span><strong>${part.name}</strong>${" "}
            <span class="muted">${part.hint}</span></span>
          <span class="share">${Math.round(attunement[part.key] * 100)}%</span>
        </li>`,
      )}
    </ul>
  </div>`;
}

// Loads the still picture and gives its pixels.
function useStill(revision, enabled) {
  const [still, setStill] = useState(null);
  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    const image = new Image();
    image.onload = () => {
      if (cancelled) return;
      const canvas = document.createElement("canvas");
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const context = canvas.getContext("2d", { willReadFrequently: true });
      context.drawImage(image, 0, 0);
      setStill({
        width: canvas.width,
        height: canvas.height,
        data: context.getImageData(0, 0, canvas.width, canvas.height).data,
      });
    };
    image.src = `/api/attunement/frame?rev=${revision}`;
    return () => {
      cancelled = true;
    };
  }, [enabled]);
  return still;
}

function drawFrost(canvas, still, grid, hints, picks) {
  const { width, height } = still;
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  const colors = tileColors(still.data, width, height, grid.columns, grid.rows);
  const lit = new Set(hints.map(([column, row]) => `${column},${row}`));
  const tw = width / grid.columns;
  const th = height / grid.rows;
  for (let row = 0; row < grid.rows; row++) {
    for (let column = 0; column < grid.columns; column++) {
      const [r, g, b] = colors[row * grid.columns + column];
      const frost = (value) => value * 0.85 + 36; // lighter, like glass
      context.fillStyle = `rgb(${frost(r)}, ${frost(g)}, ${frost(b)})`;
      context.fillRect(column * tw, row * th, tw, th);
      if (lit.has(`${column},${row}`)) {
        context.fillStyle = "rgba(255, 224, 138, 0.28)";
        context.fillRect(column * tw, row * th, tw, th);
      }
      if (picks.some((rect) => coversTile(rect, grid.columns, grid.rows,
          { column, row }))) {
        context.strokeStyle = "#ffe08a";
        context.lineWidth = 3;
        context.strokeRect(column * tw + 2, row * th + 2, tw - 4, th - 4);
      }
    }
  }
  context.strokeStyle = "rgba(241, 228, 195, 0.55)";
  context.lineWidth = 1;
  context.beginPath();
  for (let column = 0; column <= grid.columns; column++) {
    context.moveTo(column * tw, 0);
    context.lineTo(column * tw, height);
  }
  for (let row = 0; row <= grid.rows; row++) {
    context.moveTo(0, row * th);
    context.lineTo(width, row * th);
  }
  context.stroke();
}

function Frost({ attunement, notify, onSpark }) {
  const canvas = useRef(null);
  const [tile, setTile] = useState(DEFAULT_TILE);
  const [hints, setHints] = useState({ columns: 0, rows: 0, tiles: [] });
  const [picks, setPicks] = useState([]);
  const stroke = useRef(null);
  const still = useStill(attunement.maskRevision, true);

  useEffect(() => {
    api
      .get(`/api/attunement/hints?tile=${tile}`)
      .then(setHints)
      .catch(() => setHints({ columns: 0, rows: 0, tiles: [] }));
  }, [tile, attunement.maskRevision]);

  const grid = still ? gridFor(tile, still.width, still.height) : null;
  useEffect(() => {
    if (!still || !canvas.current) return;
    const used = hints.columns ? hints : grid;
    drawFrost(canvas.current, still, used, hints.tiles, picks);
  }, [still, tile, hints, picks]);

  function tileUnder(event) {
    const box = canvas.current.getBoundingClientRect();
    const point = clickPoint(box, event.clientX, event.clientY);
    const used = hints.columns ? hints : grid;
    return tileAt(used.columns, used.rows, point.x, point.y);
  }

  function touch(event) {
    const found = tileUnder(event);
    if (!found) return;
    const key = `${found.column},${found.row}`;
    if (!stroke.current.has(key)) {
      stroke.current.set(key, found);
      onSpark(event, "include");
      const used = hints.columns ? hints : grid;
      setPicks((list) => [...list, tileRect(used.columns, used.rows, found)]);
    }
  }

  async function finish() {
    const used = hints.columns ? hints : grid;
    const tiles = [...stroke.current.values()].map((t) =>
      tileRect(used.columns, used.rows, t),
    );
    stroke.current = null;
    if (tiles.length === 0) return;
    try {
      await api.post("/api/attunement/picks", { tiles });
    } catch (error) {
      notify(error.message);
    }
  }

  return html`<div>
    <div class="live frozen">
      <canvas ref=${canvas} class="frost" style="touch-action:none"
        aria-label="The frosted picture. Tap the tiles that show your wand."
        onPointerDown=${(event) => {
          event.currentTarget.setPointerCapture(event.pointerId);
          stroke.current = new Map();
          touch(event);
        }}
        onPointerMove=${(event) => stroke.current && touch(event)}
        onPointerUp=${finish}
        onPointerCancel=${finish}></canvas>
    </div>
    <label class="frost-slider">Frost
      <input type="range" min="0.02" max="0.1" step="0.01" value=${tile}
        aria-label="Frost: the size of the tiles"
        onInput=${(event) => setTile(Number(event.target.value))} />
    </label>
  </div>`;
}

function Tuned({ attunement, notify, onSpark }) {
  const image = useRef(null);
  const finished = attunement.phase === "done";

  // The server decides whether a click adds to the wand (anywhere, or on a
  // green region) or drops a region (on a red one).
  async function click(event) {
    if (finished) return;
    const box = image.current.getBoundingClientRect();
    const point = clickPoint(box, event.clientX, event.clientY);
    onSpark(event, "include");
    try {
      await api.post("/api/attunement/clicks", { ...point, kind: "auto" });
    } catch (error) {
      notify(error.message);
    }
  }

  return html`<div class="live frozen">
    <img ref=${image}
      src=${`/api/attunement/mask?rev=${attunement.maskRevision}`}
      alt="The still picture. Your wand is green, other things red."
      onClick=${click} />
  </div>`;
}

export function Attunement({ state, notify }) {
  const attunement = state.attunement;
  const [sparks, setSparks] = useState([]);
  const [frosted, setFrosted] = useState(true);
  const host = useRef(null);
  const idle = attunement.phase === "idle";

  useEffect(() => {
    if (idle) api.post("/api/attunement/pose").catch((e) => notify(e.message));
  }, [idle]);
  useEffect(() => {
    setFrosted(attunement.phase === "find");
  }, [attunement.phase === "find"]);

  function onSpark(event, kind) {
    const box = host.current.getBoundingClientRect();
    const spark = {
      id: Date.now() + Math.random(),
      kind,
      x: event.clientX - box.left,
      y: event.clientY - box.top,
    };
    setSparks((list) => [...list, spark]);
    setTimeout(() => setSparks((list) => list.filter((s) => s !== spark)), 800);
    playSound("spark");
  }

  async function pose() {
    try {
      await api.post("/api/attunement/pose");
    } catch (error) {
      notify(error.message);
    }
  }

  async function onward() {
    try {
      await api.post("/api/journey/advance");
      notify(null);
    } catch (error) {
      notify(error.message);
    }
  }

  const working = ["find", "tune", "done"].includes(attunement.phase);
  const showFrost = attunement.phase === "find" || (working && frosted);
  return html`<section class="scroll">
    <h1 class="stage-title"><${Star} size=${48} /> The Attunement</h1>
    <div class="attune">
      <div class="view-column spark-host" ref=${host}>
        ${working
          ? showFrost
            ? html`<${Frost} attunement=${attunement} notify=${notify}
                onSpark=${onSpark} />`
            : html`<${Tuned} attunement=${attunement} notify=${notify}
                onSpark=${onSpark} />`
          : html`<${LiveView}>
              ${attunement.phase === "pose" &&
              html`<${Countdown} endsAt=${attunement.countdownEndsAt} />`}
            <//>`}
        ${sparks.map(
          (s) => html`<span class=${"spark " + s.kind}
            style=${`left:${s.x}px;top:${s.y}px`}></span>`,
        )}
      </div>
      <div class="side-column">
        <p class="guidance" aria-live="polite">${attunement.guidance}</p>
        <${Meter} attunement=${attunement} />
        <p>
          ${attunement.phase === "tune" &&
          html`<button class="button quiet"
            onClick=${() => setFrosted(!frosted)}>
            ${frosted ? "Back to the picture" : "Pick more tiles"}</button>`}
          <button class="button quiet" onClick=${pose}>Pose again</button>
          <button class="button" disabled=${attunement.phase !== "done"}
            onClick=${onward}>Continue</button>
        </p>
      </div>
    </div>
  </section>`;
}
