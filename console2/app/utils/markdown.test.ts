import { test } from "node:test";
import assert from "node:assert/strict";
import { isMarkdown, parseMarkdown } from "./markdown.ts";

test("un nom de fichier en .md (casse libre) est du markdown, rien d'autre", () => {
  assert.equal(isMarkdown("improve-x.md"), true);
  assert.equal(isMarkdown("R.MD"), true);
  for (const name of ["a.txt", "a.log", "a.md.txt", "md"]) assert.equal(isMarkdown(name), false, name);
});

test("un titre puis un paragraphe dont les lignes sont jointes par une espace", () => {
  assert.deepEqual(parseMarkdown("# Titre\n\nligne 1\nligne 2"), [
    { t: "h", level: 1, inl: [{ t: "text", v: "Titre" }] },
    { t: "p", inl: [{ t: "text", v: "ligne 1 ligne 2" }] },
  ]);
});

test("le niveau du titre suit les dièses, de 1 à 6", () => {
  const levels = parseMarkdown("# a\n## b\n### c\n#### d\n##### e\n###### f").map((b) => (b.t === "h" ? b.level : 0));
  assert.deepEqual(levels, [1, 2, 3, 4, 5, 6]);
});

test("sept dièses, ou des dièses sans espace, restent du texte de paragraphe", () => {
  assert.deepEqual(parseMarkdown("#######"), [{ t: "p", inl: [{ t: "text", v: "#######" }] }]);
  assert.deepEqual(parseMarkdown("#nospace"), [{ t: "p", inl: [{ t: "text", v: "#nospace" }] }]);
});

test("le HTML brut reste du texte littéral, jamais interprété", () => {
  assert.deepEqual(parseMarkdown("<script>alert(1)</script>\n<img src=x onerror=y>"), [
    { t: "p", inl: [{ t: "text", v: "<script>alert(1)</script> <img src=x onerror=y>" }] },
  ]);
});

test("un titre coupe le paragraphe en cours, les lignes vides les séparent, CRLF compris", () => {
  assert.deepEqual(parseMarkdown("un\r\n## Deux\r\ntrois\r\n\r\n\r\nquatre"), [
    { t: "p", inl: [{ t: "text", v: "un" }] },
    { t: "h", level: 2, inl: [{ t: "text", v: "Deux" }] },
    { t: "p", inl: [{ t: "text", v: "trois" }] },
    { t: "p", inl: [{ t: "text", v: "quatre" }] },
  ]);
});

test("un texte vide ou fait de blancs ne donne aucun bloc", () => {
  assert.deepEqual(parseMarkdown(""), []);
  assert.deepEqual(parseMarkdown("  \n\n \t\n"), []);
});
