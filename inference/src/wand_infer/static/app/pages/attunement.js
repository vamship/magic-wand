// The Attunement: color calibration told as a game. Pose with the wand
// during a countdown, click on the ball in the frozen frame, then wave the
// wand until the meter is full.

import { useEffect, useRef, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Star } from "../icons.js";
import { LiveView } from "../live.js";
import { playSound } from "../sound.js";

export const PARTS = [
  { key: "clicksPart", name: "Pointing", hint: "five clicks on the ball" },
  { key: "cleanPart", name: "Clarity", hint: "nothing else shines like it" },
  { key: "steadyPart", name: "Bond", hint: "held in view for two seconds" },
];

// Fractions of the picture, from 0 to 1, for a click at (x, y) in the
// picture's box.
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

export function Attunement({ state, notify }) {
  const attunement = state.attunement;
  const [sparks, setSparks] = useState([]);
  const image = useRef(null);
  const idle = attunement.phase === "idle";

  useEffect(() => {
    if (idle) api.post("/api/attunement/pose").catch((e) => notify(e.message));
  }, [idle]);

  async function pose() {
    try {
      await api.post("/api/attunement/pose");
    } catch (error) {
      notify(error.message);
    }
  }

  async function click(event) {
    const box = image.current.getBoundingClientRect();
    const point = clickPoint(box, event.clientX, event.clientY);
    const spark = { id: Date.now(), x: point.x, y: point.y };
    setSparks((list) => [...list, spark]);
    setTimeout(() => setSparks((list) => list.filter((s) => s !== spark)), 800);
    playSound("spark");
    try {
      await api.post("/api/attunement/clicks", point);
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

  const revision = attunement.maskRevision;
  const picture =
    attunement.clicks > 0 ? "/api/attunement/mask" : "/api/attunement/frame";
  return html`<section class="scroll">
    <h1 class="stage-title"><${Star} size=${48} /> The Attunement</h1>
    <div class="attune">
      <div class="view-column">
        ${attunement.phase === "clicking"
          ? html`<div class="live frozen">
              <img ref=${image} src=${`${picture}?rev=${revision}`}
                alt="The frozen view. Click on the ball of your wand."
                onClick=${click} />
              ${sparks.map(
                (s) => html`<span class="spark"
                  style=${`left:${s.x * 100}%;top:${s.y * 100}%`}></span>`,
              )}
            </div>`
          : html`<${LiveView}>
              ${attunement.phase === "pose" &&
              html`<${Countdown} endsAt=${attunement.countdownEndsAt} />`}
            <//>`}
      </div>
      <div class="side-column">
        <p class="guidance" aria-live="polite">${attunement.guidance}</p>
        <${Meter} attunement=${attunement} />
        <p>
          <button class="button quiet" onClick=${pose}>Pose again</button>
          <button class="button" disabled=${attunement.phase !== "done"}
            onClick=${onward}>Continue</button>
        </p>
      </div>
    </div>
  </section>`;
}
