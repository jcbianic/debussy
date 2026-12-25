// What index.ts reads in the sheet of the fonts, without Nuxt.
/** The file of each family that draws its Latin letters, upright: one for all its weights. */
export function latinFiles(sheet) {
  const files = {};
  for (const [, face] of sheet.matchAll(/@font-face\s*\{([^}]*)\}/g)) {
    const [name, file] = [/font-family:\s*['"]?([^;'"]+)/, /url\("([^"]+)"\)/].map((said) => said.exec(face)?.[1]);
    if (name && file && /unicode-range:\s*U\+0000-00FF/i.test(face) && !/font-style:\s*italic/.test(face)) files[name] = file;
  }
  return files;
}
