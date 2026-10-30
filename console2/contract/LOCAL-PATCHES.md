# Écarts locaux au contrat vendu (Guildery)

`console2/contract/` est copié de `debussy@791c1b0` (« ne pas éditer ici »). Chaque écart local est listé ici, pour être proposé à Debussy
ou réappliqué lors d'un nouveau vendoring. Un fichier modifié le dit sur sa première ligne (« ÉCART LOCAL Guildery ») ; tests/test_console2_vendored.py
exige que cette liste et ces en-têtes concordent. Rien n'est écrit dans le dépôt de Debussy.

## 1. Verdict `later` (« Pas maintenant »), 2026-10-30, décision du Director

Fichier : `console2/contract/contract.ts` (première ligne, `VerdictKind`, `parseCommand` case `verdict`, `CommandKind`). Additif : aucune variante existante n'est modifiée.
Raison : la v1 de Guildery sait répondre « Pas maintenant » à une carte (`act("/api/proposal")` answer `later` : la carte reste à décider, « pas maintenant »,
elle ne sera pas reproposée avant d'expirer). Le contrat disait déjà évoluer par ajout de variantes de commande.
Limite : le contrat n'a aucun champ pour dire qu'une carte est « reportée » (`FramingView.status` : awaiting-verdict | validated | adjusting | rejected) :
la carte reste à `awaiting-verdict` ; le report se lit dans le fil de la carte (verdict), pas dans le snapshot.

```diff
-// Copié de debussy@791c1b0 (src/gateway/contract.ts), ne pas éditer ici.
+// Copié de debussy@791c1b0 (src/gateway/contract.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (verdict `later`).
@@ export type VerdictKind
-export type VerdictKind = "validate" | "adjust" | "reject";
+// ÉCART LOCAL Guildery (à proposer à Debussy) : `later` (« Pas maintenant ») ajouté. La v1 de Guildery le sait ; voir LOCAL-PATCHES.md.
+export type VerdictKind = "validate" | "adjust" | "reject" | "later";
@@ parseCommand, case "verdict"
-      if (c.verdict !== "validate" && c.verdict !== "adjust" && c.verdict !== "reject") throw new ContractError("verdict manquant ou inconnu", "verdict");
+      // ÉCART LOCAL Guildery : `later` accepté (LOCAL-PATCHES.md).
+      if (c.verdict !== "validate" && c.verdict !== "adjust" && c.verdict !== "reject" && c.verdict !== "later") throw new ContractError("verdict manquant ou inconnu", "verdict");
@@ CommandKind
-export type CommandKind = Command["kind"];
+// ÉCART LOCAL Guildery : `later` est annoncé dans `capabilities` (le verdict « Pas maintenant » n'est pas un `kind` de commande, LOCAL-PATCHES.md).
+export type CommandKind = Command["kind"] | "later";
```

Côté Debussy, une cœur qui ne connaît pas `later` répond `unsupported` ; une console qui ne connaît pas la capacité `later` n'offre pas le bouton.
