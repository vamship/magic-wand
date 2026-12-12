// The live view: the camera's picture from the server, as a stream.

import { useEffect, useRef, useState } from "preact/hooks";

import { html } from "./html.js";

const NOTHING =
  "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

export function LiveView({ view = "camera", children, className = "" }) {
  // A new address for each view, or the browser may show the last picture it
  // kept for the same address instead of asking for the live stream again.
  const [opened] = useState(() => Date.now());
  const image = useRef(null);
  // A browser keeps loading a stream into a picture that has left the page,
  // and allows only a few connections to the server. Pointing the picture at
  // nothing closes the stream, so the page's other requests are not left
  // waiting behind it.
  useEffect(
    () => () => {
      if (image.current) image.current.src = NOTHING;
    },
    [],
  );
  return html`<div class=${"live " + className}>
    <img ref=${image} src=${`/api/stream?view=${view}&t=${opened}`}
      alt="The view of your camera" />
    ${children}
  </div>`;
}
