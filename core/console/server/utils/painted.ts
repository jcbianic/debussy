// A page is painted, then its script starts. What the server drew can be read as it stands, but a module named in the head is evaluated as the document ends, before the browser's
// first frame: evaluating it, then beginning to hydrate, held back a page that was there. It is fetched as early as before (Nuxt's `modulepreload`). Used by plugins/painted.ts;
// tested by `pnpm test`, and on Nuxt's own tag by `e2e/ssr-reads.e2e.test.mjs`.

const SCRIPT = /<script type="module" src="([^"]+)" crossorigin><\/script>/g;

/** After the first frame, or half a second in a tab that is given none, a hidden one: a module asked for twice starts once. */
const after = (src: string) => `<script type="module">const start=()=>import("${src}");requestAnimationFrame(()=>setTimeout(start));setTimeout(start,500)</script>`;

/** The head of a page, its script started once its first frame is painted. */
export const paintedFirst = (head: readonly string[]): string[] => head.map((tags) => tags.replace(SCRIPT, (_, src: string) => after(src)));
