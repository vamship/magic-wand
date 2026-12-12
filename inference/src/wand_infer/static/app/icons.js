// The application's own drawings, as SVG. Each takes a `size` in pixels and
// draws with the current text color (`currentColor`), so the style decides
// the color. None of them is a logo or crest of anyone.

import { html } from "./html.js";

function Svg({ size = 24, children, label }) {
  return html`<svg
    class="icon-svg"
    width=${size}
    height=${size}
    viewBox="0 0 48 48"
    fill="none"
    stroke="currentColor"
    stroke-width="2.5"
    stroke-linecap="round"
    stroke-linejoin="round"
    role=${label ? "img" : "presentation"}
    aria-label=${label}
    aria-hidden=${label ? undefined : "true"}
  >${children}</svg>`;
}

export const Wand = ({ size, ball = "currentColor" }) => html`
  <${Svg} size=${size}>
    <path d="M8 40 L32 16" />
    <path d="M10 38 L14 42" />
    <circle cx="36" cy="12" r="6" fill=${ball} />
    <path d="M36 2v3M44 12h-3M36 22v-3M28 12h3" stroke-width="2" />
  <//>`;

export const Star = ({ size }) => html`
  <${Svg} size=${size}>
    <path d="M24 4l5.5 13.5L44 19l-11 9.5 3.5 14.5L24 34.5 11.5 43 15
    28.5 4 19l14.5-1.5z" fill="currentColor" fill-opacity="0.25" />
  <//>`;

export const Scroll = ({ size }) => html`
  <${Svg} size=${size}>
    <path d="M12 8h26a4 4 0 0 1 0 8H14v20a4 4 0 0 1-8 0V14a6 6 0 0 1 6-6z" />
    <path d="M14 16v22a4 4 0 0 0 4 4h20a4 4 0 0 0 4-4v-4H20" />
    <path d="M22 24h12M22 29h12" stroke-width="2" />
  <//>`;

export const Key = ({ size }) => html`
  <${Svg} size=${size}>
    <circle cx="15" cy="15" r="8" />
    <circle cx="15" cy="15" r="2.5" />
    <path d="M21 21l20 20M33 33l5-5M38 38l4-4" />
  <//>`;

export const Hourglass = ({ size }) => html`
  <${Svg} size=${size}>
    <path d="M12 6h24M12 42h24" />
    <path d="M14 6c0 10 10 12 10 18S14 32 14 42M34 6c0 10-10 12-10 18s10
    8 10 18" />
    <path d="M19 38c3-3 7-3 10 0" stroke-width="2" />
  <//>`;

export const Candle = ({ size }) => html`
  <${Svg} size=${size}>
    <rect x="17" y="22" width="14" height="20" rx="2" />
    <path d="M24 22v-4" />
    <path d="M24 6c5 5 5 9 0 12-5-3-5-7 0-12z" fill="currentColor"
      fill-opacity="0.35" />
    <path d="M12 42h24" />
  <//>`;

export const Owl = ({ size }) => html`
  <${Svg} size=${size}>
    <path d="M10 14l6 4h16l6-4v18c0 7-6 12-14 12S10 39 10 32z" />
    <circle cx="18" cy="24" r="4" />
    <circle cx="30" cy="24" r="4" />
    <path d="M24 28l-2 4h4z" fill="currentColor" />
    <path d="M18 38l2 3M30 38l-2 3" stroke-width="2" />
  <//>`;

export const Orb = ({ size }) => html`
  <${Svg} size=${size}>
    <circle cx="24" cy="22" r="14" fill="currentColor" fill-opacity="0.2" />
    <path d="M16 18a9 9 0 0 1 8-6" stroke-width="2" />
    <path d="M14 38h20l-3 6H17z" />
  <//>`;

export const Speaker = ({ size, muted }) => html`
  <${Svg} size=${size}>
    <path d="M8 18h8l10-8v28l-10-8H8z" />
    ${muted
      ? html`<path d="M32 18l10 12M42 18L32 30" />`
      : html`<path d="M32 18a8 8 0 0 1 0 12M37 13a15 15 0 0 1 0 22" />`}
  <//>`;

export const ICONS = {
  wand: Wand,
  star: Star,
  scroll: Scroll,
  key: Key,
  hourglass: Hourglass,
  candle: Candle,
  owl: Owl,
  orb: Orb,
};
