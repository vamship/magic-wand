// The live view: the camera's picture from the server, as a stream.

import { html } from "./html.js";

export function LiveView({ view = "camera", children, className = "" }) {
  return html`<div class=${"live " + className}>
    <img src=${"/api/stream?view=" + view} alt="The view of your camera" />
    ${children}
  </div>`;
}
