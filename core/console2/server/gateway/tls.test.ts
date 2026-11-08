// tlsOn : certificat ET clé, jamais l'un sans l'autre. Le schéma de l'Origin et le cookie Secure en découlent.
import assert from "node:assert/strict";
import { test } from "node:test";
import { csrfCheck } from "./csrf.ts";
import { tlsOn } from "./tls.ts";

test("tlsOn : les deux variables, ou rien", () => {
  assert.equal(tlsOn({}), false);
  assert.equal(tlsOn({ NITRO_SSL_CERT: "c" }), false);
  assert.equal(tlsOn({ NITRO_SSL_KEY: "k" }), false);
  assert.equal(tlsOn({ NITRO_SSL_CERT: "", NITRO_SSL_KEY: "k" }), false);
  assert.equal(tlsOn({ NITRO_SSL_CERT: "c", NITRO_SSL_KEY: "k" }), true);
});

test("tls : l'Origin https est acceptée en TLS et seulement alors", () => {
  const req = { method: "POST", path: "/login", host: "h:3150", contentType: "application/x-www-form-urlencoded" };
  const on = (origin: string, env: Record<string, string>) =>
    csrfCheck({ ...req, origin, marker: undefined, scheme: tlsOn(env) ? "https" : "http" }).ok;
  const tls = { NITRO_SSL_CERT: "c", NITRO_SSL_KEY: "k" };
  assert.equal(on("https://h:3150", tls), true);
  assert.equal(on("http://h:3150", tls), false);
  assert.equal(on("http://h:3150", {}), true);
  assert.equal(on("https://h:3150", {}), false);
  assert.equal(on("https://h:3150", { NITRO_SSL_CERT: "c" }), false);
});
