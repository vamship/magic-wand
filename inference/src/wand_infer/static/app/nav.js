// The path of six stars across the top, and the sound mute switch.
// The current star is large and gold, reached stars are lit and can be
// clicked, and the others are dim and locked.

import { html } from "./html.js";
import { Star, Speaker } from "./icons.js";
import { STAGES } from "./stages.js";

export function stopStatus(stage, journey) {
  if (stage.id === journey.stage) return "current";
  return journey.reached.includes(stage.id) ? "reached" : "locked";
}

export function Navigation({ journey, onGo }) {
  return html`<ol class="path" aria-label="Your journey">
    ${STAGES.map((stage) => {
      const status = stopStatus(stage, journey);
      const label =
        status === "locked" ? `${stage.name} (not yet reached)` : stage.name;
      return html`<li>
        <button
          class=${"stop " + status}
          disabled=${status !== "reached"}
          aria-current=${status === "current" ? "step" : undefined}
          aria-label=${label}
          onClick=${() => onGo(stage.id)}
        >
          <${Star} size=${44} />
          <span>${stage.name}</span>
        </button>
      </li>`;
    })}
  </ol>`;
}

function soundLabel(muted) {
  return muted ? "Sound is off. Turn it on" : "Sound is on. Turn it off";
}

export function MuteSwitch({ muted, onToggle }) {
  return html`<button
    class="button quiet icon"
    onClick=${onToggle}
    aria-pressed=${muted}
    aria-label=${soundLabel(muted)}
    title=${muted ? "Sound off" : "Sound on"}
  >
    <${Speaker} size=${26} muted=${muted} />
  </button>`;
}
