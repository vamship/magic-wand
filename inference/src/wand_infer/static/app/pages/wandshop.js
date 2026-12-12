// The Wand Shop: a shelf of wands. Choosing one lights it; Continue goes on
// to the Attunement.

import { useEffect, useState } from "preact/hooks";

import { api } from "../api.js";
import { html } from "../html.js";
import { Wand } from "../icons.js";

export function WandShop({ state, notify }) {
  const [wands, setWands] = useState([]);
  useEffect(() => {
    api.get("/api/wands").then(setWands).catch((e) => notify(e.message));
  }, []);

  async function choose(id) {
    try {
      await api.put("/api/wand", { id });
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
        </button>`,
      )}
    </div>
    <p style="text-align:center">
      <button class="button" disabled=${!state.wand} onClick=${onward}>
        Continue
      </button>
    </p>
  </section>`;
}
