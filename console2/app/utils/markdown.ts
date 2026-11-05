// Markdown minimal des livrables (onglet Livrables) : le texte du fichier devient une liste de blocs, que le composant dessine avec des nœuds
// Vue (balises fixes, texte en enfant : jamais de v-html, le HTML du fichier reste du texte). Pur, sans Vue ni Nuxt, jamais d'exception.
// Les blocs et les inlines sont des unions étiquetées par `t` : on en ajoute (gras, italique, code, lien) en étendant l'union et le parseur,
// sans toucher à ce qui existe. Les blocs à contenu portent leurs inlines dans `inl` (cellules et items compris).
// Limites assumées : pas de code indenté ni de HTML ; une citation ne continue pas « paresseusement » sans `>` ; dans une liste, tout ce qui
// est indenté est du texte (pas de bloc de code dans un item) ; une sous-liste n'a qu'un niveau, les niveaux plus profonds sont aplatis dedans ;
// les citations imbriquées s'arrêtent à MAX_DEPTH niveaux (le reste est du texte), pour que l'analyse reste totale.

export type Inline = { t: "text"; v: string };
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
const inlines = (text: string): Inline[] => [{ t: "text", v: text }];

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
  const append = (target: { inl: Inline[] }, text: string) => {
    const head = target.inl[0]!;
    head.v = head.v ? `${head.v} ${text}` : text;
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
        const si: SubItem = { inl: inlines(mk.text) };
        sub.items.push(si);
        last = si;
      } else if (mk.ordered === first.ordered) {
        cur = { inl: inlines(mk.text) };
        items.push(cur);
        last = cur;
      } else break;
    } else if (indentOf(raw) >= base + 2 && last) append(last, t);
    else break;
    j++;
  }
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
