// happy-dom's window, its names made global before Vue first reads `document`. Its events too, over Node's own: happy-dom dispatches only its own.
// And its web storages: Node 25+ already declares `localStorage` and `sessionStorage` on `globalThis` (undefined without `--localstorage-file`), so
// the name's presence says nothing.
import { Window } from "happy-dom";

const window = new Window({ url: "http://localhost/" });
const own = (key) => !(key in globalThis) || /Event(Target)?$/.test(key) || /^(local|session)Storage$/.test(key);
for (const key of Object.getOwnPropertyNames(window)) if (own(key)) Object.defineProperty(globalThis, key, { value: window[key], configurable: true, writable: true });
globalThis.window = window;
// Vue drops an event at a second handler attached in the millisecond the first one got it (`_vts`, a stamp against a redraw between the two, which a
// dispatch here never lets in): a test that clicks as soon as it has mounted would lose it now and then. An event already stamped, for ever, is dropped by none.
globalThis.Event.prototype._vts = Infinity;
