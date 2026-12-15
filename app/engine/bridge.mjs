// ClawGod handles tools and permissions. QuickJS delegates through native tool_use.
import { config, binaryHint, exposure, discovery, saved } from "./pi.mjs";
const only = config.mode === "only";
const hint = config.hints === false ? "" : await binaryHint();
const exposed = new Set();
import http from "node:http";
import { randomUUID } from "node:crypto";
import { CodemodeSandbox } from "@earendil-works/pi-codemode";

const upstream = new URL(process.argv[2]);
if (upstream.hostname !== "127.0.0.1" || upstream.protocol !== "http:")
  throw Error("Expected local LiteLLM");
const pending = new Map(),
  history = new Map();
const id = () => "toolu_cg" + randomUUID().replaceAll("-", "");
const entries = (m) => (Array.isArray(m?.content) ? m.content : []);
const errorText = (e) => String(e?.message || e).slice(0, 2000);
const asText = (v) => (typeof v === "string" ? v : JSON.stringify(v));
function rewrite(body) {
  const catalog = body.tools.filter(
    (t) =>
      t.name &&
      t.name !== "DeferredToolPlaceholder" &&
      exposure(t) !== "hidden",
  );
  const direct = only
    ? []
    : catalog.filter((t) => exposure(t) === "direct" || exposed.has(t.name));
  const spec = catalog
    .filter((t) => !direct.includes(t))
    .map(
      (t) =>
        t.name +
        " " +
        (only ? JSON.stringify(t.input_schema || {}) : "") +
        " " +
        (t.description || "").slice(0, only ? 380 : 100),
    )
    .join("\n");
  const description =
    (only
      ? "Use only codemode. "
      : "Call native tools directly for single operations. Use codemode to combine, process or filter tool results. ") +
    "Write one async JavaScript function body, without fences. Use await tools.Read({file_path:...}) or tools['exactName'](args). Tool results are strings or content arrays. text(value) prints; return yields output. ALL_TOOLS lists methods. Discover schemas with await api('query'), await searchTools('query'), await describeTool(name), await describeNamespace(name). store(key,value) and load(key) persist between scripts in this session. No process, require or fetch. Permissions apply to every call. Other methods:\n" +
    spec;
  body.tools = [
    ...direct.map((t) => ({
      ...t,
      description:
        (t.description || "") +
        " Also available as await tools[" +
        JSON.stringify(t.name) +
        "](args) in codemode.",
    })),
    ...(!only && catalog.some((t) => exposure(t) === "deferred")
      ? [
          {
            name: "tool_search",
            description:
              "Find deferred MCP tools and make matching methods available for direct calls.",
            input_schema: {
              type: "object",
              properties: { query: { type: "string" } },
              required: ["query"],
            },
          },
        ]
      : []),
    {
      name: "codemode",
      description,
      input_schema: {
        type: "object",
        properties: {
          code: {
            type: "string",
            description: "JavaScript with await tools.<name>(args)",
          },
        },
        required: ["code"],
        additionalProperties: false,
      },
    },
  ];
  if (
    body.tool_choice?.type === "tool" &&
    !direct.some((t) => t.name === body.tool_choice.name)
  )
    body.tool_choice = { type: "tool", name: "codemode" };
  for (const m of body.messages)
    for (const b of entries(m)) {
      if (b.type === "tool_use") {
        const rec = history.get(b.id);
        if (!rec && !only && direct.some((t) => t.name === b.name)) continue;
        if (rec) {
          b.input = { code: rec.code };
        } else if (b.name !== "codemode")
          b.input = {
            code:
              "return await tools[" +
              JSON.stringify(b.name) +
              "](" +
              JSON.stringify(b.input) +
              ");",
          };
        b.name = "codemode";
      } else if (b.type === "tool_result") {
        const rec = history.get(b.tool_use_id);
        if (rec) {
          b.content = rec.output || "Step completed in Code Mode.";
          b.is_error = !!rec.error;
        }
      }
    }
  return catalog;
}
class Script {
  constructor(code, catalog) {
    this.code = code;
    this.calls = [];
    this.closed = false;
    const tools = catalog.map((t) => ({
      name: t.name,
      description: t.description || "",
      execute: (args, { signal }) =>
        new Promise((resolve, reject) => {
          if (this.closed || signal.aborted) return reject(Error("Cancelled"));
          const call = {
            id: id(),
            name: t.name,
            input: args || {},
            resolve,
            reject,
          };
          this.calls.push(call);
          this.wake?.();
        }),
    }));
    this.vm = new CodemodeSandbox({
      tools,
      globals: discovery(catalog),
      timeoutMs: 300000,
      memoryLimitBytes: 32 * 1024 * 1024,
    });
    this.vm
      .execute(code, { store: saved })
      .then((r) => {
        this.error = !r.ok;
        if (r.ok && r.storeWrites) {
          Object.assign(saved, r.storeWrites.set);
          for (const k of r.storeWrites.delete) delete saved[k];
        }
        this.output = r.output
          .map((v) => (v.type === "text" ? v.text : "[image]"))
          .join("\n");
        if (!r.ok) this.output += "\n" + r.error.message;
        else if (r.value !== undefined) this.output += "\n" + asText(r.value);
      })
      .catch((e) => {
        this.error = true;
        this.output = errorText(e);
      })
      .finally(() => {
        this.closed = true;
        this.wake?.();
        this.vm.close();
      });
  }
  async step(result) {
    if (result) {
      const c = this.current;
      pending.delete(c.id);
      clearTimeout(this.timer);
      if (result.is_error) c.reject(Error(asText(result.content)));
      else c.resolve(result.content);
    }
    if (!this.closed && !this.calls.length)
      await new Promise((r) => (this.wake = r));
    this.wake = null;
    if (this.closed) {
      const out = (this.output || "Done").slice(0, 90000);
      if (this.current)
        history.set(this.current.id, {
          code: this.code,
          output: out,
          error: this.error,
        });
      return { out, error: this.error };
    }
    const c = (this.current = this.calls.shift());
    pending.set(c.id, this);
    this.timer = setTimeout(() => {
      pending.delete(c.id);
      this.vm.close();
    }, 360000);
    this.timer.unref();
    history.set(c.id, { code: this.code });
    if (history.size > 1500) history.delete(history.keys().next().value);
    return {
      call: { type: "tool_use", id: c.id, name: c.name, input: c.input },
    };
  }
}
function writer(res, body) {
  let started = false,
    index = 0,
    usage = {},
    full,
    partial = "";
  function event(type, p) {
    res.write(
      "event: " + type + "\ndata: " + JSON.stringify({ type, ...p }) + "\n\n",
    );
  }
  function start(m) {
    if (started) return;
    started = true;
    full = {
      id: "msg_" + randomUUID(),
      type: "message",
      role: "assistant",
      model: body.model,
      usage: { input_tokens: 0, output_tokens: 1 },
      ...m,
      content: [],
      stop_reason: null,
      stop_sequence: null,
    };
    if (body.stream) {
      res.writeHead(200, {
        "content-type": "text/event-stream",
        "cache-control": "no-cache",
      });
      event("message_start", { message: full });
    }
  }
  function text(delta) {
    if (!delta) return;
    start();
    if (body.stream) {
      if (!partial)
        event("content_block_start", {
          index,
          content_block: { type: "text", text: "" },
        });
      event("content_block_delta", {
        index,
        delta: { type: "text_delta", text: delta },
      });
    }
    partial += delta;
  }
  function finish(call, stop = "end_turn") {
    start();
    if (partial) {
      full.content.push({ type: "text", text: partial });
      if (body.stream) event("content_block_stop", { index: index++ });
    }
    for (const action of Array.isArray(call) ? call : call ? [call] : []) {
      const call = action;
      full.content.push(call);
      if (body.stream) {
        event("content_block_start", {
          index,
          content_block: { ...call, input: {} },
        });
        event("content_block_delta", {
          index,
          delta: {
            type: "input_json_delta",
            partial_json: JSON.stringify(call.input),
          },
        });
        event("content_block_stop", { index });
      }
    }
    full.stop_reason = call
      ? "tool_use"
      : stop === "tool_use"
        ? "end_turn"
        : stop;
    full.usage = { ...full.usage, ...usage };
    if (body.stream) {
      event("message_delta", {
        delta: { stop_reason: full.stop_reason, stop_sequence: null },
        usage: { output_tokens: 1, ...usage },
      });
      event("message_stop", {});
      res.end();
    } else {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify(full));
    }
  }
  return {
    start,
    text,
    finish,
    count(u) {
      Object.assign(usage, u);
    },
  };
}
async function consume(response, w) {
  const blocks = [];
  let stop;
  if (!response.headers.get("content-type")?.includes("event-stream")) {
    const m = await response.json();
    if (m.error) throw Error("Provider error");
    w.start(m);
    stop = m.stop_reason;
    for (const b of entries(m)) {
      if (b.type === "text") w.text(b.text);
      else if (b.type === "tool_use") blocks.push(b);
    }
  } else {
    let buf = "",
      block,
      raw = "";
    const dec = new TextDecoder();
    for await (const chunk of response.body) {
      buf += dec.decode(chunk, { stream: true });
      let pos;
      while ((pos = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, pos).trim();
        buf = buf.slice(pos + 1);
        if (!line.startsWith("data:") || line.endsWith("[DONE]")) continue;
        const e = JSON.parse(line.slice(5));
        switch (e.type) {
          case "message_start":
            w.start(e.message);
            break;
          case "content_block_start":
            block = e.content_block;
            raw = "";
            if (block.type === "text") w.text(block.text);
            break;
          case "content_block_delta":
            if (e.delta.type === "text_delta") w.text(e.delta.text);
            if (e.delta.type === "input_json_delta")
              raw += e.delta.partial_json;
            break;
          case "content_block_stop":
            if (block?.type === "tool_use") {
              if (raw) block.input = JSON.parse(raw);
              blocks.push(block);
            }
            block = null;
            break;
          case "message_delta":
            stop = e.delta.stop_reason;
            w.count(e.usage);
            break;
          case "error":
            throw Error("Provider error");
        }
      }
    }
  }
  return { blocks, stop };
}
async function route(req, res) {
  if (
    req.headers.origin ||
    !/^\/v1\/(messages|models)(\/|\?|$)/.test(req.url)
  ) {
    res.writeHead(404).end();
    return;
  }
  const chunks = [];
  let n = 0;
  for await (const chunk of req) {
    n += chunk.length;
    if (n > 64 * 1024 ** 2) throw Error("Request too large");
    chunks.push(chunk);
  }
  const headers = new Headers(req.headers);
  for (const k of [
    "host",
    "content-length",
    "connection",
    "transfer-encoding",
    "accept-encoding",
  ])
    headers.delete(k);
  const abort = new AbortController();
  res.on("close", () => abort.abort());
  const raw = Buffer.concat(chunks);
  const target = upstream.origin + req.url;
  const send = (data) =>
    fetch(target, {
      method: req.method,
      headers,
      body: data,
      signal: abort.signal,
      redirect: "error",
    });
  async function relay(r) {
    res.writeHead(r.status, {
      "content-type": r.headers.get("content-type") || "application/json",
    });
    if (r.body) for await (const chunk of r.body) res.write(chunk);
    res.end();
  }
  const body = raw.length ? JSON.parse(raw) : {};
  if (body.messages && hint) {
    if (Array.isArray(body.system))
      body.system.push({ type: "text", text: hint });
    else body.system = (body.system || "") + "\n\n" + hint;
  }
  if (!body.messages || !body.tools?.length)
    return relay(await send(raw.length ? JSON.stringify(body) : undefined));
  const w = writer(res, body);
  const last = body.messages.at(-1);
  const result = entries(last).find(
    (b) => b.type === "tool_result" && pending.has(b.tool_use_id),
  );
  if (result && req.url.split("?")[0] === "/v1/messages") {
    const script = pending.get(result.tool_use_id);
    const { call } = await script.step(result);
    if (call) return w.finish(call);
  }
  const catalog = rewrite(body);
  if (req.url.split("?")[0] !== "/v1/messages")
    return relay(await send(JSON.stringify(body)));
  for (let count = 0; count < 10; count++) {
    const r = await send(JSON.stringify(body));
    if (!r.ok) {
      if (!res.headersSent) return relay(r);
      throw Error("Provider error");
    }
    const { blocks, stop } = await consume(r, w);
    if (!blocks.length) return w.finish(null, stop);
    const b = blocks[0];
    if (
      !only &&
      blocks.every(
        (x) =>
          x.name !== "codemode" &&
          x.name !== "tool_search" &&
          body.tools.some((t) => t.name === x.name),
      )
    )
      return w.finish(blocks);
    if (
      !only &&
      blocks.length === 1 &&
      b.name === "tool_search" &&
      body.tools.some((t) => t.name === "tool_search")
    ) {
      const matches = catalog
        .filter(
          (t) =>
            exposure(t) === "deferred" &&
            (t.name + " " + t.description)
              .toLowerCase()
              .includes(String(b.input.query || "").toLowerCase()),
        )
        .slice(0, 12);
      for (const t of matches) {
        if (!exposed.has(t.name)) body.tools.push(t);
        exposed.add(t.name);
      }
      body.messages.push(
        { role: "assistant", content: [b] },
        {
          role: "user",
          content: [
            {
              type: "tool_result",
              tool_use_id: b.id,
              content: JSON.stringify(matches.map((t) => t.name)),
            },
          ],
        },
      );
      continue;
    }
    if (
      blocks.length !== 1 ||
      b.name !== "codemode" ||
      typeof b.input?.code !== "string"
    ) {
      body.messages.push(
        {
          role: "assistant",
          content: "I must call one codemode script at a time.",
        },
        {
          role: "user",
          content: only
            ? "Use only codemode with one code string."
            : "Use declared tools or one codemode script per message. Do not mix the two.",
        },
      );
      continue;
    }
    const script = new Script(b.input.code, catalog);
    const { call, out, error } = await script.step();
    if (call) return w.finish(call);
    body.messages.push(
      { role: "assistant", content: [b] },
      {
        role: "user",
        content: [
          {
            type: "tool_result",
            tool_use_id: b.id,
            content: out,
            is_error: error,
          },
        ],
      },
    );
  }
  w.text("Code Mode: слишком много вызовов без действий. Уточните задачу.");
  w.finish();
}
const server = http.createServer((req, res) =>
  route(req, res).catch(() => {
    if (!res.headersSent)
      res.writeHead(502, { "content-type": "application/json" }).end(
        JSON.stringify({
          type: "error",
          error: {
            type: "api_error",
            message: "OpenCodex Code Mode: ошибка обмена с моделью.",
          },
        }),
      );
    else res.destroy();
  }),
);
server.listen(0, "127.0.0.1", () => console.log(server.address().port));
process.stdin.on("end", () => process.exit(0)).resume();
