// The Spell Chamber: cast spells. The latest recognized spell is shown over
// the view as a sigil whose size, glow and color follow how confident the
// classifier was; ignored gestures and discarded motions only add to a
// count.

import { useEffect, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Candle } from "../icons.js";
import { EffectLayer } from "../effects.js";
import { LiveView } from "../live.js";
import { Strictness, TrailLayer } from "./practice.js";
import { resultLook } from "../look.js";
import { Sigil } from "../sigil.js";

const FULL_SIZE = 120;

export function LatestSpell({ result, spell }) {
  if (!result) {
    return html`<p class="muted latest-empty">Cast a spell...</p>`;
  }
  const look = resultLook(result.position);
  return html`<div class="latest" key=${result.id} aria-live="polite"
    style=${`--glow:${look.color}`}>
    <div class="latest-sigil"
      style=${`transform:scale(${look.scale});opacity:${look.glow}`}>
      <${Sigil} points=${spell?.points} color=${look.color}
        size=${FULL_SIZE} glow=${look.glow} />
    </div>
    <strong class="latest-name" style=${`color:${look.color}`}>
      ${result.name}</strong>
    <span class="latest-confidence">
      ${Math.round(result.confidence * 100)}%</span>
  </div>`;
}

export function History({ history, spells }) {
  return html`<ul class="history">
    ${history.map((item) => {
      const spell = spells.find((s) => s.id === item.label);
      const look = resultLook(item.position);
      return html`<li key=${item.id}>
        <${Sigil} points=${spell?.points} color=${look.color} size=${34}
          glow=${look.glow} />
        <span>${item.name}</span>
        <span class="muted">${Math.round(item.confidence * 100)}%</span>
      </li>`;
    })}
  </ul>`;
}

export function Chamber({ state, store, notify }) {
  const [spells, setSpells] = useState([]);
  const [mask, setMask] = useState(false);
  // Remembered between visits; on unless the wizard turned it off.
  const [showPath, setShowPath] = useState(
    () => localStorage.getItem("showPath") !== "false",
  );
  useEffect(() => {
    localStorage.setItem("showPath", String(showPath));
  }, [showPath]);
  const paused = state.journey.paused;

  useEffect(() => {
    api.get("/api/spells").then(setSpells).catch((e) => notify(e.message));
  }, [state.model.id]);

  async function toggle() {
    try {
      await api.post(paused ? "/api/run/resume" : "/api/run/pause");
    } catch (error) {
      notify(error.message);
    }
  }

  async function preview(label) {
    try {
      await api.post(`/api/actions/${encodeURIComponent(label)}/preview`);
    } catch (error) {
      notify(error.message);
    }
  }

  useEffect(() => {
    const onKey = (event) => {
      if (event.target.tagName === "INPUT") return;
      if (event.key === "p" || event.key === "P") toggle();
      if (event.key === "m" || event.key === "M") setMask((m) => !m);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [paused]);

  const latest = state.latestResult;
  const spell = latest && spells.find((s) => s.id === latest.label);
  const fps = state.fps == null ? "-" : state.fps.toFixed(0);
  const time = latest ? `${latest.timeMs.toFixed(1)} ms` : "-";
  return html`<section class="scroll">
    <h1 class="stage-title"><${Candle} size=${48} /> The Spell Chamber</h1>
    <div class="attune">
      <div class="view-column">
        <${LiveView} view=${mask ? "mask" : "camera"}>
          ${showPath && html`<${TrailLayer} store=${store} />`}
          <${EffectLayer} store=${store} />
          <div class="latest-layer"><${LatestSpell} result=${latest}
            spell=${spell} /></div>
        <//>
        <p class="muted stats">${fps} frames a second - recognized in
          ${time} - ${state.ignoredCount} gestures ignored</p>
      </div>
      <div class="side-column">
        <${Strictness} state=${state} notify=${notify} />
        <p><button class="button" onClick=${toggle}>
          ${paused ? "Resume casting" : "Pause casting"}</button>
          <span class="muted"> (P)</span>
          <button class="button quiet" aria-pressed=${mask}
            onClick=${() => setMask(!mask)}>${mask ? "Camera" : "Mask"}</button>
        </p>
        <label class="option">
          <input type="checkbox" checked=${showPath}
            onChange=${(event) => setShowPath(event.target.checked)} />
          Show the path of the wand
        </label>
        <h2>Try a spell's magic</h2>
        <div class="preview-row">
          ${spells.map(
            (s) => html`<button class="button quiet" key=${s.id}
              onClick=${() => preview(s.id)}>${s.name}</button>`,
          )}
        </div>
        <h2>Recent spells</h2>
        ${state.history.length === 0 &&
        html`<p class="muted">Nothing cast yet.</p>`}
        <${History} history=${state.history} spells=${spells} />
      </div>
    </div>
  </section>`;
}
