// Starts the page: connects the event stream and shows the page of the
// current stage inside the shell.

import { render } from "preact";
import { useEffect, useState } from "preact/hooks";

import { api } from "./api.js";
import { html } from "./html.js";
import { MuteSwitch, Navigation } from "./nav.js";
import { PAGES } from "./pages.js";
import { STAGES } from "./stages.js";
import { connectEvents, createStore, useSelector } from "./state.js";

export const store = createStore();

function Shell() {
  const state = useSelector(store, (value) => value.state);
  const connected = useSelector(store, (value) => value.connected);
  const [muted, setMuted] = useState(
    () => localStorage.getItem("muted") === "true",
  );
  const [notice, setNotice] = useState(null);

  useEffect(() => connectEvents(store), []);
  useEffect(() => localStorage.setItem("muted", String(muted)), [muted]);
  useEffect(() => {
    const onKey = (event) => {
      if (event.key !== "Escape" || !state) return;
      const { stage, reached } = state.journey;
      const index = reached.indexOf(stage);
      if (index > 0) go(reached[index - 1]);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [state]);

  async function go(stage) {
    try {
      await api.post("/api/journey/stage", { stage });
      setNotice(null);
    } catch (error) {
      setNotice(error.message);
    }
  }

  if (!state) {
    return html`<div class="shell"><p class="muted">Waiting...</p></div>`;
  }
  const stage = STAGES.find((s) => s.id === state.journey.stage);
  const Page = PAGES[stage.id];
  return html`<div class="shell">
    <div class="topbar">
      <${Navigation} journey=${state.journey} onGo=${go} />
      <div class="tools">
        <${MuteSwitch} muted=${muted} onToggle=${() => setMuted(!muted)} />
      </div>
    </div>
    ${!connected && html`<p class="offline">The owl has lost the way
      home. Reconnecting...</p>`}
    ${notice && html`<p class="notice" role="alert">${notice}</p>`}
    <main><${Page} state=${state} store=${store} muted=${muted}
      stage=${stage} notify=${setNotice} /></main>
  </div>`;
}

render(html`<${Shell} />`, document.getElementById("app"));
