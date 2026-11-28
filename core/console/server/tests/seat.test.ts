import { test } from "node:test";
import assert from "node:assert/strict";
import { hostsOf, judge } from "../utils/seat.ts";

const hosts = hostsOf("192.168.1.20:3150");

test("the hosts are read from the environment's text, none when it is unset", () => {
  assert.deepEqual(hostsOf("127.0.0.1:3150, LOCALHOST:3150,"), ["127.0.0.1:3150", "localhost:3150"]);
  assert.deepEqual(hostsOf(undefined), []);
});

test("nothing is checked while the seat has said no host (a console run on its own)", () => {
  assert.deepEqual(judge({ host: "evil.example", origin: "http://evil.example", path: "/api/cards" }, []), { ok: true });
});

test("a foreign Host is refused on every path, and the address and port listened on are answered", () => {
  assert.deepEqual(judge({ host: "192.168.1.20:3150", path: "/" }, hosts), { ok: true });
  for (const host of ["evil.example", "192.168.1.20:3151", "192.168.1.20", "127.0.0.1:3150", undefined]) {
    assert.deepEqual(judge({ host, path: "/" }, hosts), { ok: false, why: "foreign Host" }, String(host));
  }
});

test("a foreign Origin is refused on /api, the same origin and an absent one pass", () => {
  const here = { host: "192.168.1.20:3150", path: "/api/cards/1/decide" };
  assert.deepEqual(judge({ ...here, origin: "http://192.168.1.20:3150" }, hosts), { ok: true });
  assert.deepEqual(judge(here, hosts), { ok: true });
  for (const origin of ["http://evil.example", "http://192.168.1.20:41234", "https://192.168.1.20:3150", "null"]) {
    assert.deepEqual(judge({ ...here, origin }, hosts), { ok: false, why: "foreign Origin" }, origin);
  }
});

test("the Origin is read on /api alone", () => {
  assert.deepEqual(judge({ host: "192.168.1.20:3150", origin: "http://evil.example", path: "/cards/1" }, hosts), { ok: true });
  assert.deepEqual(judge({ host: "192.168.1.20:3150", origin: "http://evil.example", path: "/apiary" }, hosts), { ok: true });
});
