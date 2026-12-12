// The Gate: choose a camera and a model, or a returning wizard's profile,
// and begin. The configured defaults are preselected.

import { useEffect, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Key, Owl } from "../icons.js";
import { LiveView } from "../live.js";

export function modelLabel(model) {
  const kind = model.mock ? "Mock model (practice spells)" : model.id;
  const accuracy =
    model.accuracy == null ? "" : `, ${(model.accuracy * 100).toFixed(0)}%`;
  return `${kind}${accuracy}`;
}

export function beginBody(choice) {
  const body = { camera: choice.camera, model: choice.model };
  if (choice.profile) body.profile = choice.profile;
  return body;
}

// The chosen camera, live. The server opens it when it is chosen and keeps
// it open through the journey, so this is the same view the journey shows.
function CameraView({ camera, round, notify }) {
  const [shown, setShown] = useState({ camera: null, error: null });
  useEffect(() => {
    let cancelled = false;
    setShown({ camera: null, error: null });
    api
      .post("/api/camera/show", { camera })
      .then(() => !cancelled && setShown({ camera, error: null }))
      .catch((error) => !cancelled && setShown({ camera: null, error }));
    return () => {
      cancelled = true;
    };
  }, [camera, round]);
  if (shown.error) {
    return html`<p class="warning camera-none">No picture:
      ${shown.error.message}</p>`;
  }
  if (shown.camera !== camera) {
    return html`<span class="muted camera-none">Looking...</span>`;
  }
  return html`<${LiveView} className="camera-preview" />`;
}

export function Gate({ state, notify }) {
  const [lists, setLists] = useState(null);
  const [choice, setChoice] = useState({});
  const [busy, setBusy] = useState(false);
  const [round, setRound] = useState(0);

  useEffect(() => {
    Promise.all([
      api.get("/api/cameras"),
      api.get("/api/models"),
      api.get("/api/profiles"),
      api.get("/api/defaults"),
    ])
      .then(([cameras, models, profiles, defaults]) => {
        setLists({ cameras, models, profiles });
        // Back at the Gate with the journey under way: its choices stand.
        const chosen = state.journey.active ? state.selection : defaults;
        setChoice({
          camera: chosen.camera ?? cameras[0]?.index ?? 0,
          model: chosen.model ?? "mock",
          profile: chosen.profile ?? null,
        });
      })
      .catch((error) => notify(error.message));
  }, []);

  async function look() {
    try {
      const cameras = await api.get("/api/cameras?refresh=true");
      setLists({ ...lists, cameras });
      setRound(round + 1);
    } catch (error) {
      notify(error.message);
    }
  }

  async function begin() {
    setBusy(true);
    try {
      // Coming back to the Gate with the journey under way: begin again.
      if (state.journey.active) await api.post("/api/journey/end");
      await api.post("/api/journey/begin", beginBody(choice));
      notify(null);
    } catch (error) {
      notify(error.message);
    } finally {
      setBusy(false);
    }
  }

  if (!lists) return html`<section class="scroll"><p>Opening the
    gate...</p></section>`;
  const { cameras, models, profiles } = lists;
  const usable = models.find((m) => m.id === choice.model)?.usable;
  const failure = state.journey.failure;
  return html`<section class="scroll gate">
    <h1 class="stage-title"><${Key} size=${48} /> The Gate</h1>
    <p class="muted" style="text-align:center">
      Welcome, young wizard. Show me your wand, and I shall let you in.
    </p>
    ${failure && html`<p class="notice" role="alert">The gate stays shut:
      ${failure}</p>`}
    ${state.warnings.map(
      (warning) => html`<p class="warning">${warning}</p>`,
    )}
    <div class="columns">
      <fieldset>
        <legend>The Seeing Glass (camera)</legend>
        ${cameras.length === 0 &&
        html`<p class="muted">No seeing glass found.</p>`}
        ${cameras.map(
          (camera) => html`<label class="choice">
            <input type="radio" name="camera" checked=${choice.camera ===
            camera.index} onChange=${() =>
              setChoice({ ...choice, camera: camera.index })} />
            ${camera.name || "Camera " + camera.index}
          </label>`,
        )}
        ${choice.camera != null &&
        cameras.length > 0 &&
        html`<${CameraView} camera=${choice.camera} round=${round}
          notify=${notify} />`}
        ${state.journey.active &&
        html`<p class="muted">Choosing another seeing glass begins your
          journey afresh.</p>`}
        <button class="button quiet" onClick=${look}>Look again</button>
      </fieldset>
      <fieldset>
        <legend>Your spell book (model)</legend>
        ${models.map(
          (model) => html`<label
            class=${"choice" + (model.usable ? "" : " disabled")}
            title=${model.usable ? "" : model.reason}
          >
            <input type="radio" name="model" disabled=${!model.usable}
              checked=${choice.model === model.id} onChange=${() =>
                setChoice({ ...choice, model: model.id })} />
            ${modelLabel(model)}
            ${!model.usable &&
            html`<span class="warning"> - ${model.reason}</span>`}
          </label>`,
        )}
      </fieldset>
      <fieldset>
        <legend>Returning wizards</legend>
        <label class="choice">
          <input type="radio" name="profile" checked=${!choice.profile}
            onChange=${() => setChoice({ ...choice, profile: null })} />
          I am new here
        </label>
        ${profiles.map(
          (name) => html`<label class="choice">
            <input type="radio" name="profile"
              checked=${choice.profile === name} onChange=${() =>
                setChoice({ ...choice, profile: name })} />
            ${name}
          </label>`,
        )}
      </fieldset>
    </div>
    <p style="text-align:center">
      <button class="button" disabled=${busy || !usable} onClick=${begin}>
        ${choice.profile ? "Return to the Hall" : "Begin the induction"}
      </button>
    </p>
    <p class="muted" style="text-align:center"><${Owl} size=${28} />
      Your camera is used on this computer only.</p>
  </section>`;
}
