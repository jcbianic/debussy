import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { emitConsoleEvent, onConsoleEvent, type ConsoleEvent } from "./useConsoleEvents.ts";

const stops: (() => void)[] = [];
afterEach(() => { while (stops.length) stops.pop()!(); });   // one process runs every file: no listener is left behind
const listen = (f: (e: ConsoleEvent) => void) => { stops.push(onConsoleEvent(f)); };

const command: ConsoleEvent = { type: "command", id: "go.boards", via: "key" };
const compose: ConsoleEvent = { type: "compose", surface: "card-brief", outcome: "sent", files: 2 };

test("every listener is told each event, in the order they were given", () => {
  const seen: string[] = [];
  listen((e) => seen.push(`a:${e.type}`));
  listen((e) => seen.push(`b:${e.type}`));
  emitConsoleEvent(command);
  emitConsoleEvent(compose);
  assert.deepEqual(seen, ["a:command", "b:command", "a:compose", "b:compose"]);
});

test("a listener receives the event as it was said", () => {
  const seen: ConsoleEvent[] = [];
  listen((e) => seen.push(e));
  emitConsoleEvent(compose);
  assert.deepEqual(seen, [compose]);
});

test("a listener that throws stops neither the others nor the caller", () => {
  const seen: string[] = [];
  listen(() => { throw new Error("an extension at fault"); });
  listen((e) => seen.push(e.type));
  assert.doesNotThrow(() => emitConsoleEvent(command));
  assert.deepEqual(seen, ["command"]);
});

test("without a listener nothing happens, and a listener that stopped is no longer told", () => {
  assert.doesNotThrow(() => emitConsoleEvent(command));
  const seen: string[] = [];
  const stop = onConsoleEvent((e) => seen.push(e.type));
  emitConsoleEvent(command);
  stop();
  emitConsoleEvent(command);
  assert.deepEqual(seen, ["command"]);
});
