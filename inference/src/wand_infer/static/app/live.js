// The live view: the camera's picture from the server, as a stream.

import { useState } from "preact/hooks";

import { html } from "./html.js";

export function LiveView({ view = "camera", children, className = "" }) {
  // A new address for each view, or the browser may show the last picture it
  // kept for the same address instead of asking for the live stream again.
  const [opened] = useState(() => Date.now());
  return html`<div class=${"live " + className}>
    <img src=${`/api/stream?view=${view}&t=${opened}`}
      alt="The view of your camera" />
    ${children}
  </div>`;
}
