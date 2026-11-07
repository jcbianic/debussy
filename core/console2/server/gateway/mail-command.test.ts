import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError } from "../../contract/contract.ts";
import { MAIL_KINDS, isMailCommandKind, parseMailCommand } from "../../contract-guildery/mail.ts";

const bad = (raw: unknown, field?: string) =>
  assert.throws(() => parseMailCommand(raw), (e: unknown) => e instanceof ContractError && (field === undefined || e.field === field));

test("chaque kind du courrier est reconnu, les autres non", () => {
  for (const k of MAIL_KINDS) assert.equal(isMailCommandKind(k), true);
  for (const k of ["verdict", "wake", "", undefined, 3, "mail-send2"]) assert.equal(isMailCommandKind(k), false);
  bad({ kind: "wake" }, "kind");
  bad(null);
});

test("ask-answer : une clé d'ask, un choix A à D, later ou other (note requise)", () => {
  assert.deepEqual(parseMailCommand({ kind: "ask-answer", key: "13bd15dea3", choice: "B", note: " ok " }), { kind: "ask-answer", key: "13bd15dea3", choice: "B", note: "ok" });
  assert.deepEqual(parseMailCommand({ kind: "ask-answer", key: "13bd15dea3", choice: "later" }), { kind: "ask-answer", key: "13bd15dea3", choice: "later" });
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "E" }, "choice");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "other" }, "note");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "other", note: "  " }, "note");
  bad({ kind: "ask-answer", key: "../x", choice: "A" }, "key");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "A", note: "x".repeat(3001) }, "note");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "A", extra: 1 }, "extra");
});

test("ask-brief : la remarque est requise et bornée", () => {
  assert.deepEqual(parseMailCommand({ kind: "ask-brief", key: "13bd15dea3", note: " il manque le coût " }), { kind: "ask-brief", key: "13bd15dea3", note: "il manque le coût" });
  bad({ kind: "ask-brief", key: "13bd15dea3" }, "note");
  bad({ kind: "ask-brief", key: "13bd15dea3", note: "  " }, "note");
  bad({ kind: "ask-brief", key: "13bd15dea3", note: "x".repeat(2001) }, "note");
});

test("mail-send : un destinataire, un texte non vide de 4000 au plus, un fil facultatif", () => {
  assert.deepEqual(parseMailCommand({ kind: "mail-send", to: "product", text: " Salut " }), { kind: "mail-send", to: "product", text: "Salut" });
  assert.deepEqual(parseMailCommand({ kind: "mail-send", to: "governor", text: "t", thread: "dept-governor-20261001-101500" }), { kind: "mail-send", to: "governor", text: "t", thread: "dept-governor-20261001-101500" });
  bad({ kind: "mail-send", to: "Prod!", text: "t" }, "to");
  bad({ kind: "mail-send", to: "product", text: "  " }, "text");
  bad({ kind: "mail-send", to: "product", text: "x".repeat(4001) }, "text");
  bad({ kind: "mail-send", to: "product", text: "t", thread: "../x" }, "thread");
  bad({ kind: "mail-send", to: "product", text: "t", nope: 1 }, "nope");
});
