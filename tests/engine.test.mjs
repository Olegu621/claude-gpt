import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
const path = (name) =>
  fileURLToPath(new URL("../app/engine/" + name, import.meta.url));
test("only codemode visible; native calls pause and resume the same script", async (t) => {
  const seen = [];
  const mock = http.createServer(async (req, res) => {
    let raw = "";
    for await (const s of req) raw += s;
    const body = JSON.parse(raw);
    seen.push(body);
    const code =
      'const a=await tools.Read({file_path:"sample"}); const b=await tools.Grep({pattern:a}); return b.toUpperCase();';
    const blocks =
      seen.length === 1
        ? [{ type: "tool_use", id: "a", name: "codemode", input: { code } }]
        : [{ type: "text", text: "Done" }];
    res.end(
      JSON.stringify({
        content: blocks,
        stop_reason: seen.length === 1 ? "tool_use" : "end_turn",
      }),
    );
  });
  mock.listen(0, "127.0.0.1");
  await once(mock, "listening");
  const child = spawn(
    process.execPath,
    [path("bridge.mjs"), "http://127.0.0.1:" + mock.address().port],
    {
      env: {
        ...process.env,
        OPENCODEX_FEATURES: JSON.stringify({ mode: "only" }),
      },
    },
  );
  t.after(() => {
    child.stdin.end();
    mock.close();
  });
  const [port] = await once(createInterface({ input: child.stdout }), "line");
  const messages = [{ role: "user", content: "test" }];
  async function ask() {
    const res = await fetch("http://127.0.0.1:" + port + "/v1/messages", {
      method: "POST",
      body: JSON.stringify({
        model: "model",
        tools: [{ name: "Read" }, { name: "Grep" }],
        messages,
      }),
    });
    const { content } = await res.json();
    messages.push({ role: "assistant", content });
    return content[0];
  }
  for (const [name, value] of [
    ["Read", "needle"],
    ["Grep", "found"],
  ]) {
    const b = await ask();
    assert.equal(b.name, name);
    if (name === "Grep") assert.equal(b.input.pattern, "needle");
    messages.push({
      role: "user",
      content: [{ type: "tool_result", tool_use_id: b.id, content: value }],
    });
  }
  assert.equal((await ask()).text, "Done");
  assert.equal(seen.length, 2);
  for (const req of seen)
    assert.deepEqual(
      req.tools.map((x) => x.name),
      ["codemode"],
    );
  assert.equal(seen[1].messages.at(-1).content[0].content.trim(), "FOUND");
});
test("custom registerTool extension over MCP", async (t) => {
  const child = spawn(process.execPath, [
    path("extension.mjs"),
    path("example.mjs"),
  ]);
  t.after(() => child.stdin.end());
  const lines = createInterface({ input: child.stdout });
  async function invoke(method, params) {
    child.stdin.write(
      JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) + "\n",
    );
    return JSON.parse((await once(lines, "line"))[0]).result;
  }
  assert.equal((await invoke("tools/list", {})).tools[0].name, "count_words");
  assert.equal(
    (
      await invoke("tools/call", {
        name: "count_words",
        arguments: { text: "два слова" },
      })
    ).content[0].text,
    "2",
  );
});

test("hybrid mode publishes direct tools and keeps MCP callables discoverable", async (t) => {
  const seen = [];
  const mock = http.createServer(async (req, res) => {
    let raw = "";
    for await (const s of req) raw += s;
    seen.push(JSON.parse(raw));
    const content =
      seen.length === 1
        ? [
            {
              type: "tool_use",
              id: "a",
              name: "codemode",
              input: { code: `store("x",5);text(await api("counter"))` },
            },
          ]
        : seen.length === 2
          ? [
              {
                type: "tool_use",
                id: "b",
                name: "codemode",
                input: { code: `return load("x")*2` },
              },
            ]
          : [
              {
                type: "tool_use",
                id: "c",
                name: "Read",
                input: { file_path: "test" },
              },
            ];
    res.end(JSON.stringify({ content, stop_reason: "tool_use" }));
  });
  mock.listen(0, "127.0.0.1");
  await once(mock, "listening");
  const child = spawn(
    process.execPath,
    [path("bridge.mjs"), "http://127.0.0.1:" + mock.address().port],
    {
      env: {
        ...process.env,
        OPENCODEX_FEATURES: JSON.stringify({
          mode: "on",
          servers: {
            private: { exposure: "hidden" },
            demo: { exposure: "codemode" },
            more: { exposure: "deferred" },
          },
        }),
      },
    },
  );
  t.after(() => {
    child.stdin.end();
    mock.close();
  });
  const [port] = await once(createInterface({ input: child.stdout }), "line");
  const tools = [
    "Read",
    "mcp__demo__counter",
    "mcp__private__excluded",
    "mcp__more__query",
  ].map((name) => ({ name, input_schema: { type: "object" } }));
  const res = await fetch("http://127.0.0.1:" + port + "/v1/messages", {
    method: "POST",
    body: JSON.stringify({
      model: "model",
      messages: [{ role: "user", content: "test" }],
      tools,
    }),
  });
  const body = await res.json();
  assert.equal(body.content[0].name, "Read");
  assert.deepEqual(
    seen[0].tools.map((x) => x.name),
    ["Read", "tool_search", "codemode"],
  );
  assert.ok(!JSON.stringify(seen[0]).includes("excluded"));
  assert.match(seen[1].messages.at(-1).content[0].content, /counter/);
  assert.equal(seen[2].messages.at(-1).content[0].content.trim(), "10");
});
