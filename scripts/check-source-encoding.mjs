import { readdir, readFile } from "node:fs/promises";
import { extname, join } from "node:path";

const decoder = new TextDecoder("utf-8", { fatal: true });
const extensions = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".json", ".css"]);

async function checkFile(path) {
  const bytes = await readFile(path);
  try {
    decoder.decode(bytes);
  } catch {
    throw new Error(`${path} is not valid UTF-8. Save it as UTF-8 before building.`);
  }
}

async function checkDirectory(path) {
  for (const entry of await readdir(path, { withFileTypes: true })) {
    const child = join(path, entry.name);
    if (entry.isDirectory()) await checkDirectory(child);
    else if (entry.isFile() && extensions.has(extname(entry.name))) await checkFile(child);
  }
}

await Promise.all([
  ...["app", "workflows"].map(checkDirectory),
  ...["next.config.ts", "tsconfig.json", "package.json"].map(checkFile),
]);
console.log("Frontend source encoding verified (UTF-8).");
