// Load only the pinned Pi modules we use. Node refuses to run TypeScript
// directly inside node_modules. Strip types in memory, without a build step.
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
const uri = (source) =>
  "data:text/javascript;base64," + Buffer.from(source).toString("base64");
const cache = new Map();
export function moduleURL(path) {
  if (cache.has(path)) return cache.get(path);
  const src = stripTypeScriptTypes(
    readFileSync(new URL("./node_modules/" + path, import.meta.url), "utf8"),
  );
  const js = src.replace(
    /from ["']\.\/([\w-]+\.ts)["']/g,
    (_, name) =>
      'from "' +
      moduleURL(path.slice(0, path.lastIndexOf("/") + 1) + name) +
      '"',
  );
  const url = uri(js);
  cache.set(path, url);
  return url;
}
export async function binaryHint() {
  const events = {};
  const extension = await import(moduleURL("@4fu/pi-bin-hints/src/index.ts"));
  extension.default({
    on: (name, fn) => {
      events[name] = fn;
    },
  });
  await events.session_start();
  return (
    (
      await events.before_agent_start({ systemPrompt: "" })
    )?.systemPrompt?.trim() || ""
  );
}
export const config = JSON.parse(process.env.OPENCODEX_FEATURES || "{}");
export const saved = Object.create(null);
export function discovery(catalog) {
  const byName = new Map(catalog.map((t) => [t.name.replace(/\W/g, "_"), t]));
  function match(arg) {
    const q = String(arg?.query ?? arg?.name ?? arg ?? "")
      .toLowerCase()
      .replace(/\W/g, "_");
    const ns = String(arg?.namespace || "").replace(/\W/g, "_");
    return [...byName]
      .filter(
        ([key, t]) =>
          (!ns || key.startsWith(ns) || key.startsWith("mcp__" + ns)) &&
          (!q ||
            key.toLowerCase().includes(q) ||
            (t.description || "")
              .toLowerCase()
              .includes(q.replaceAll("_", " "))),
      )
      .slice(0, 40)
      .map(([name, t]) => ({
        name,
        description: t.description || "",
        parameters: t.input_schema || {},
      }));
  }
  return ["api", "searchTools", "describeTool", "describeNamespace"].map(
    (name) => ({
      name,
      execute: async (arg) =>
        name === "api"
          ? JSON.stringify(match(arg))
          : name === "describeTool"
            ? match(arg)[0]
            : match(arg),
    }),
  );
}
export function exposure(t) {
  const m = /^mcp__(.+?)__(.+)$/.exec(t.name);
  if (!m) return "direct";
  const spec = config.servers?.[m[1]] || {};
  return spec.toolExposure?.[m[2]] || spec.exposure || "codemode";
}
