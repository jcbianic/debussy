// A DOM for the presenters' tests: happy-dom's window, its names made global before Vue first reads `document`. Its events too,
// over Node's own: happy-dom dispatches only its own. And its web storages: Node 25+ already declares `localStorage` and `sessionStorage`
// on `globalThis` (undefined without `--localstorage-file`), so the name's presence says nothing.
import { Window } from "happy-dom";

const window = new Window({ url: "http://localhost/" });
const own = (key) => !(key in globalThis) || /Event(Target)?$/.test(key) || /^(local|session)Storage$/.test(key);
for (const key of Object.getOwnPropertyNames(window)) if (own(key)) Object.defineProperty(globalThis, key, { value: window[key], configurable: true, writable: true });
globalThis.window = window;
