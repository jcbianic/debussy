// Ce que le cœur sert et accepte, pour la présentation : des questions oui/non (`has`, `can`, `provides`, `live`) et le snapshot en lecture.
// Aucun envoi, aucune lecture au cœur : les composants n'appellent jamais `useGateway` eux-mêmes.
export function useCapabilities() {
  const { has, can, provides, live, snapshot } = useGateway();
  return { has, can, provides, live, snapshot };
}
