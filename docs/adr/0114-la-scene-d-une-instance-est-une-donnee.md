# ADR 0114 — La scène d'une instance est une donnée dans le vocabulaire du rideau

**Statut** : proposé (2026-12-03, Farrenc), carte 317 de l'instance medicis, « un écran d'attente propre à chaque instance ». Construit aux
tickets T1 à T5 de la carte. Amende l'ADR 0104 D1 (la coque porte l'écran d'attente de l'instance).

## Le contexte

L'écran d'attente de la console (le rideau, ADR 0014, carte 132) est le même pour toutes les instances : le lac *Clair de lune* et le mot
« Debussy ». Le Directeur ne voit pas quelle instance il rejoint ni quelle version tourne, et il ne peut pas calmer ou retirer le décor. La
carte 317 laisse l'instance déclarer sa propre scène, sans lui ouvrir la console : la scène est dessinée par un skill, lue par le cœur, et
injectée dans la page. Il faut donc un format assez petit pour qu'on puisse le **refuser** plutôt que l'assainir.

## Les décisions

**D1. La scène est un fichier du dépôt de l'instance**, nommé par `[instance] curtain = "chemin relatif"` dans `debussy.toml`. Elle est relue à
chaque demande, sans redémarrage, et servie par `GET /instance/curtain`, derrière la porte du Directeur (ADR 0107).

**D2. Le format est une liste blanche de lignes.** Le fichier est en UTF-8 ASCII, pèse 512 Kio au plus et contient 32 calques au plus. Une ligne
est un calque ; une ligne vide est ignorée.

```
<svg class="curtain__layer[ curtain__layer--MOD]*" viewBox="X Y W H" style="--sk-x:X;--sk-y:Y;--sk-w:W;--sk-h:H[;--sk-period:S][;--sk-at:S]" aria-hidden="true">PATH*</svg>
PATH := <path class="curtain__ROLE" d="D"/>  |  <path style="fill:url(#curtain-dROLE-L)" d="D"/>
ROLE := night|haze|ink|shine|moon|accent|star|sea      L := 1..15      D := [Mmhvz0-9 .-]+
MOD  := rise|fade  (entrée)   frame|rest|twinkle|drift|shoot|bob  (boucle ; une au plus ; `rest` seulement avec `frame`)   life  (drapeau, avec tout mouvement ou seul : la vie de la scène, cachée quand le lac est vide)
X Y W H : entiers dans le monde 480×432 (W ≤ 960 pour `drift`)   S : secondes, 0.2 à 60 pour period, 0 à 60 pour at ; `frame` exige period et at, `twinkle` period
```

Tout le reste est refusé : `<script>`, `foreignObject`, `on*`, `href`, `url()` autre que `#curtain-d…`, `&` sous toutes ses formes, `<!`
(DOCTYPE, entités, commentaires, CDATA), `<style>`, une propriété de style inconnue, un rôle ou un mouvement inconnu, un nombre non entier. Un
seul `fade` se combine, avec `frame` : c'est le reflet du lac, qui liste deux animations.

**D3. Le cœur valide et réémet.** Chaque ligne doit correspondre **entièrement** à une forme connue. Un fichier qui ne passe pas est refusé en
entier (`BAD_CURTAIN`, avec la ligne et la raison), sans jamais être nettoyé à moitié, et la console dessine le lac. Le texte servi est
**réémis** à partir de ce que la grammaire a lu, jamais copié du fichier. La grammaire est le module profond : `instance/curtain.py`, une
fonction en entrée, et derrière elle toute la sécurité et tout le style.

**D4. La console revérifie la forme avant de dessiner.** La coque garde la scène dans le navigateur et la relit ligne à ligne (`sceneOr`) avant
de l'injecter. C'est une défense en profondeur sur ce qu'elle garde, au même titre que `paletteHead` revérifie une couleur.

**D5. Ce que la scène ne porte pas** : les couleurs (des rôles seulement ; « reprendre les couleurs de l'instance » veut dire choisir les rôles
qui s'en approchent), les motifs de tramage (8 rôles × 15 niveaux, une règle de Bayer fixe, dans la coque), le nom de l'instance, le mot
« debussy », le CSS, et tout mouvement qui ne passe pas par un modificateur. Une scène n'apporte donc ni `<defs>`, ni `<pattern>`, ni
`<symbol>`.

## Les options écartées

- **Une iframe en bac à sable** : isole, mais coupe la scène du CSS du rideau (rôles, mouvements, mode) et alourdit le démarrage à froid.
- **Du HTML ou du CSS libre** : la surface d'attaque est celle de la page entière ; rien à vérifier au sens d'une grammaire.
- **Du SVG libre assaini par un parseur XML** : la console injecte en `v-html`, qui lit le texte comme du HTML. Un parseur XML côté Python lirait
  autre chose : ce différentiel entre parseurs est la faille classique des assainisseurs. Avec une liste blanche de lignes entières, les deux
  lectures coïncident par construction.
- **La scène dans le bundle de la console** : elle ne serait plus celle de l'instance, et changerait avec une version de Debussy.

## Les gardes

- `test_instance_curtain.py` et son jeu hostile ;
- le lac lu par la grammaire Python (parité JS/Python) ;
- `scene.test.mjs` ;
- `curtain.test.ts` (`sceneOr`).
