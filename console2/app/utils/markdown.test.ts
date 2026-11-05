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

const tx = (v: string) => [{ t: "text", v }];

test("un bloc de code clôturé garde son contenu mot pour mot, la langue en plus", () => {
  assert.deepEqual(parseMarkdown("avant\n```py\n# x\n| a |\n<b>  gras\n\n  fin\n```\naprès"), [
    { t: "p", inl: tx("avant") },
    { t: "code", lang: "py", text: "# x\n| a |\n<b>  gras\n\n  fin" },
    { t: "p", inl: tx("après") },
  ]);
});

test("une clôture non fermée court jusqu'à la fin du fichier, ~~~ marche aussi, une clôture plus courte ne ferme pas", () => {
  assert.deepEqual(parseMarkdown("```\na\n\n# b"), [{ t: "code", lang: "", text: "a\n\n# b" }]);
  assert.deepEqual(parseMarkdown("~~~sh\nls\n~~~"), [{ t: "code", lang: "sh", text: "ls" }]);
  assert.deepEqual(parseMarkdown("````\n```\nx\n````"), [{ t: "code", lang: "", text: "```\nx" }]);
});

test("la langue d'une clôture n'est gardée que si elle est un simple mot sûr", () => {
  assert.deepEqual(parseMarkdown('```"><script>\nx\n```'), [{ t: "code", lang: "", text: "x" }]);
});

test("du code en ligne entre trois accents graves n'ouvre pas de bloc", () => {
  assert.deepEqual(parseMarkdown("```code``` ici"), [{ t: "p", inl: tx("```code``` ici") }]);
});

test("-, * et + font une seule liste à puces", () => {
  assert.deepEqual(parseMarkdown("- a\n* b\n+ c"), [
    { t: "ul", items: [{ inl: tx("a") }, { inl: tx("b") }, { inl: tx("c") }] },
  ]);
});

test("une liste numérotée garde son numéro de départ", () => {
  assert.deepEqual(parseMarkdown("3. x\n4) y"), [{ t: "ol", start: 3, items: [{ inl: tx("x") }, { inl: tx("y") }] }]);
});

test("une ligne indentée de 2 espaces ou plus continue l'item ; une ligne non indentée termine la liste", () => {
  assert.deepEqual(parseMarkdown("- a\n  suite\n- b\nfin"), [
    { t: "ul", items: [{ inl: tx("a suite") }, { inl: tx("b") }] },
    { t: "p", inl: tx("fin") },
  ]);
});

test("une sous-liste indentée devient une liste dans l'item, un niveau ; les niveaux plus profonds sont aplatis", () => {
  assert.deepEqual(parseMarkdown("- a\n  - a1\n    - a2\n  1. a3\n- b"), [
    {
      t: "ul",
      items: [
        { inl: tx("a"), sub: { t: "ul", items: [{ inl: tx("a1") }, { inl: tx("a2") }, { inl: tx("a3") }] } },
        { inl: tx("b") },
      ],
    },
  ]);
  assert.deepEqual(parseMarkdown("1. a\n   1. x"), [
    { t: "ol", start: 1, items: [{ inl: tx("a"), sub: { t: "ol", start: 1, items: [{ inl: tx("x") }] } }] },
  ]);
});

test("une ligne vide entre deux items ne coupe pas la liste, une ligne vide puis un paragraphe si", () => {
  assert.deepEqual(parseMarkdown("- a\n\n- b\n\ntexte"), [
    { t: "ul", items: [{ inl: tx("a") }, { inl: tx("b") }] },
    { t: "p", inl: tx("texte") },
  ]);
});

test("une liste interrompt un paragraphe, un changement de sorte de liste en ouvre une autre", () => {
  assert.deepEqual(parseMarkdown("texte\n- a\n1. b"), [
    { t: "p", inl: tx("texte") },
    { t: "ul", items: [{ inl: tx("a") }] },
    { t: "ol", start: 1, items: [{ inl: tx("b") }] },
  ]);
});

test("du gras en début de ligne n'est pas une puce", () => {
  assert.deepEqual(parseMarkdown("**fort** dit"), [{ t: "p", inl: tx("**fort** dit") }]);
});

test("un tableau : en-tête, alignements, lignes courtes complétées, cellules en trop écartées", () => {
  assert.deepEqual(parseMarkdown("| A | B |\n|---|:-:|\n| 1 |\n| 2 | 3 | 4 |"), [
    {
      t: "table",
      head: [tx("A"), tx("B")],
      rows: [[tx("1"), tx("")], [tx("2"), tx("3")]],
      align: [null, "center"],
    },
  ]);
});

test("les trois alignements, des bords sans barre et une barre échappée dans une cellule", () => {
  assert.deepEqual(parseMarkdown("a | b | c\n:--|--:|---\nx\\|y | 2 | 3"), [
    {
      t: "table",
      head: [tx("a"), tx("b"), tx("c")],
      rows: [[tx("x|y"), tx("2"), tx("3")]],
      align: ["left", "right", null],
    },
  ]);
});

test("sans ligne de séparation, ou avec un nombre de colonnes différent, le tableau reste un paragraphe", () => {
  assert.deepEqual(parseMarkdown("| A | B |\n| 1 | 2 |"), [{ t: "p", inl: tx("| A | B | | 1 | 2 |") }]);
  assert.deepEqual(parseMarkdown("| A | B |\n|---|"), [{ t: "p", inl: tx("| A | B | |---|") }]);
});

test("le tableau s'arrête à la ligne vide ou à la première ligne sans barre", () => {
  assert.deepEqual(parseMarkdown("| A |\n|---|\n| 1 |\nfin"), [
    { t: "table", head: [tx("A")], rows: [[tx("1")]], align: [null] },
    { t: "p", inl: tx("fin") },
  ]);
});

test("une citation est analysée à nouveau à l'intérieur", () => {
  assert.deepEqual(parseMarkdown("> # T\n> texte"), [
    { t: "quote", blocks: [{ t: "h", level: 1, inl: tx("T") }, { t: "p", inl: tx("texte") }] },
  ]);
  assert.deepEqual(parseMarkdown("> a\n>> b\n> - c"), [
    {
      t: "quote",
      blocks: [
        { t: "p", inl: tx("a") },
        { t: "quote", blocks: [{ t: "p", inl: tx("b") }] },
        { t: "ul", items: [{ inl: tx("c") }] },
      ],
    },
  ]);
});

test("--- , *** et - - - donnent un filet, pas une liste ; -- reste du texte", () => {
  assert.deepEqual(parseMarkdown("a\n---\nb\n***\n- - -\n_ _"), [
    { t: "p", inl: tx("a") },
    { t: "hr" },
    { t: "p", inl: tx("b") },
    { t: "hr" },
    { t: "hr" },
    { t: "p", inl: tx("_ _") },
  ]);
  assert.deepEqual(parseMarkdown("--"), [{ t: "p", inl: tx("--") }]);
});

test("l'analyse est totale : une entrée absurde rend un tableau sans lever", () => {
  assert.ok(Array.isArray(parseMarkdown("|||\n```\n> \n- \n1.")));
  assert.ok(Array.isArray(parseMarkdown("|\n|\n|-|")));
  assert.ok(Array.isArray(parseMarkdown("-\n  -\n    -\n1)\n- [ ]")));
});

test("l'analyse est totale et rapide sur des lignes très longues ou très imbriquées", () => {
  const big = 200_000;
  const t0 = Date.now();
  for (const s of [
    ">".repeat(big),
    "> ".repeat(big),
    "- ".repeat(big),
    " ".repeat(big) + "x",
    "-" + " ".repeat(big) + "x",
    "|" + "-|".repeat(big) + "\n|" + "-|".repeat(big),
    "|" + " a |".repeat(big),
    "1." + " ".repeat(big),
    "```" + "`".repeat(big),
    ("- a\n" + "  ".repeat(50)).repeat(5_000),
  ]) assert.ok(Array.isArray(parseMarkdown(s)));
  assert.ok(Date.now() - t0 < 5_000, "trop lent");
});
