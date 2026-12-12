// The Wand Shop: a shelf of wands. Choosing one loads its saved calibration
// (if it has one) and offers the ways on: use it as it is, tune the color,
// tune the motion or tune both. A new wand can be registered.

import { useEffect, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Wand } from "../icons.js";

const COLORS = {
  pink: "#f06ba8",
  blue: "#3b82d6",
  orange: "#f28c28",
  yellow: "#f2d024",
  green: "#4caf50",
};

// Keeps the settings in force as the chosen wand's calibration.
export function KeepSettings({ state, notify }) {
  const [kept, setKept] = useState(false);
  if (!state.wand) return null;
  async function keep() {
    try {
      await api.put("/api/wand/settings");
      setKept(true);
      notify(null);
    } catch (error) {
      notify(error.message);
    }
  }
  return html`<button class="button quiet" onClick=${keep}>
    ${kept ? "Kept for this wand" : "Keep these settings for this wand"}
  </button>`;
}

function Registration({ onDone, notify }) {
  const [color, setColor] = useState("pink");
  const [name, setName] = useState("");

  async function suggest(forColor) {
    try {
      const result = await api.get(`/api/wands/suggestion?color=${forColor}`);
      setName(result.name);
    } catch (error) {
      notify(error.message);
    }
  }
  useEffect(() => {
    suggest(color);
  }, []);

  function pick(next) {
    setColor(next);
    suggest(next);
  }

  async function register() {
    try {
      const wand = await api.post("/api/wands", { color, name });
      notify(null);
      onDone(wand);
    } catch (error) {
      notify(error.message);
    }
  }

  return html`<div class="register">
    <h2>Register a new wand</h2>
    <div class="swatches">
      ${Object.entries(COLORS).map(
        ([key, value]) => html`<button
          key=${key}
          class=${"swatch" + (color === key ? " chosen" : "")}
          aria-pressed=${color === key}
          aria-label=${key}
          title=${key}
          style=${`background:${value}`}
          onClick=${() => pick(key)}
        ></button>`,
      )}
    </div>
    <p>
      <input
        type="text"
        value=${name}
        maxlength="40"
        aria-label="Wand name"
        onInput=${(event) => setName(event.target.value)}
      />
      <button class="button quiet" onClick=${() => suggest(color)}>
        Suggest another
      </button>
    </p>
    <p>
      <button class="button" disabled=${!name.trim()} onClick=${register}>
        Register
      </button>
      <button class="button quiet" onClick=${() => onDone(null)}>
        Cancel
      </button>
    </p>
  </div>`;
}

export function WandShop({ state, notify }) {
  const [wands, setWands] = useState([]);
  const [registering, setRegistering] = useState(false);
  const reload = () =>
    api.get("/api/wands").then(setWands).catch((e) => notify(e.message));
  useEffect(() => {
    reload();
  }, [state.wand]);

  const chosen = wands.find((w) => w.id === state.wand);

  async function choose(id) {
    try {
      await api.put("/api/wand", { id });
      notify(null);
    } catch (error) {
      notify(error.message);
    }
  }

  async function onward(route) {
    try {
      await api.post("/api/journey/route", { route });
      await api.post("/api/journey/advance");
      notify(null);
    } catch (error) {
      notify(error.message);
    }
  }

  async function registered(wand) {
    setRegistering(false);
    if (!wand) return;
    await reload();
    await choose(wand.id);
  }

  return html`<section class="scroll">
    <h1 class="stage-title"><${Wand} size=${48} /> The Wand Shop</h1>
    <p class="muted" style="text-align:center">
      The wand chooses the wizard, they say. Take your pick.
    </p>
    <div class="shelf">
      ${wands.map(
        (wand) => html`<button
          class=${"wand" + (state.wand === wand.id ? " chosen" : "")}
          aria-pressed=${state.wand === wand.id}
          onClick=${() => choose(wand.id)}
        >
          <${Wand} size=${96} ball=${wand.color} />
          <strong>${wand.name}</strong>
          <span class="muted">${wand.description}</span>
          ${wand.hasCalibration &&
          html`<span class="calibrated">Attuned before</span>`}
        </button>`,
      )}
      <button class="wand" onClick=${() => setRegistering(true)}>
        <strong>Register a new wand</strong>
        <span class="muted">Pink, blue, orange, yellow or green</span>
      </button>
    </div>
    ${registering && html`<${Registration} onDone=${registered}
      notify=${notify} />`}
    ${chosen &&
    !registering &&
    html`<div class="ways" style="text-align:center">
      <p class="muted">${chosen.name}: how shall we go on?</p>
      ${chosen.hasCalibration &&
      html`<button class="button" onClick=${() => onward("use")}>
        Use it as it is
      </button>`}
      ${chosen.hasCalibration &&
      html`<button class="button quiet" onClick=${() => onward("color")}>
        Tune the color
      </button>
      <button class="button quiet" onClick=${() => onward("motion")}>
        Tune the motion
      </button>`}
      <button
        class=${"button" + (chosen.hasCalibration ? " quiet" : "")}
        onClick=${() => onward("both")}
      >
        ${chosen.hasCalibration ? "Tune both" : "Begin the attunement"}
      </button>
    </div>`}
  </section>`;
}
