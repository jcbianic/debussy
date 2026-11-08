// Les types de la passerelle, générés depuis son OpenAPI (`debussy_gateway.openapi`) dans app/utils/gateway.gen.ts, qui n'est pas
// versionné : la console n'écrit jamais à la main la forme d'une vue. `pnpm typecheck` le régénère avant de vérifier ; `pnpm
// gen:gateway` seul, pour l'éditeur. Le build n'en a pas besoin (les types s'effacent).
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const document = JSON.parse(execFileSync("uv", ["run", "--quiet", "python", "-m", "debussy_gateway.openapi"], { cwd: ROOT, encoding: "utf-8" }));
const ast = await openapiTS(document, { exportType: true, alphabetize: true, defaultNonNullable: false });
const banner = "// Généré par `pnpm gen:gateway` depuis l'OpenAPI de la passerelle ; non versionné, ne pas modifier.\n";
writeFileSync(resolve(ROOT, "app/utils/gateway.gen.ts"), `${banner}${astToString(ast)}\nexport type Schemas = components["schemas"];\n`);
