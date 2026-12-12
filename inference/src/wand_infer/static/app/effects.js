// The effect layer: a canvas over the live view on which the action of a
// recognized spell is drawn for about two seconds, in the action's color.
// Effects of events in quick succession overlap. The layer does not take
// clicks.

import { useEffect, useRef, useState } from "preact/hooks";

import { DRAWINGS, DURATION_MS, makeSeeds } from "./drawings.js";
import { html } from "./html.js";

// The action events of the page: draws each and shows its text.
export function EffectLayer({ store }) {
  const canvas = useRef(null);
  const active = useRef([]);
  const [texts, setTexts] = useState([]);

  useEffect(
    () =>
      store.onAction((action) => {
        const now = performance.now();
        if (DRAWINGS[action.effect]) {
          active.current.push({ action, start: now, seeds: makeSeeds() });
        }
        if (action.effect !== "none" && action.text) {
          const entry = { id: now + Math.random(), action };
          setTexts((list) => [...list, entry]);
          setTimeout(
            () => setTexts((list) => list.filter((t) => t !== entry)),
            DURATION_MS,
          );
        }
      }),
    [store],
  );

  useEffect(() => {
    let frame = 0;
    const loop = (time) => {
      const element = canvas.current;
      if (element) {
        const { clientWidth: w, clientHeight: h } = element;
        if (element.width !== w || element.height !== h) {
          element.width = w;
          element.height = h;
        }
        const context = element.getContext("2d");
        context.clearRect(0, 0, w, h);
        active.current = active.current.filter(
          (item) => time - item.start < DURATION_MS,
        );
        for (const item of active.current) {
          const progress = (time - item.start) / DURATION_MS;
          DRAWINGS[item.action.effect](
            context, w, h, Math.max(0, progress), item.action.color, item.seeds,
          );
        }
      }
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(frame);
  }, []);

  return html`<canvas class="layer effects" ref=${canvas}
      aria-hidden="true"></canvas>
    <div class="effect-texts" aria-hidden="true">
      ${texts.map(
        (t) => html`<span key=${t.id} style=${`color:${t.action.color}`}>
          ${t.action.text}</span>`,
      )}
    </div>`;
}
