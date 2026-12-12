// Draws the orb over the live view. The position comes from the `motion`
// readings, in view coordinates (0 to 1 across and down the picture).

import { useEffect, useRef } from "preact/hooks";

import { lineInPixels } from "./drawings.js";
import { html } from "./html.js";

function drawLine(context, width, height, line) {
  const { x0, y0, x1, y1 } = lineInPixels(line, width, height);
  context.save();
  context.strokeStyle = "rgba(241, 228, 195, 0.55)";
  context.lineWidth = 3;
  context.setLineDash([10, 8]);
  context.lineCap = "round";
  context.beginPath();
  context.moveTo(x0, y0);
  context.lineTo(x1, y1);
  context.stroke();
  context.restore();
}

export function drawOrb(context, width, height, orb, time, line) {
  context.clearRect(0, 0, width, height);
  if (line) drawLine(context, width, height, line);
  if (!orb) return;
  const x = orb.x * width;
  const y = orb.y * height;
  const pulse = 1 + 0.08 * Math.sin(time / 180);
  const radius = Math.min(width, height) * 0.045 * pulse;
  const reach = radius * (orb.glow ? 4.2 : 2.6);
  const gradient = context.createRadialGradient(x, y, 0, x, y, reach);
  const strong = orb.glow ? 0.95 : 0.55;
  gradient.addColorStop(0, `rgba(255, 244, 200, ${strong})`);
  gradient.addColorStop(0.35, `rgba(212, 169, 79, ${strong * 0.6})`);
  gradient.addColorStop(1, "rgba(212, 169, 79, 0)");
  context.fillStyle = gradient;
  context.beginPath();
  context.arc(x, y, reach, 0, 2 * Math.PI);
  context.fill();
  context.fillStyle = orb.glow ? "#fffbe6" : "#f1e4c3";
  context.beginPath();
  context.arc(x, y, radius, 0, 2 * Math.PI);
  context.fill();
}

export function OrbLayer({ store }) {
  const canvas = useRef(null);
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
        const motion = store.get().motion;
        drawOrb(
          element.getContext("2d"),
          w,
          h,
          motion?.orb,
          time,
          motion?.line,
        );
      }
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(frame);
  }, [store]);
  return html`<canvas class="layer" ref=${canvas} aria-hidden="true"></canvas>`;
}
