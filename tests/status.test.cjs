const test = require("node:test");
const assert = require("node:assert/strict");
const render = require("../app/claude-gpt-dev/status.cjs");
const now = 5000;
const sample = (a, b) => ({
  at: now,
  windows: [
    ...(a == null ? [] : [{ minutes: 300, used: a }]),
    { minutes: 10080, used: b },
  ],
});
const accounts = {
  account1: sample(10, 30),
  account2: sample(50, 20),
  account3: sample(null, 90),
};
const data = { model: { id: "gpt-6.3-astra" } };
const cache = { names: Object.keys(accounts), accounts, active: "account3" };
test("panel switches control status contents and colors", () => {
  const prefs = {
    statusColor: false,
    statusShort: false,
    statusRaw: false,
    statusAccount: false,
    statusContext: true,
    statusProject: true,
  };
  const val = render(
    {
      ...data,
      context_window: { used_percentage: 34 },
      workspace: { current_dir: "demo" },
    },
    { ...cache, prefs },
    140,
    now,
    true,
  );
  assert.match(val, /demo \/ Контекст 34%/);
  assert.match(val, /Всего  7д 53.3%/);
  assert.doesNotMatch(val, /5ч|№3|\(|\x1b/);
  assert.equal(
    render(data, { ...cache, prefs: { status: false } }, 140, now, true),
    "",
  );
});
test("count only accounts offering a given time window", () => {
  const out = render(data, cache, 100, now, false);
  assert.match(out, /№3 +5ч — · 7д 10%/);
  assert.match(out, /70% \(140\/200\)/);
  assert.match(out, /53.3% \(160\/300\)/);
});
test("fresh response updates only its own account", () => {
  const live = { ...sample(80, 40), account: "account1", at: now + 1 };
  const out = render(data, { ...cache, live }, 100, now + 1, false);
  assert.match(out, /№3 +5ч — · 7д 10%/);
  assert.match(out, /35% \(70\/200\)/);
});
test("expired cache is never presented as available quota", () => {
  assert.match(render(data, cache, 80, now + 1900, false), /0\/3 акк/);
});
test("narrow display keeps the account and total", () => {
  const out = render(data, cache, 38, now, false);
  assert.match(out, /№3/);
  assert.match(out, /Всего/);
  for (const line of out.split("\n")) assert.ok(line.length <= 38);
});
