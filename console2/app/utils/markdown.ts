// Markdown minimal des livrables (onglet Livrables) : le texte du fichier devient une liste de blocs, que le composant dessine avec des nœuds
// Vue (balises fixes, texte en enfant : jamais de v-html, le HTML du fichier reste du texte). Pur, sans Vue ni Nuxt, jamais d'exception.
// Les blocs et les inlines sont des unions étiquetées par `t` : on en ajoute (code, listes, tableaux, citation, filet ; gras, italique,
// code, lien) en étendant l'union et le parseur, sans toucher à ce qui existe. Les blocs à contenu portent leurs inlines dans `inl`.

export type Inline = { t: "text"; v: string };
export type HeadingLevel = 1 | 2 | 3 | 4 | 5 | 6;
export type Block =
  | { t: "h"; level: HeadingLevel; inl: Inline[] }
  | { t: "p"; inl: Inline[] };

/** Vrai pour un nom de fichier en `.md`, casse libre (`a.md.txt` et `md` ne le sont pas). */
export const isMarkdown = (name: string): boolean => /\.md$/i.test(name);

const HEADING = /^(#{1,6})[ \t]+(.*)$/;   // 1 à 6 dièses puis une espace : sept dièses ou `#texte` restent du texte
const inlines = (text: string): Inline[] => [{ t: "text", v: text }];

/** Découpe le texte en blocs. Lignes vides = séparation ; les lignes d'un paragraphe sont jointes par une espace. */
export function parseMarkdown(src: string): Block[] {
  const blocks: Block[] = [];
  let para: string[] = [];
  const flush = () => {
    if (para.length) blocks.push({ t: "p", inl: inlines(para.join(" ")) });
    para = [];
  };
  for (const raw of String(src ?? "").split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) { flush(); continue; }
    const m = HEADING.exec(line);
    if (m) {
      flush();
      blocks.push({ t: "h", level: m[1]!.length as HeadingLevel, inl: inlines(m[2]!.trim()) });
    } else para.push(line);
  }
  flush();
  return blocks;
}
