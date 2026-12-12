// Starts the page: connects the event stream and shows the page of the
// current stage inside the shell.

import { render } from "preact";
import { useEffect, useState } from "preact/hooks";

import { api } from "./api.js";
import { player } from "./audio.js";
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
  const [soundRefused, setSoundRefused] = useState(false);
  useEffect(() => {
    localStorage.setItem("muted", String(muted));
    player.setMuted(muted);
  }, [muted]);
  useEffect(() => {
    player.onRefused(() => setSoundRefused(true));
    const onSound = (event) => player.play(event.detail.name);
    window.addEventListener("wand-sound", onSound);
    const stop = store.onAction((action) => player.play(action.sound));
    return () => {
      window.removeEventListener("wand-sound", onSound);
      stop();
    };
  }, []);
  async function enableSound() {
    if (await player.unlock()) setSoundRefused(false);
  }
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
    ${soundRefused && !muted && html`<p class="notice" role="alert">
      Your browser is keeping the sound locked.
      <button class="button quiet" onClick=${enableSound}>Enable sound
      </button></p>`}
    ${notice && html`<p class="notice" role="alert">${notice}</p>`}
    <main><${Page} state=${state} store=${store} muted=${muted}
      stage=${stage} notify=${setNotice} /></main>
  </div>`;
}

// Preact adds to what is already in the element, so the loading text is
// removed first.
const root = document.getElementById("app");
root.textContent = "";
render(html`<${Shell} />`, root);
