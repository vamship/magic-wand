// The browser's copy of the application: the latest state snapshot, the
// latest motion reading and whether the event stream is connected.
//
// The page never edits the snapshot. It only replaces it with the next one
// the server sends, so several windows always show the same thing.
// Action events are not kept: each goes to the listeners once.

import { useEffect, useState } from "preact/hooks";

export function createStore(initial = {}) {
  let value = { state: null, motion: null, connected: false, ...initial };
  const listeners = new Set();
  const actionListeners = new Set();
  return {
    get: () => value,
    set(changes) {
      value = { ...value, ...changes };
      listeners.forEach((listener) => listener(value));
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    onAction(listener) {
      actionListeners.add(listener);
      return () => actionListeners.delete(listener);
    },
    emitAction(action) {
      actionListeners.forEach((listener) => listener(action));
    },
  };
}

// Reads one part of the store. The component renders again only when that
// part changes, so the fast motion readings do not redraw the whole page.
export function useSelector(store, selector) {
  const [selected, setSelected] = useState(() => selector(store.get()));
  useEffect(() => {
    const check = (value) => {
      const next = selector(value);
      setSelected((previous) => (Object.is(previous, next) ? previous : next));
    };
    check(store.get());
    return store.subscribe(check);
  }, [store]);
  return selected;
}

const CLOSED = 2; // EventSource.CLOSED

// Connects the store to the event stream and keeps it connected. The server
// sends a whole snapshot first on every connection, so after a reconnect
// the store holds the current state. Returns a function that stops it.
export function connectEvents(store, url = "/api/events", options = {}) {
  const {
    EventSourceClass = EventSource,
    retryMs = 2000,
    onNewServer = () => window.location.reload(),
  } = options;
  let source = null;
  let timer = null;
  let stopped = false;

  function open() {
    source = new EventSourceClass(url);
    source.onopen = () => store.set({ connected: true });
    source.addEventListener("hello", (event) => {
      const { serverId } = JSON.parse(event.data);
      const known = store.get().serverId;
      // A page left open while the application was restarted runs old
      // scripts; load it again.
      if (known && known !== serverId) onNewServer();
      store.set({ serverId });
    });
    source.addEventListener("state", (event) => {
      store.set({ state: JSON.parse(event.data) });
    });
    source.addEventListener("motion", (event) => {
      store.set({ motion: JSON.parse(event.data) });
    });
    source.addEventListener("action", (event) => {
      store.emitAction(JSON.parse(event.data));
    });
    source.onerror = () => {
      store.set({ connected: false });
      if (source.readyState === CLOSED && !stopped) {
        source.close();
        timer = setTimeout(open, retryMs);
      }
    };
  }

  open();
  return () => {
    stopped = true;
    clearTimeout(timer);
    source.close();
  };
}
