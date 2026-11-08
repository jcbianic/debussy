import { test } from "node:test";
import assert from "node:assert/strict";
import { isMarkdown, parseMarkdown, type Inline } from "./markdown.ts";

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

const tx = (v: string): Inline[] => [{ t: "text", v }];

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
  assert.deepEqual(parseMarkdown("```code``` ici"), [{ t: "p", inl: [{ t: "code", v: "code" }, ...tx(" ici")] }]);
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
  assert.deepEqual(parseMarkdown("**fort** dit"), [{ t: "p", inl: [{ t: "strong", children: tx("fort") }, ...tx(" dit")] }]);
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
    "*a ".repeat(big / 3),
    "**a ".repeat(big / 4),
    "[a](".repeat(big / 4),
    "[".repeat(big),
    "`".repeat(big),
    "*a**".repeat(big / 4),
    "*".repeat(big),
    "[*a_**".repeat(big / 12),
    "*".repeat(100) + "a" + "*".repeat(100),
    "*_".repeat(50_000),
    "*[".repeat(50_000) + "x" + "](http://a)".repeat(50_000),
    "**".repeat(5_000) + "x" + "**".repeat(5_000),
    "[a](http://x) ".repeat(big / 14),
  ]) assert.ok(Array.isArray(parseMarkdown(s)));
  assert.ok(Date.now() - t0 < 20_000, "trop lent");
});

const inlOf = (src: string): Inline[] => (parseMarkdown(src)[0] as { inl: Inline[] }).inl;
const strong = (...children: Inline[]): Inline => ({ t: "strong", children });
const em = (...children: Inline[]): Inline => ({ t: "em", children });
const code = (v: string): Inline => ({ t: "code", v });
const link = (href: string, ...children: Inline[]): Inline => ({ t: "link", href, children });

test("**gras** et __gras__ donnent du fort, *it* et _it_ de l'italique", () => {
  assert.deepEqual(inlOf("a **gras** b"), [...tx("a "), strong(...tx("gras")), ...tx(" b")]);
  assert.deepEqual(inlOf("__gras__"), [strong(...tx("gras"))]);
  assert.deepEqual(inlOf("a *it* b"), [...tx("a "), em(...tx("it")), ...tx(" b")]);
  assert.deepEqual(inlOf("_it_"), [em(...tx("it"))]);
  assert.deepEqual(inlOf("**a *b* c**"), [strong(...tx("a "), em(...tx("b")), ...tx(" c"))]);
  assert.deepEqual(inlOf("*a **b** c*"), [em(...tx("a "), strong(...tx("b")), ...tx(" c"))]);
  assert.deepEqual(inlOf("_a _b_ c_"), [em(...tx("a "), em(...tx("b")), ...tx(" c"))]);
  assert.deepEqual(inlOf("***x***"), [strong(em(...tx("x")))]);
});

test("les soulignés au milieu d'un mot restent du texte, comme une étoile entourée d'espaces", () => {
  assert.deepEqual(inlOf("snake_case_name"), tx("snake_case_name"));
  assert.deepEqual(inlOf("__init__ et a__b__c"), [strong(...tx("init")), ...tx(" et a__b__c")]);
  assert.deepEqual(inlOf("2 * 3 * 4"), tx("2 * 3 * 4"));
  assert.deepEqual(inlOf("a_ b _c"), tx("a_ b _c"));
});

test("le code en ligne garde son contenu mot pour mot, sans marque ni HTML interprétés", () => {
  assert.deepEqual(inlOf("`a **b** <i>`"), [code("a **b** <i>")]);
  assert.deepEqual(inlOf("x `a` y `b`"), [...tx("x "), code("a"), ...tx(" y "), code("b")]);
  assert.deepEqual(inlOf("``a ` b``"), [code("a ` b")]);
  assert.deepEqual(inlOf("`non fermé"), tx("`non fermé"));
  assert.deepEqual(inlOf("`[a](https://x.y)`"), [code("[a](https://x.y)")]);
});

test("un lien http(s) garde son adresse et son texte en enfants, casse du schéma libre", () => {
  assert.deepEqual(inlOf("voir [doc](https://x.y/a?b=1) ici"), [...tx("voir "), link("https://x.y/a?b=1", ...tx("doc")), ...tx(" ici")]);
  assert.deepEqual(inlOf("[x](HTTP://X)"), [link("HTTP://X", ...tx("x"))]);
  assert.deepEqual(inlOf("[x](http://a.b)"), [link("http://a.b", ...tx("x"))]);
  assert.deepEqual(inlOf("[le **gras** `c`](https://x.y)"), [link("https://x.y", ...tx("le "), strong(...tx("gras")), ...tx(" "), code("c"))]);
});

test("un lien qui n'est pas http(s) reste le texte source, jamais cliquable", () => {
  for (const src of [
    "[x](javascript:alert(1))",
    "[x](data:text/html,<script>alert(1)</script>)",
    "[x](/relative)",
    "[x](  jAvAsCrIpT:alert(1))",
    "[x](//evil.example/a)",
    "[x](ftp://a.b)",
    "[x](mailto:a@b.c)",
    "[x](https://)",
    "[x](https://a b)",
    "[x](java\tscript:alert(1))",
    "[x](https:javascript:alert(1))",
    "[x]()",
  ]) {
    const inl = inlOf(src);
    assert.ok(!JSON.stringify(inl).includes('"link"'), src);
    assert.deepEqual(inl, tx(src), src);
  }
});

test("une marque ou un lien non fermé reste littéral", () => {
  assert.deepEqual(inlOf("**a"), tx("**a"));
  assert.deepEqual(inlOf("a **b"), tx("a **b"));
  assert.deepEqual(inlOf("*a"), tx("*a"));
  assert.deepEqual(inlOf("[a]("), tx("[a]("));
  assert.deepEqual(inlOf("[a](https://x"), tx("[a](https://x"));
  assert.deepEqual(inlOf("[a"), tx("[a"));
  assert.deepEqual(inlOf("[a] (https://x.y)"), tx("[a] (https://x.y)"));
  assert.deepEqual(inlOf("**a*"), [...tx("*"), em(...tx("a"))]);
});

test("les marques marchent dans les titres, les items, les sous-items, les cellules et les citations", () => {
  const b = strong(...tx("b"));
  assert.deepEqual(parseMarkdown("## un **b**"), [{ t: "h", level: 2, inl: [...tx("un "), b] }]);
  assert.deepEqual(parseMarkdown("- **b**\n  suite `c`\n  - *i*"), [
    { t: "ul", items: [{ inl: [b, ...tx(" suite "), code("c")], sub: { t: "ul", items: [{ inl: [em(...tx("i"))] }] } }] },
  ]);
  assert.deepEqual(parseMarkdown("1. **b**\n   - [l](https://x.y)"), [
    { t: "ol", start: 1, items: [{ inl: [b], sub: { t: "ul", items: [{ inl: [link("https://x.y", ...tx("l"))] }] } }] },
  ]);
  assert.deepEqual(parseMarkdown("| **a** | `b` |\n|---|---|\n| [l](https://x.y) | _i_ |"), [
    {
      t: "table",
      head: [[strong(...tx("a"))], [code("b")]],
      rows: [[[link("https://x.y", ...tx("l"))], [em(...tx("i"))]]],
      align: [null, null],
    },
  ]);
  assert.deepEqual(parseMarkdown("> un **b**"), [{ t: "quote", blocks: [{ t: "p", inl: [...tx("un "), b] }] }]);
});

test("une marque ne traverse pas les paragraphes, un bloc de code reste littéral", () => {
  assert.deepEqual(parseMarkdown("**a\n\nb**"), [{ t: "p", inl: tx("**a") }, { t: "p", inl: tx("b**") }]);
  assert.deepEqual(parseMarkdown("```\n**a** [x](https://y.z)\n```"), [{ t: "code", lang: "", text: "**a** [x](https://y.z)" }]);
});

test("l'imbrication des marques est bornée : au-delà, le texte reste littéral, sans lever", () => {
  let src = "x";
  for (let k = 0; k < 40; k++) src = k % 2 ? `**a ${src} a**` : `_a ${src} a_`;
  const depthOf = (inl: Inline[]): number => Math.max(0, ...inl.map((i) => ("children" in i ? 1 + depthOf(i.children) : 0)));
  const inl = inlOf(src);
  assert.ok(depthOf(inl) <= 8, String(depthOf(inl)));
  assert.ok(depthOf(inl) >= 3);
  assert.ok(JSON.stringify(inl).includes("x"));
});
