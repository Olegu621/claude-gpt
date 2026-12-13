import { runAotPatcher } from "./aot-patches.mjs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const dir = dirname(fileURLToPath(import.meta.url));
for (const k of Object.keys(process.env))
  if (k.startsWith("CLAWGOD_FEATURE_")) delete process.env[k];
runAotPatcher({
  dir,
  manifestPath: join(dir, "aot-manifest.json"),
  cleanSourcePath: join(dir, "source-backup.json"),
  captureCleanSource: process.argv.includes("--capture"),
  verify: process.argv.includes("--verify"),
});
