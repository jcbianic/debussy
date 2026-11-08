// Ce que le cœur sert, lu dans le snapshot. Deux règles, selon l'âge de la fonctionnalité (ADR 0012) :
// - `hasFeature` : une fonctionnalité d'avant `Snapshot.features` est servie si elle est absente de `unavailable` ;
// - `providesFeature` : une fonctionnalité née après (les Réglages) n'est servie que si `features` la nomme. Un cœur plus ancien
//   ne la connaît pas et ne la met pas dans `unavailable` : seule une déclaration positive vaut.
import type { FutureFeature, Snapshot } from "../../contract/contract.ts";

export const hasFeature = (snapshot: Snapshot | null | undefined, feature: FutureFeature): boolean => !!snapshot && !snapshot.unavailable.includes(feature);

export const providesFeature = (snapshot: Snapshot | null | undefined, feature: string): boolean => snapshot?.features?.includes(feature) ?? false;
