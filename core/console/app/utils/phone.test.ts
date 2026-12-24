import { test } from "node:test";
import assert from "node:assert/strict";
import { phoneAddress, qrPath } from "./phone.ts";

test("a phone is sent to the address the page was asked at, without its path; loopback leads it nowhere", () => {
  assert.equal(phoneAddress(new URL("http://192.168.1.20:3150/login?then=/plan")), "http://192.168.1.20:3150");
  assert.equal(phoneAddress(new URL("http://[fd00::1]:3150/login")), "http://[fd00::1]:3150");
  for (const here of ["http://127.0.0.1:3150", "http://127.0.1.1:3150", "http://localhost:3150", "http://[::1]:3150"]) {
    assert.equal(phoneAddress(new URL(here)), null, here);
  }
});

test("the code is a square with its quiet zone of four modules, its corner square drawn from there", () => {
  const { side, d } = qrPath("http://192.168.1.20:3150");
  assert.equal(side, 25 + 8);   // version 2: 25 modules a side
  assert.ok(d.startsWith("M4 4h7v1h-7z"), "the top row of the corner's finder pattern");
  for (const [, x, y, run] of d.matchAll(/M(\d+) (\d+)h(\d+)/g)) {
    assert.ok(+x! >= 4 && +y! >= 4 && +y! < side - 4 && +x! + +run! <= side - 4, `M${x} ${y}h${run}`);
  }
});
