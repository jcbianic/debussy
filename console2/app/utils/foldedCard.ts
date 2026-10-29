// Carte repliée du board : ce que montre la ligne, et ce que garde le détail déplié.
// Le nom ouvre la carte ; l'identifiant n'est jamais dans la ligne, mais en tête du détail.
// Sans nom, la ligne se rabat sur l'identifiant pour rester lisible.
export type FoldedCardParts = {
  summary: { label: string };
  detail: { id: string; title: string };
};

export function foldedCardParts(card: { task: string; title?: string }): FoldedCardParts {
  const title = card.title?.trim() ?? "";
  return { summary: { label: title || card.task }, detail: { id: card.task, title } };
}
