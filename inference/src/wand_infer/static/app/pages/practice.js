// The Practice Hall: draw freely and watch the trail, pick a spell to see
// its guide and how well the last attempt went, and set the strictness.
// Nothing here performs an action.

import { useEffect, useRef, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { KeepSettings } from "./wandshop.js";
import { Scroll } from "../icons.js";
import { LiveView } from "../live.js";
import { sigilPath } from "../look.js";
import { Sigil } from "../sigil.js";
import { drawTrail, emptyTrail, pruneTrail, updateTrail } from "../trail.js";

export function TrailLayer({ store }) {
  const canvas = useRef(null);
  useEffect(() => {
    let trail = emptyTrail();
    let last = null;
    let frame = 0;
    const loop = (time) => {
      const motion = store.get().motion;
      if (motion !== last) {
        last = motion;
        trail = updateTrail(trail, motion, time);
      }
      trail = pruneTrail(trail, time);
      const element = canvas.current;
      if (element) {
        const { clientWidth: w, clientHeight: h } = element;
        if (element.width !== w || element.height !== h) {
          element.width = w;
          element.height = h;
        }
        drawTrail(element.getContext("2d"), w, h, trail, time);
      }
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(frame);
  }, [store]);
  return html`<canvas class="layer" ref=${canvas} aria-hidden="true"></canvas>`;
}

function Guide({ points, color }) {
  if (!points) return null;
  return html`<svg class="guide" viewBox="0 0 100 100"
    preserveAspectRatio="xMidYMid meet" aria-hidden="true">
    <path d=${sigilPath(points)} fill="none" stroke=${color}
      stroke-width="2" stroke-dasharray="4 4" opacity="0.8" />
  </svg>`;
}

export function Strictness({ state, notify }) {
  const [value, setValue] = useState(state.strictness);
  useEffect(() => setValue(state.strictness), [state.strictness]);

  async function change(event) {
    const strictness = Number(event.target.value);
    setValue(strictness);
    try {
      await api.put("/api/strictness", { strictness });
    } catch (error) {
      notify(error.message);
    }
  }

  return html`<label class="strictness">
    <span>Lenient <input type="range" min="0" max="1" step="0.05"
      value=${value} onInput=${change} aria-label="Strictness" /> Strict</span>
    <span class="muted">A spell is cast at ${Math.round(state.threshold * 100)}%
      confidence or more.</span>
  </label>`;
}

export function Practice({ state, store, notify }) {
  const [spells, setSpells] = useState([]);
  // Asked for again when the model, or the number of its spells, changes.
  useEffect(() => {
    api
      .get("/api/spells")
      .then(setSpells)
      .catch((error) => notify(error.message));
  }, [state.model.id, state.model.labels.length]);

  const chosen = state.practice.chosen;
  const attempt = state.practice.attempt;
  const spell = spells.find((s) => s.id === chosen);

  async function choose(id) {
    try {
      const spell = id === chosen ? null : id;
      await api.put("/api/practice/spell", { spell });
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

  const name = (id) => spells.find((s) => s.id === id)?.name ?? id;
  return html`<section class="scroll">
    <h1 class="stage-title"><${Scroll} size=${48} /> The Practice Hall</h1>
    <div class="attune">
      <div class="view-column">
        <${LiveView}>
          ${spell && html`<${Guide} points=${spell.points}
            color=${spell.color ?? "#d4a94f"} />`}
          <${TrailLayer} store=${store} />
        <//>
        ${chosen && attempt && html`<p class="attempt" aria-live="polite">
          Your ${name(attempt.spell)}:
          ${Math.round(attempt.chosenConfidence * 100)}% sure.
          ${attempt.favored !== attempt.spell &&
          html` The wand leaned toward ${name(attempt.favored)}
            (${Math.round(attempt.favoredConfidence * 100)}%).`}
        </p>`}
      </div>
      <div class="side-column">
        <p class="muted">Draw freely, or choose a spell to follow its
          guide. No spell is cast here.</p>
        ${spells.length === 0 &&
        html`<p class="muted">No spells to show yet.</p>`}
        <ul class="spells">
          ${spells.map(
            (s) => html`<li><button
              class=${"spell" + (s.id === chosen ? " chosen" : "")}
              aria-pressed=${s.id === chosen} onClick=${() => choose(s.id)}>
              <${Sigil} points=${s.points} color=${s.color ?? "#d4a94f"}
                size=${44} glow=${s.id === chosen ? 1 : 0.4} />
              <span>${s.name}</span>
            </button></li>`,
          )}
        </ul>
        <${Strictness} state=${state} notify=${notify} />
        <p><${KeepSettings} state=${state} notify=${notify} /></p>
        <p>
          <button class="button quiet">Keep practicing</button>
          <button class="button" onClick=${onward}>
            Go to the Spell Chamber</button>
        </p>
      </div>
    </div>
  </section>`;
}
