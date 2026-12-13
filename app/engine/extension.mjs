// Trusted local extension host. Expose registered tools over MCP stdio.
import { pathToFileURL } from "node:url";
import { createInterface } from "node:readline";
const tools = new Map(),
  active = new Map();
console.log = console.error;
const extension = await import(pathToFileURL(process.argv[2]).href);
await extension.default({
  registerTool(tool) {
    if (
      !/^[a-zA-Z0-9_-]+$/.test(tool.name) ||
      tools.has(tool.name) ||
      typeof tool.execute !== "function"
    )
      throw Error("Invalid tool");
    tools.set(tool.name, tool);
  },
});
async function handle({ method, params, id }) {
  if (method === "notifications/cancelled") {
    active.get(params.requestId)?.abort();
    return;
  }
  if (id === undefined) return;
  const send = (msg) =>
    process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id, ...msg }) + "\n");
  try {
    switch (method) {
      case "initialize":
        return send({
          result: {
            protocolVersion: params.protocolVersion,
            serverInfo: { name: "claude-gpt", version: "1.3.0" },
            capabilities: { tools: {} },
          },
        });
      case "ping":
        return send({ result: {} });
      case "tools/list":
        return send({
          result: {
            tools: [...tools.values()].map((t) => ({
              name: t.name,
              description: t.description,
              inputSchema: t.parameters || { type: "object", properties: {} },
            })),
          },
        });
      case "tools/call": {
        const signal = new AbortController();
        active.set(id, signal);
        const t = tools.get(params.name);
        if (!t) throw Error("Unknown tool");
        const r = await t.execute(
          String(id),
          params.arguments || {},
          signal.signal,
        );
        return send({
          result: r?.content
            ? r
            : {
                content: [
                  {
                    type: "text",
                    text: typeof r === "string" ? r : JSON.stringify(r),
                  },
                ],
              },
        });
      }
      default:
        return send({ error: { code: -32601, message: "Method not found" } });
    }
  } catch (e) {
    send({
      result: {
        isError: true,
        content: [{ type: "text", text: String(e.message) }],
      },
    });
  } finally {
    active.delete(id);
  }
}
for await (const line of createInterface({ input: process.stdin })) {
  try {
    void handle(JSON.parse(line));
  } catch {}
}
