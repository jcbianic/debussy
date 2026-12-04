import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import type { InstanceRepository } from "./instance.ts";
import { repositoryAria, repositoryPosition, repositoryTone } from "./instanceRepository.ts";

const repo = (o: Partial<InstanceRepository> = {}): InstanceRepository => ({
  state: "tracked", folder: "/m", commit: "7afe0e8", branch: "main", upstream: "origin/main", behind: 0, ahead: 0, modified: 0, incoming: [], command: "", fetched_at: "", checked_at: "", failed: false, read_at: "", gap: "", ...o,
});

test("343:C3 the tone: behind and both warn, ahead alone is neutral, no gap none", () => {
  assert.equal(repositoryTone(repo({ gap: "behind" })), "warn");
  assert.equal(repositoryTone(repo({ gap: "both" })), "warn");
  assert.equal(repositoryTone(repo({ gap: "ahead" })), "neutral");
  assert.equal(repositoryTone(repo()), null);
});

test("343:C1 the aria label and the rail's position say the figures, the non-zero ones", () => {
  assert.equal(repositoryAria(repo({ gap: "both", behind: 3, ahead: 1 }), tongueOf("fr")), "Dépôt de l'instance : 3 commits à tirer, 1 non poussé");
  assert.equal(repositoryAria(repo({ gap: "behind", behind: 1 }), tongueOf("fr")), "Dépôt de l'instance : 1 commit à tirer");
  assert.equal(repositoryPosition(repo({ gap: "both", behind: 3, ahead: 1 }), tongueOf("fr")), "↓3 à tirer · ↑1 non poussé");
  assert.equal(repositoryPosition(repo(), tongueOf("fr")), "À jour");
});
