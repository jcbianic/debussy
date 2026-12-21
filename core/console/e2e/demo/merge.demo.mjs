// Demo walk of the merge of a pull request from the card: what the Diff tab shows around « Fusionner » on each state, at the head of the repository and beside the pull request's link in its artifact's tab. Plays on a throwaway instance of `E2E_CORE`; the base knows no recipe on a link and refuses it, so before the board is written without it and the Diff has no button.
// The world: a board with a local repository (a branch per pull request, no network), a link type `pull` citing the recipe `fusion`, a fake `gh` reading `<runtime>/pulls.json`, and a recipe that fails (fifteen lines of conflict) while the file `fail` exists, else merges. A second card's agent is held until the walk ends.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

const BOARD = "fusion";   // an id of the emitted form (6 characters), adopted below
const AFTER = process.env.E2E_SIDE === "after";
const REPO = "https://github.com/acme/app/pull";
const [FIRST, SECOND] = [`${REPO}/18`, `${REPO}/19`];

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

const boardToml = (command) => `[board]
name = "Fusion"
${AFTER ? `[[recipes]]
id = "fusion"
label = "Fusion de la PR"
run = "${command}"
` : ""}[[repositories]]
id = "app"
repository = "acme/app"
default = true
[[types]]
id = "work"
label = "Travail"
handler = "card-handler"
[[types.artifacts]]
id = "pull"
label = "La PR"
form = "link"
${AFTER ? 'recipe = "fusion"\n' : ""}[[states]]
id = "review"
label = "En revue"
`;

const script = (fixtures, runtime) => `#!/bin/sh
dir="${fixtures}"
echo "Fetching origin"
echo "From https://github.com/acme/app"
echo " * branch            main       -> FETCH_HEAD"
echo "Checking mergeability of $1 (#$2)"
sleep 4
if [ -e "$dir/fail" ]; then
  echo "Auto-merging core/domain/debussy/card/service.py"
  echo "CONFLICT (content): Merge conflict in core/domain/debussy/card/service.py"
  echo "Auto-merging core/console/layers/card/app/components/card/Changes.vue"
  echo "CONFLICT (content): Merge conflict in core/console/layers/card/app/components/card/Changes.vue"
  echo "Auto-merging core/gateway/debussy_gateway/card.py"
  echo "CONFLICT (add/add): Merge conflict in core/domain/tests/test_card_merge.py"
  echo "Automatic merge failed; fix conflicts and then commit the result."
  echo "" >&2
  echo "X Pull request #$2 is not mergeable: the merge commit cannot be cleanly created." >&2
  echo "  To have the pull request merged after all conflicts are resolved, rebase" >&2
  echo "  the branch on main and push it again." >&2
  echo "Error: gh pr merge $1 exited with status 1" >&2
  exit 1
fi
echo "Merging pull request #$2 (squash)"
echo "Merged pull request #$2"
echo "Deleting branch feature-$2"
python3 - "${runtime}/pulls.json" "$1" <<'PY'
import json, sys
path, url = sys.argv[1:]
pulls = json.load(open(path))
pulls[url]["state"] = "MERGED"
json.dump(pulls, open(path, "w"))
PY
echo "Done"
`;

test("the merge of a pull request, from the Diff tab of its card", { timeout: 600_000 }, async () => {
  const runtime = join(dirname(instance.instance), "runtime");
  folder = mkdtempSync(join("/tmp", "demo-"));   // a short path: the recipe's command is shown to the Director
  const mergeSh = join(folder, "gh-merge.sh");
  writeFileSync(mergeSh, script(folder, runtime));
  chmodSync(mergeSh, 0o755);
  writeFileSync(join(folder, "fail"), "");   // the first attempt fails: removed before the second
  const hold = join(folder, "hold");   // the agent of the second card works until this file exists

  mkdirSync(join(instance.instance, "boards"));
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), boardToml(`sh ${mergeSh} {url} {number}`));
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));

  const clone = join(runtime, "clones", BOARD);
  const git = (...args) => execFileSync("git", ["-c", "user.name=demo", "-c", "user.email=demo@example.org", "-c", "commit.gpgsign=false", ...args], { cwd: clone, encoding: "utf8" });
  const write = (file, text) => { mkdirSync(dirname(join(clone, file)), { recursive: true }); writeFileSync(join(clone, file), text); };
  mkdirSync(clone, { recursive: true });
  git("init", "-q", "-b", "main");
  write("board.py", "def cards(board):\n    return list(board)\n");
  git("add", "-A"); git("commit", "-qm", "base");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main");
  for (const n of [18, 19]) {
    git("checkout", "-q", "-b", `feature-${n}`, "main");
    write("board.py", `def cards(board):\n    return sorted(board, key=lambda c: c.id)  # ${n}\n`);
    git("add", "-A"); git("commit", "-qm", `Sort the cards of a board (${n})`);
  }
  git("checkout", "-q", "main");
  writeFileSync(join(runtime, "pulls.json"), JSON.stringify({
    [FIRST]: { state: "OPEN", title: "Trier les cartes d'un tableau", head: "feature-18", base: "main" },
    [SECOND]: { state: "OPEN", title: "Trier les cartes d'un autre tableau", head: "feature-19", base: "main" },
  }));

  const made = (title, ...more) => String(JSON.parse(instance.debussy("card", "create", "--board", BOARD, "--type", "work", "--title", title, ...more, "--json").stdout).id);
  const first = made("Trier les cartes d'un tableau");
  const second = made("Trier les cartes d'un autre tableau", "--brief", `Travaille sur la carte. [tenu:${hold}]`);
  for (const [id, url] of [[first, FIRST], [second, SECOND]]) {
    const deposit = instance.debussy("card", "artifact", "--id", id, "--type", "pull", "--url", url);
    assert.equal(deposit.status, 0, deposit.stderr);
  }

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1400, height: 900 } });
  await instance.signIn(context);
  const page = await context.newPage();
  const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const visit = async (id) => { await page.goto(`${instance.url}/cards/${id}?vue=diff`); await hydrated(); await page.locator("[data-test=card-repo-pulls], [data-test=card-change]").first().waitFor(); };
  const button = page.locator("[data-test=card-merge]");
  const rested = async () => {
    for (let i = 0; i < 100; i++) {
      await visit(first);
      if (await button.count() && (await button.getAttribute("aria-disabled")) === null) return;
      await page.waitForTimeout(500);
    }
    throw new Error("the first card's agent never came to rest");
  };

  const links = async (id) => { await page.goto(`${instance.url}/cards/${id}?vue=pull`); await hydrated(); await page.locator("[data-test=card-link-list]").waitFor(); await page.locator("[data-test=card-link-state]").waitFor(); };

  if (!AFTER) {
    await visit(first);
    assert.equal(await button.count(), 0);
    await links(first);
    assert.equal(await button.count(), 0);
    await demoShot(page, { key: "merge-link", description: "L'onglet La PR d'une carte : le lien de la PR ouverte", expect: "Avant, le lien n'a aucun bouton Fusionner." });
    await demoShot(page, { key: "merge-button", description: "L'onglet Diff d'une carte qui porte une PR ouverte", expect: "Avant, aucun bouton Fusionner : la PR se fusionne hors de la console." });
    return;
  }

  await rested();
  await demoShot(page, { key: "merge-button", description: "Le bouton « Fusionner » de la tête du dépôt, la PR ouverte et la carte au repos", expect: "Le bouton est actif, avant toute confirmation." });

  await links(first);
  await button.waitFor();
  assert.equal(await page.locator("[data-test=card-link-list] [data-test=card-merge]").count(), 1);
  await demoShot(page, { key: "merge-link", description: "L'onglet La PR de la carte : le bouton « Fusionner » à côté du lien de la PR ouverte", expect: "Le bouton, le même que celui de l'onglet Changements, est à côté du lien de la PR ; il demande la même confirmation." });

  await visit(first);
  await button.click();
  await page.locator("[data-test=card-merge-pop]").waitFor();
  assert.match(await page.locator("[data-test=card-merge-command]").innerText(), /gh-merge\.sh .*\/pull\/18 18/);
  await demoShot(page, { key: "merge-confirm", description: "La confirmation : #18, son titre, la base, la commande du board", expect: "Une feuille sous le bouton montre la PR, sa base et la commande en mono ; le focus est sur « Fusionner #18 »." });

  await page.click("[data-test=card-merge-go]");
  await page.locator("[data-test=card-merge][aria-busy=true]").waitFor();
  await demoShot(page, { key: "merge-running", description: "La fusion en cours", expect: "Le bouton dit « Fusion… » avec une icône fixe et reste atténué pendant que la recette tourne." });

  await page.locator("[data-test=card-merge-failure]").waitFor({ timeout: 60_000 });
  assert.match(await page.locator("[data-test=card-merge-failure]").innerText(), /CONFLICT/);
  await page.locator("[data-test=card-merge-failure]").scrollIntoViewIfNeeded();
  await page.locator("[data-test=card-merge-failure] pre").evaluate((el) => { el.scrollTop = el.scrollHeight; });   // the end of the output, where the error is
  await demoShot(page, { key: "merge-failed", description: "L'échec : le bloc sous la tête du dépôt", expect: "Le bloc dit « Fusion en échec », le code 1, qui l'a demandée, la fin de la sortie (une quinzaine de lignes) et « Réessayer »." });

  rmSync(join(folder, "fail"));
  await page.click("[data-test=card-merge-retry]");
  await page.locator("[data-test=card-merge-pop]").waitFor();
  await page.click("[data-test=card-merge-go]");
  await page.locator("[data-test=card-merge-root]").waitFor({ state: "detached", timeout: 60_000 });
  await page.goto(`${instance.url}/cards/${first}?vue=journal`);
  await hydrated();
  await page.getByText(/PR #18 fusionnée par/).first().waitFor({ timeout: 30_000 });
  await demoShot(page, { key: "merge-merged", description: "Le succès : la ligne du fil de la carte", expect: "Le fil porte la ligne « PR #18 fusionnée par … (code 0) »." });

  await visit(second);
  await page.locator("[data-test=card-merge-why]").waitFor({ timeout: 30_000 });
  assert.equal(await button.getAttribute("aria-disabled"), "true");
  await demoShot(page, { key: "merge-blocked", description: "Une carte dont l'agent travaille : le bouton atténué", expect: "Le bouton est atténué, avec la mention « agent actif » à côté ; il se rallume quand l'agent s'arrête." });
  writeFileSync(hold, "");   // the agent may end
  assert.ok(existsSync(hold));
});
