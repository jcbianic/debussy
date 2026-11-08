// Markdown minimal des livrables (onglet Livrables) : le texte du fichier devient une liste de blocs, que le composant dessine avec des nœuds
// Vue (balises fixes, texte en enfant : jamais de v-html, le HTML du fichier reste du texte). Pur, sans Vue ni Nuxt, jamais d'exception.
// Les blocs et les inlines sont des unions étiquetées par `t` : on en ajoute en étendant l'union et le parseur, sans toucher à ce qui existe.
// Les blocs à contenu portent leurs inlines dans `inl` (cellules et items compris). Les inlines sont du texte, du gras (`**` `__`), de
// l'italique (`*` `_`), du code (`` ` ``, contenu littéral) et des liens `[texte](url)` ; un lien n'est gardé que si l'adresse est http(s), sinon
// la source reste du texte. Une marque non fermée reste littérale ; un `_` au milieu d'un mot n'est pas une marque. L'analyse des inlines a un
// budget de caractères parcourus (proportionnel à la longueur) et une profondeur bornée : une ligne pathologique reste du texte, jamais lente.
// Limites assumées : pas de code indenté ni de HTML ; une citation ne continue pas « paresseusement » sans `>` ; dans une liste, tout ce qui
// est indenté est du texte (pas de bloc de code dans un item) ; une sous-liste n'a qu'un niveau, les niveaux plus profonds sont aplatis dedans ;
// les citations imbriquées s'arrêtent à MAX_DEPTH niveaux (le reste est du texte), pour que l'analyse reste totale.

export type Inline =
  | { t: "text"; v: string }
  | { t: "strong"; children: Inline[] }
  | { t: "em"; children: Inline[] }
  | { t: "code"; v: string }
  | { t: "link"; href: string; children: Inline[] };
export type HeadingLevel = 1 | 2 | 3 | 4 | 5 | 6;
export type Align = null | "left" | "center" | "right";
export type SubItem = { inl: Inline[] };
export type SubList = { t: "ul"; items: SubItem[] } | { t: "ol"; start: number; items: SubItem[] };
export type ListItem = { inl: Inline[]; sub?: SubList };
export type Block =
  | { t: "h"; level: HeadingLevel; inl: Inline[] }
  | { t: "p"; inl: Inline[] }
  | { t: "code"; lang: string; text: string }
  | { t: "ul"; items: ListItem[] }
  | { t: "ol"; start: number; items: ListItem[] }
  | { t: "table"; head: Inline[][]; rows: Inline[][][]; align: Align[] }
  | { t: "quote"; blocks: Block[] }
  | { t: "hr" };

/** Vrai pour un nom de fichier en `.md`, casse libre (`a.md.txt` et `md` ne le sont pas). */
export const isMarkdown = (name: string): boolean => /\.md$/i.test(name);

const MAX_DEPTH = 8;
const HEADING = /^(#{1,6})[ \t]+(.*)$/;   // 1 à 6 dièses puis une espace : sept dièses ou `#texte` restent du texte
const MARKER = /^[ \t]*([-*+]|(\d{1,9})[.)])(?:[ \t]+(.*))?$/;   // puce ou numéro, puis une espace (ou rien : item vide)
const LANG = /^[\w+#.-]{1,32}$/;   // la langue d'une clôture n'est gardée que si c'est un simple mot
const SEPARATOR_CELL = /^:?-+:?$/;
const MAX_INLINE_DEPTH = 6;   // marques imbriquées : au-delà, le texte reste littéral
const HTTP_URL = /^https?:\/\/[^\s\x00-\x1f\x7f()<>"'\\]+$/i;   // seule adresse gardée dans un lien : http(s) avec au moins un caractère après le schéma

/** Vrai pour une adresse que l'on peut mettre dans un lien cliquable : http(s) seulement, sans blanc, parenthèse, guillemet ni chevron. */
export const isHttpUrl = (url: string): boolean => HTTP_URL.test(url);

const isSpace = (c: string | undefined): boolean => c === undefined || c === " " || (c <= " " ? true : c > "\x7f" && /\s/.test(c));
const isWord = (c: string | undefined): boolean => {
  if (c === undefined) return false;
  if (c < "\x80") return (c >= "a" && c <= "z") || (c >= "A" && c <= "Z") || (c >= "0" && c <= "9");
  return /[\p{L}\p{N}]/u.test(c);
};

/** Le prochain délimiteur fermant de `L` caractères `c` à partir de `from` ; -1 sinon. Les paires de même longueur ouvertes puis fermées entre-temps sont sautées. */
function findCloser(src: string, from: number, c: string, L: 1 | 2, bud: { n: number }): number {
  let k = from, open = 0;
  while (k < src.length) {
    const s = src.indexOf(c, k);
    if (s < 0) { bud.n -= src.length - k; return -1; }
    let e = s;
    while (src[e] === c) e++;
    bud.n -= e - k;
    if (bud.n < 0) return -1;
    const before = src[s - 1], after = src[e];
    if ((L === 2 ? e - s >= 2 : e - s === 1)) {
      const canClose = s > from && !isSpace(before) && (c === "*" || !isWord(after));
      const canOpen = !isSpace(after) && (c === "*" || !isWord(before));
      if (canClose && open === 0) return e - L;
      if (canClose) open--;
      else if (canOpen) open++;
    }
    k = e;
  }
  return -1;
}

/** Une marque (`*` ou `_`) qui s'ouvre en `i`, de longueur `L` : l'inline et l'indice qui suit sa fermeture ; null si elle ne se ferme pas. */
function markAt(src: string, i: number, L: 1 | 2, depth: number, noLink: boolean, bud: { n: number }): { node: Inline; next: number } | null {
  const c = src[i]!;
  if (isSpace(src[i + L])) return null;
  if (c === "_" && isWord(src[i - 1])) return null;
  const close = findCloser(src, i + L, c, L, bud);
  if (close < 0) return null;
  const children = parseInline(src.slice(i + L, close), depth + 1, noLink, bud);
  return { node: L === 2 ? { t: "strong", children } : { t: "em", children }, next: close + L };
}

/** Un lien `[texte](url)` qui s'ouvre en `i` ; null si ce n'en est pas un ou si l'adresse n'est pas http(s) (la source reste alors du texte). */
function linkAt(src: string, i: number, depth: number, bud: { n: number }): { node: Inline; next: number } | null {
  let k = i + 1, d = 1;
  for (; k < src.length; k++) {
    bud.n--;
    if (bud.n < 0) return null;
    const ch = src[k];
    if (ch === "[") d++;
    else if (ch === "]" && --d === 0) break;
  }
  if (k >= src.length || k === i + 1 || src[k + 1] !== "(") return null;
  const start = k + 2;
  let e = start;
  while (e < src.length && src[e] !== ")" && src[e] !== "(" && !/\s/.test(src[e]!)) e++;   // l'adresse s'arrête au premier blanc ou parenthèse : aucun balayage long
  bud.n -= e - start;
  if (src[e] !== ")") return null;
  const href = src.slice(start, e);
  if (!isHttpUrl(href)) return null;
  return { node: { t: "link", href, children: parseInline(src.slice(i + 1, k), depth + 1, true, bud) }, next: e + 1 };
}

/** Le texte d'une ligne en inlines : gras, italique, code, liens http(s) ; tout le reste est du texte. Jamais vide : un texte vide donne un texte vide. */
function parseInline(src: string, depth: number, noLink: boolean, bud: { n: number }): Inline[] {
  if (depth >= MAX_INLINE_DEPTH) return [{ t: "text", v: src }];
  const out: Inline[] = [];
  const text = (v: string) => {
    if (!v) return;
    const last = out[out.length - 1];
    if (last?.t === "text") last.v += v;
    else out.push({ t: "text", v });
  };
  let i = 0, from = 0;   // `from` : début du texte pas encore rendu
  const take = (node: Inline, at: number, next: number) => { text(src.slice(from, at)); out.push(node); i = from = next; };
  while (i < src.length) {
    const c = src[i]!;
    if (c === "`") {
      let n = 1;
      while (src[i + n] === "`") n++;
      let k = i + n, found = -1;
      while (found < 0 && k < src.length && bud.n >= 0) {
        const s = src.indexOf("`", k);
        if (s < 0) { bud.n -= src.length - k; break; }
        let e = s;
        while (src[e] === "`") e++;
        bud.n -= e - k;
        if (e - s === n) found = s;
        k = e;
      }
      if (found >= 0 && bud.n >= 0) take({ t: "code", v: src.slice(i + n, found) }, i, found + n);
      else i += n;   // pas de fermeture : la série de ` reste du texte, sans la rebalayer caractère par caractère
    } else if (c === "*" || c === "_") {
      let r = 1;
      while (src[i + r] === c) r++;
      const strong = r >= 2 ? markAt(src, i, 2, depth, noLink, bud) : null;
      if (strong) { take(strong.node, i, strong.next); continue; }
      const em = markAt(src, i + r - 1, 1, depth, noLink, bud);   // une série de `**` non fermée peut finir en `*` + italique
      if (em) { take(em.node, i + r - 1, em.next); continue; }
      i += r;
    } else if (c === "[" && !noLink) {
      const link = linkAt(src, i, depth, bud);
      if (link) take(link.node, i, link.next);
      else i++;
    } else i++;
  }
  text(src.slice(from));
  return out.length ? out : [{ t: "text", v: "" }];
}

/** Les inlines d'un texte : budget de parcours proportionnel à sa longueur. */
const inlines = (text: string): Inline[] => parseInline(text, 0, false, { n: 4 * text.length + 500 });

/** Largeur de l'indentation d'une ligne (une tabulation vaut 4). S'arrête au premier caractère qui n'est pas un blanc. */
function indentOf(s: string): number {
  let n = 0;
  for (const c of s) {
    if (c === " ") n++;
    else if (c === "\t") n += 4;
    else break;
  }
  return n;
}

/** Filet : au moins trois `-`, `*` ou `_` (un seul genre), espaces permises entre eux. `t` est déjà rogné. */
function isHr(t: string): boolean {
  const c = t[0];
  if (c !== "-" && c !== "*" && c !== "_") return false;
  let n = 0;
  for (const ch of t) {
    if (ch === c) n++;
    else if (ch !== " " && ch !== "\t") return false;
  }
  return n >= 3;
}

/** Ouverture de clôture de code (``` ou ~~~, trois ou plus) sur une ligne rognée ; null sinon. */
function fenceOf(t: string): { ch: string; len: number; lang: string } | null {
  const ch = t[0];
  if (ch !== "`" && ch !== "~") return null;
  let len = 0;
  while (t[len] === ch) len++;
  if (len < 3) return null;
  const info = t.slice(len).trim();
  if (ch === "`" && info.includes("`")) return null;   // ```code``` en ligne n'ouvre pas de bloc
  const word = info.split(/\s/, 1)[0] ?? "";
  return { ch, len, lang: LANG.test(word) ? word : "" };
}

type Marker = { indent: number; ordered: boolean; start: number; text: string };
function markerOf(raw: string): Marker | null {
  const m = MARKER.exec(raw);
  if (!m) return null;
  const ordered = m[2] !== undefined;
  return { indent: indentOf(raw), ordered, start: ordered ? Number(m[2]) : 1, text: (m[3] ?? "").trim() };
}

/** Les cellules d'une ligne de tableau : barres de bord facultatives, `\|` est une barre dans la cellule. */
function splitRow(line: string): string[] {
  let t = line.trim();
  if (t.startsWith("|")) t = t.slice(1);
  const cells: string[] = [];
  let cur = "";
  for (let k = 0; k < t.length; k++) {
    const c = t[k]!;
    if (c === "\\" && t[k + 1] === "|") { cur += "|"; k++; }
    else if (c === "|") { cells.push(cur.trim()); cur = ""; }
    else cur += c;
  }
  if (cur !== "" || cells.length === 0) cells.push(cur.trim());   // `a |` : la dernière barre ferme, elle n'ouvre pas une cellule
  return cells;
}

/** La ligne de séparation d'un tableau (`|---|:-:|`) donne les alignements ; null si ce n'en est pas une. */
function alignsOf(line: string): Align[] | null {
  if (!line.includes("|")) return null;
  const cells = splitRow(line);
  if (!cells.every((c) => SEPARATOR_CELL.test(c))) return null;
  return cells.map((c): Align => {
    const l = c.startsWith(":"), r = c.endsWith(":");
    return l && r ? "center" : l ? "left" : r ? "right" : null;
  });
}

const startsOtherBlock = (t: string): boolean => HEADING.test(t) || t.startsWith(">") || fenceOf(t) !== null;

/** Une liste qui commence à la ligne `i` : le bloc et l'indice de la première ligne qui n'en fait plus partie. */
function parseList(lines: string[], i: number): { block: Block; next: number } {
  const first = markerOf(lines[i]!)!;
  const base = first.indent;
  const items: ListItem[] = [];
  let cur: ListItem | null = null;
  let last: { inl: Inline[] } | null = null;   // l'item (ou le sous-item) qui reçoit les lignes de continuation
  const raws = new Map<{ inl: Inline[] }, string>();   // le texte brut de chaque item : les inlines ne sont lus qu'une fois les continuations jointes
  const append = (target: { inl: Inline[] }, text: string) => {
    const head = raws.get(target)!;
    raws.set(target, head ? `${head} ${text}` : text);
  };
  let j = i;
  while (j < lines.length) {
    const raw = lines[j]!;
    const t = raw.trim();
    if (!t) {
      // une ligne vide ne coupe la liste que si ce qui suit n'est ni un item ni une suite d'item
      let k = j + 1;
      while (k < lines.length && !lines[k]!.trim()) k++;
      if (k >= lines.length) break;
      const nx = lines[k]!;
      const mk = isHr(nx.trim()) ? null : markerOf(nx);
      const goes = mk ? mk.indent >= base + 2 || mk.ordered === first.ordered : indentOf(nx) >= base + 2;
      if (!goes) break;
      j = k;
      continue;
    }
    if (isHr(t)) break;
    const mk = markerOf(raw);
    if (mk) {
      if (mk.indent >= base + 2 && cur) {
        let sub: SubList | undefined = cur.sub;
        if (!sub) {
          sub = mk.ordered ? { t: "ol", start: mk.start, items: [] } : { t: "ul", items: [] };
          cur.sub = sub;
        }
        const si: SubItem = { inl: [] };
        raws.set(si, mk.text);
        sub.items.push(si);
        last = si;
      } else if (mk.ordered === first.ordered) {
        cur = { inl: [] };
        raws.set(cur, mk.text);
        items.push(cur);
        last = cur;
      } else break;
    } else if (indentOf(raw) >= base + 2 && last) append(last, t);
    else break;
    j++;
  }
  for (const [item, raw] of raws) item.inl = inlines(raw);
  return { block: first.ordered ? { t: "ol", start: first.start, items } : { t: "ul", items }, next: j };
}

function parseBlocks(lines: string[], depth: number): Block[] {
  const blocks: Block[] = [];
  let para: string[] = [];
  const flush = () => {
    if (para.length) blocks.push({ t: "p", inl: inlines(para.join(" ")) });
    para = [];
  };
  let i = 0;
  while (i < lines.length) {
    const raw = lines[i]!;
    const line = raw.trim();
    if (!line) { flush(); i++; continue; }

    const fence = fenceOf(line);
    if (fence) {
      flush();
      const body: string[] = [];
      i++;
      while (i < lines.length) {
        const t = lines[i]!.trim();
        if (t.length >= fence.len && t === fence.ch.repeat(t.length)) { i++; break; }   // la clôture fermante : même caractère, au moins aussi longue
        body.push(lines[i]!);
        i++;
      }
      blocks.push({ t: "code", lang: fence.lang, text: body.join("\n") });
      continue;
    }

    const m = HEADING.exec(line);
    if (m) {
      flush();
      blocks.push({ t: "h", level: m[1]!.length as HeadingLevel, inl: inlines(m[2]!.trim()) });
      i++;
      continue;
    }

    if (isHr(line)) { flush(); blocks.push({ t: "hr" }); i++; continue; }

    if (line.startsWith(">") && depth < MAX_DEPTH) {
      flush();
      const inner: string[] = [];
      while (i < lines.length && lines[i]!.trim().startsWith(">")) {
        const rest = lines[i]!.trim().slice(1);
        inner.push(rest.startsWith(" ") ? rest.slice(1) : rest);
        i++;
      }
      blocks.push({ t: "quote", blocks: parseBlocks(inner, depth + 1) });
      continue;
    }

    if (markerOf(raw)) {
      flush();
      const { block, next } = parseList(lines, i);
      blocks.push(block);
      i = next;
      continue;
    }

    const align = line.includes("|") && i + 1 < lines.length ? alignsOf(lines[i + 1]!) : null;
    const head = align ? splitRow(line) : null;
    if (align && head && head.length === align.length) {
      flush();
      const width = head.length;
      const rows: Inline[][][] = [];
      i += 2;
      while (i < lines.length) {
        const t = lines[i]!.trim();
        if (!t || !t.includes("|") || startsOtherBlock(t)) break;   // fin du tableau : ligne vide, ligne sans barre, autre bloc
        const cells = splitRow(t);
        rows.push(Array.from({ length: width }, (_, c) => inlines(cells[c] ?? "")));
        i++;
      }
      blocks.push({ t: "table", head: head.map(inlines), rows, align });
      continue;
    }

    para.push(line);
    i++;
  }
  flush();
  return blocks;
}

/** Découpe le texte en blocs. Lignes vides = séparation ; les lignes d'un paragraphe sont jointes par une espace. Ne lève jamais. */
export function parseMarkdown(src: string): Block[] {
  return parseBlocks(String(src ?? "").split(/\r?\n/), 0);
}
