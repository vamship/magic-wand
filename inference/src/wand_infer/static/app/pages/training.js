// The Training Ground: motion calibration told as following an orb. The
// orb rests (hold the tip on it), then travels along a line (follow it), then
// the wand is held in view (the bond). At the end the two readings are shown
// and a profile can be saved.

import { useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Orb } from "../icons.js";
import { LiveView } from "../live.js";
import { OrbLayer } from "../orb.js";
import { playSound } from "../sound.js";

const RADIUS = 52;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export function Ring({ progress, glow }) {
  return html`<svg class=${"ring" + (glow ? " glow" : "")} width="132"
    height="132" viewBox="0 0 132 132" role="img"
    aria-label=${`Progress ${Math.round(progress * 100)}%`}>
    <circle cx="66" cy="66" r=${RADIUS} class="ring-back" />
    <circle cx="66" cy="66" r=${RADIUS} class="ring-front"
      stroke-dasharray=${CIRCUMFERENCE}
      stroke-dashoffset=${CIRCUMFERENCE * (1 - progress)}
      transform="rotate(-90 66 66)" />
    <text x="66" y="74" text-anchor="middle">
      ${Math.round(progress * 100)}%
    </text>
  </svg>`;
}

export function percent(value) {
  return value == null ? "-" : `${Math.round(value * 100)}%`;
}

function SaveBox({ notify }) {
  const [name, setName] = useState("");
  const [result, setResult] = useState(null);

  async function save(event) {
    event.preventDefault();
    try {
      await api.put(`/api/profiles/${encodeURIComponent(name)}`);
      setResult({ ok: true, text: `Your profile "${name}" is kept.` });
      playSound("chime");
    } catch (error) {
      setResult({ ok: false, text: error.message });
    }
  }

  return html`<form class="save" onSubmit=${save}>
    <label>Keep your training as a profile:
      <input type="text" value=${name} placeholder="a name"
        onInput=${(e) => setName(e.target.value)} />
    </label>
    <button class="button quiet" disabled=${!name}>Save</button>
    ${result && html`<p class=${result.ok ? "" : "warning"} role="status">
      ${result.text}</p>`}
  </form>`;
}

export function TrainingGround({ state, store, notify }) {
  const training = state.training;
  const done = training.step === "done";
  const waiting = training.step === "idle";

  async function start() {
    try {
      await api.post("/api/training/start");
      notify(null);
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

  return html`<section class="scroll">
    <h1 class="stage-title"><${Orb} size=${48} /> The Training Ground</h1>
    <div class="attune">
      <div class="view-column">
        <${LiveView}><${OrbLayer} store=${store} /><//>
      </div>
      <div class="side-column">
        <${Ring} progress=${training.progress} glow=${training.onTarget} />
        <p class="guidance" aria-live="polite">
          ${waiting
            ? "Hold your wand up. When you are ready, begin."
            : training.message}
        </p>
        ${training.failed &&
        html`<p class="notice" role="alert">${training.message}</p>`}
        ${done &&
        html`<dl class="readings">
          <dt>Steadiness</dt><dd>${percent(training.steadiness)}</dd>
          <dt>Swiftness</dt><dd>${percent(training.swiftness)}</dd>
        </dl>
        <${SaveBox} notify=${notify} />`}
        <p>
          ${waiting &&
          html`<button class="button" onClick=${start}>Begin</button>`}
          ${training.failed &&
          html`<button class="button" onClick=${start}>Try again</button>`}
          ${done &&
          html`<button class="button quiet" onClick=${start}>Train
            again</button>`}
          <button class="button" disabled=${!done} onClick=${onward}>
            Continue</button>
        </p>
      </div>
    </div>
  </section>`;
}
