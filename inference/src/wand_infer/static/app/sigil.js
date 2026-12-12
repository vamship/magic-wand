// A spell's sigil: its pattern as a glowing line inside a round medallion
// in the spell's color. The Spell Book provides the pattern points, which
// fit the unit square.

import { html } from "./html.js";

const PAD = 14;
const SIZE = 100;

export function sigilPath(points) {
  if (!points || points.length < 2) return "";
  const span = SIZE - 2 * PAD;
  return points
    .map(([x, y], index) => {
      const px = (PAD + x * span).toFixed(1);
      const py = (PAD + y * span).toFixed(1);
      return `${index === 0 ? "M" : "L"}${px} ${py}`;
    })
    .join(" ");
}

// `glow` is the opacity of the glow, 0 to 1.
export function Sigil({ points, color = "#d4a94f", size = 64, glow = 0.6 }) {
  return html`<svg class="sigil" width=${size} height=${size}
    viewBox="0 0 100 100" aria-hidden="true"
    style=${`filter: drop-shadow(0 0 ${6 * glow}px ${color})`}>
    <circle cx="50" cy="50" r="46" fill="#120e2a" stroke=${color}
      stroke-width="3" opacity=${0.4 + 0.6 * glow} />
    <circle cx="50" cy="50" r="40" fill="none" stroke=${color}
      stroke-width="1" stroke-dasharray="2 4" opacity="0.6" />
    <path d=${sigilPath(points)} fill="none" stroke=${color}
      stroke-width="5" stroke-linecap="round" stroke-linejoin="round" />
  </svg>`;
}
