import { createRequire } from "node:module";
export const { chromium } = createRequire(import.meta.url)("/opt/node-tools/node_modules/playwright");
