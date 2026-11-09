// A DOM for the presenters' tests: happy-dom's window, its names made global before Vue first reads `document`. Its events too,
// over Node's own: happy-dom dispatches only its own.
import { Window } from "happy-dom";

const window = new Window({ url: "http://localhost/" });
for (const key of Object.getOwnPropertyNames(window)) if (!(key in globalThis) || /Event(Target)?$/.test(key)) globalThis[key] = window[key];
globalThis.window = window;
