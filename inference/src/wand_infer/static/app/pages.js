// The pages of the stages. Each is an empty frame with the stage's title
// until its own task fills it in.

import { html } from "./html.js";
import { ICONS } from "./icons.js";
import { Gate } from "./pages/gate.js";
import { Attunement } from "./pages/attunement.js";
import { Chamber } from "./pages/chamber.js";
import { Practice } from "./pages/practice.js";
import { TrainingGround } from "./pages/training.js";
import { WandShop } from "./pages/wandshop.js";

const ICON_OF = {
  gate: "key",
  wand_shop: "wand",
  attunement: "star",
  training_ground: "orb",
  practice_hall: "scroll",
  spell_chamber: "candle",
};

function Frame({ stage, children }) {
  const Icon = ICONS[ICON_OF[stage.id]];
  return html`<section class="scroll stage-frame">
    <h1 class="stage-title"><${Icon} size=${48} /> ${stage.name}</h1>
    ${children}
  </section>`;
}

const EMPTY = Object.fromEntries(
  Object.keys(ICON_OF).map((id) => [
    id,
    (props) => html`<${Frame} stage=${props.stage}>
      <p class="muted" style="text-align:center">${props.stage.story}</p>
    <//>`,
  ]),
);

export const PAGES = {
  ...EMPTY,
  gate: Gate,
  wand_shop: WandShop,
  attunement: Attunement,
  training_ground: TrainingGround,
  practice_hall: Practice,
  spell_chamber: Chamber,
};
