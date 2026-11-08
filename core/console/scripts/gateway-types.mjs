// Les types de la passerelle, générés depuis son OpenAPI (gateway.openapi.json, écrit par `debussy_gateway.openapi`) : la console
// n'écrit jamais à la main la forme d'une vue. `pnpm gen:gateway` réécrit le document puis ce fichier ; un test de chaque côté échoue
// tant que l'un des deux est en retard (core/tests/test_console_types.py, app/utils/gateway.gen.test.ts).
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const DOCUMENT = resolve(ROOT, "gateway.openapi.json");
export const TYPES = resolve(ROOT, "app/utils/gateway.gen.ts");

const BANNER = `// Généré par \`pnpm gen:gateway\` depuis gateway.openapi.json (l'OpenAPI de la passerelle) : ne pas modifier à la main.
// Les briques en tirent leurs types (layers/<brique>/app/utils/*.ts : \`type X = Schemas["X"]\`).
`;

/** Le fichier des types pour ce document OpenAPI. */
export async function render(document) {
  const ast = await openapiTS(document, { exportType: true, alphabetize: true, defaultNonNullable: false });
  return `${BANNER}${astToString(ast)}\nexport type Schemas = components["schemas"];\n`;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  writeFileSync(TYPES, await render(JSON.parse(readFileSync(DOCUMENT, "utf-8"))));
}
