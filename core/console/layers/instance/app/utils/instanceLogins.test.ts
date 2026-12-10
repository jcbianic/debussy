// The invitation's pure parts (card 449): the link composed from the page's origin, and the typed login that is an invited one already.
import { test } from "node:test";
import assert from "node:assert/strict";
import { invitationLink, invitedAlready, isLoopback } from "./instanceLogins.ts";

const logins = [
  { login: "jc", name: "Jean-Claude", state: "active" as const, last: true },
  { login: "bob", name: "Bob", state: "invited" as const, last: false },
  { login: "eve", name: "Eve", state: "revoked" as const, last: false },
];

test("449:C2 the link is the page's origin, /welcome and the secret in the fragment", () => {
  assert.equal(invitationLink("http://192.168.1.20:3150", "s3cret_-x"), "http://192.168.1.20:3150/welcome#s3cret_-x");
  assert.equal(invitationLink("http://127.0.0.1:3150/", "abc"), "http://127.0.0.1:3150/welcome#abc");
});

test("the typed login is an invited one already only when it is invited (spaces aside)", () => {
  assert.equal(invitedAlready("bob", logins)?.login, "bob");
  assert.equal(invitedAlready("  bob ", logins)?.login, "bob");
  assert.equal(invitedAlready("jc", logins), null);
  assert.equal(invitedAlready("eve", logins), null);
  assert.equal(invitedAlready("", logins), null);
});

test("a loopback origin is one only this machine opens", () => {
  for (const o of ["http://127.0.0.1:3150", "http://localhost:3150", "http://[::1]:3150"]) assert.equal(isLoopback(o), true, o);
  for (const o of ["http://192.168.1.20:3150", "https://hub.example"]) assert.equal(isLoopback(o), false, o);
});
