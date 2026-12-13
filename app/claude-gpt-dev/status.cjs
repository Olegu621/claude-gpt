"use strict";
const fs = require("node:fs");
const path = require("node:path");
const root = path.dirname(__dirname);
const dir = path.join(root, "chatgpt", "accounts");
function read(file) {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8")) || {};
  } catch {
    return {};
  }
}
function refresh() {
  try {
    const lock = path.join(__dirname, "account-limits.lock");
    if (fs.existsSync(lock) && Date.now() - fs.statSync(lock).mtimeMs < 90000)
      return;
    const p = require("node:child_process").spawn(
      path.join(root, ".venv", "Scripts", "pythonw.exe"),
      ["-I", path.join(__dirname, "quota_refresh.py")],
      { detached: true, windowsHide: true, stdio: "ignore", cwd: __dirname },
    );
    p.on("error", () => {});
    p.unref();
  } catch {}
}
function render(data, cache, width, now, color) {
  const prefs = cache.prefs || {};
  if (prefs.status === false) return "";
  color = color && prefs.statusColor !== false;
  const max = Math.min(800, Math.max(16, width - 4));
  const size = (s) => s.replace(/\x1b\[\d+m/g, "").length;
  const ink = (n, s) => (color ? "\x1b[" + n + "m" + s + "\x1b[0m" : s);
  const clean = (s) =>
    String(s || "")
      .replace(/[^\p{L}\p{N}._+ -]/gu, "")
      .trim()
      .slice(0, 40);
  const model = clean(data.model?.id || data.model?.display_name).replace(
    /^gpt-6\.3-astra$/i,
    "GPT-6.3 Astra",
  );
  const used = data.context_window?.used_percentage;
  const title = [
    prefs.statusModel !== false && model,
    prefs.statusEffort !== false &&
      clean(data.effort?.level || data.effort_level),
    prefs.statusProject &&
      clean(path.basename(data.workspace?.current_dir || data.cwd || "")),
    prefs.statusContext &&
      Number.isFinite(used) &&
      "Контекст " + Math.round(used) + "%",
  ]
    .filter(Boolean)
    .join(" / ");
  const { active, names, accounts, live } = cache;
  let stale = false,
    missing = 0;
  const stats = {};
  for (const id of names) {
    const entries = [accounts[id], live?.account === id ? live : null]
      .filter(
        (x) =>
          x && Array.isArray(x.windows) && x.at <= now + 3 && x.at > now - 1800,
      )
      .sort((a, b) => a.at - b.at);
    const row = (stats[id] = {});
    for (const entry of entries) {
      for (const w of entry.windows) {
        if (
          ![300, 10080].includes(w?.minutes) ||
          !Number.isFinite(w.used) ||
          w.used < 0
        )
          continue;
        if (w.reset && w.reset <= now) {
          delete row[w.minutes];
          continue;
        }
        row[w.minutes] = { left: Math.max(0, 100 - w.used), at: entry.at };
      }
    }
    if (!Object.keys(row).length) missing++;
    if (Object.values(row).some((x) => now - x.at >= 300)) stale = true;
  }
  const badge = active ? "№" + active.slice(7) : "№?";
  const val = (num) =>
    num > 0 && num < 1 ? "<1" : String(Math.round(num * 10) / 10);
  const pct = (n) =>
    ink(
      n <= (prefs.critical ?? 10) ? 91 : n <= (prefs.warning ?? 25) ? 93 : 92,
      val(n) + "%",
    );
  const current = [],
    total = [],
    small = [];
  for (const [m, label] of [
    [300, "5ч"],
    [10080, "7д"],
  ]) {
    if (prefs[m === 300 ? "statusShort" : "statusWeek"] === false) continue;
    const left = stats[active]?.[m]?.left;
    const values = Object.values(stats)
      .map((x) => x[m]?.left)
      .filter(Number.isFinite);
    if (!values.length) continue;
    current.push(label + " " + (left == null ? "—" : pct(left)));
    const sum = values.reduce((a, b) => a + b, 0);
    const part = label + " " + pct(sum / values.length);
    small.push(part);
    total.push(
      prefs.statusRaw === false
        ? part
        : part + " (" + val(sum) + "/" + values.length * 100 + ")",
    );
  }
  const warn = ink(
    93,
    [
      missing ? names.length - missing + "/" + names.length + " акк." : "",
      stale ? "кэш" : "",
    ]
      .filter(Boolean)
      .join(" "),
  );
  const one =
    ink(96, (max >= 48 ? "Остаток " : "") + badge) +
    "  " +
    (current.join(" · ") || "—");
  const both =
    ink(96, "Всего") +
    "  " +
    (total.join(" · ") || "—") +
    (size(warn) ? "  " + warn : "");
  const compact =
    "Всего " + (small.join(" · ") || "—") + (size(warn) ? " " + warn : "");
  const line = (left, right) =>
    left + " ".repeat(Math.max(2, max - size(left) - size(right))) + right;
  const name = title ? ink(96, title) : "";
  if (prefs.statusShort === false && prefs.statusWeek === false)
    return [name, prefs.statusAccount !== false && badge]
      .filter(Boolean)
      .join("  ");
  if (prefs.statusAccount === false || prefs.statusTotals === false) {
    const right =
      prefs.statusAccount !== false
        ? one
        : prefs.statusTotals !== false
          ? size(both) <= max
            ? both
            : compact
          : "";
    if (!name || !right) return name || right;
    return size(name) + size(right) + 2 <= max
      ? line(name, right)
      : name + "\n" + right;
  }
  const pair = one + "    " + both;
  if (size(pair) + size(name) + 2 <= max) return line(name, pair);
  const head = size(name) + size(one) + 2 <= max ? line(name, one) : one;
  if (size(both) <= max)
    return head + "\n" + both.padStart(both.length + max - size(both));
  if (size(compact) <= max) return head + "\n" + compact;
  return [one, ...small.map((s) => "Всего " + s), warn]
    .filter((x) => size(x) > 0)
    .join("\n");
}
if (require.main === module) {
  const data = read(0),
    now = Math.floor(Date.now() / 1000);
  let names = [];
  try {
    names = fs
      .readdirSync(dir)
      .filter((n) => /^account\d+\.json$/.test(n))
      .map((n) => n.slice(0, -5));
  } catch {}
  const state = read(path.join(dir, "state.json"));
  const active = names.includes(state.active) ? state.active : null;
  const snapshot = read(path.join(__dirname, "account-limits.json"));
  const accounts = snapshot.accounts || {};
  const live = read(path.join(__dirname, "codex-limits.json"));
  const prefs = read(path.join(root, "panel-prefs.json"));
  if (
    prefs.refresh !== false &&
    prefs.status !== false &&
    (!(snapshot.checked > now - (prefs.interval ?? 120)) ||
      (snapshot.checked < now - 10 && names.some((id) => !accounts[id])))
  )
    refresh();
  const columns = Number.parseInt(process.env.COLUMNS, 10) || 80;
  process.stdout.write(
    render(
      data,
      { active, names, accounts, live, prefs },
      columns,
      now,
      !process.env.NO_COLOR,
    ) + "\n",
  );
}
module.exports = render;
