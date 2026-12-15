"use strict";
const $ = (id) => document.getElementById(id);
const token = location.hash.slice(1) || sessionStorage.getItem("chat");
if (token) sessionStorage.setItem("chat", token);
history.replaceState(null, "", "/");
const shapes = {
  target: "M12 3a9 9 0 1 0 9 9 M12 7a5 5 0 1 0 5 5 M12 12 21 3 M16 3h5v5",
  bookmark: "M6 3h12v18l-6-4-6 4z",
  focus:
    "M8 3H3v5M16 3h5v5M3 16v5h5m8 0h5v-5 M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  logo: "M5 6l6 6-6 6 M13 18h6",
  side: "M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2 M9 4v16",
  new: "M12 4H5Q3 4 3 6v13q0 2 2 2h13q2 0 2-2v-7 M10 11L19 2l3 3-9 9-4 1z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
  folder: "M2 7V5q0-1 2-1h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V7z",
  folderplus: "M12 20H4q-2 0-2-2V6q0-2 2-2h5l3 3h8q2 0 2 2v3 M18 14v8m-4-4h8",
  settings:
    "M10 2h4l.6 2.8 2.3 1.4 2.7-.9 2 3.5-2.1 2v2.5l2.1 2-2 3.5-2.7-.9-2.3 1.4L14 22h-4l-.6-2.7-2.3-1.4-2.7.9-2-3.5 2.1-2v-2.5l-2.1-2 2-3.5 2.7.9 2.3-1.4z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0",
  expand: "M7 9l5-5 5 5m-10 6 5 5 5-5",
  down: "M6 9l6 6 6-6",
  up: "M12 20V4m-7 7 7-7 7 7",
  plus: "M5 12h14M12 5v14",
  chat: "M20.5 11.6a8.6 8.6 0 0 1-12 8L3 21l1.5-5A8.7 8.7 0 1 1 20.5 11.6z",
  agent: "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10",
  moon: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  code: "M7 7l-5 5 5 5M17 7l5 5-5 5M14 4l-4 16",
  idea: "M9 17q0-1-2-3a7 7 0 1 1 10 0q-2 2-2 3H9 M10 21h4",
  text: "M6 3h8l5 5v12q0 1-1 1H6q-1 0-1-1V4q0-1 1-1 M14 3v6h5 M9 12h6 M9 16h4",
  x: "M6 6l12 12M6 18 18 6",
  check: "M4 13l5 5L20 6",
  copy: "M9 8h10q2 0 2 2v9q0 2-2 2H9q-2 0-2-2v-9q0-2 2-2 M16 5V4q0-1-1-1H5q-2 0-2 2v10q0 1 1 1",
  refresh: "M3 11a9 9 0 1 1 2 7 M3 4v7h7",
  stop: "M6 6h12v12H6z",
  more: "M5 12h.2M12 12h.2M19 12h.2",
  pin: "M9 3h6l-1 3 2 6 3 3H5l3-3 2-6zM12 15v7",
  trash: "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
};
function icon(name) {
  const ns = "http://www.w3.org/2000/svg",
    s = document.createElementNS(ns, "svg"),
    p = document.createElementNS(ns, "path");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("aria-hidden", "true");
  p.setAttribute("d", shapes[name]);
  if (name === "more") p.setAttribute("stroke-width", "3.4");
  if (name === "stop") p.setAttribute("fill", "currentColor");
  s.append(p);
  return s;
}
function el(tag, cls = "", text = "") {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
}
function button(name, text, fn, cls = "") {
  const b = el("button", cls);
  b.type = "button";
  if (name) b.append(icon(name));
  if (text) b.append(el("span", "", text));
  b.onclick = fn;
  return b;
}
function tool(name, title, fn) {
  const b = button(name, "", fn);
  b.title = title;
  b.setAttribute("aria-label", title);
  return b;
}
document.querySelectorAll("[data-icon]").forEach((e) => {
  e.prepend(icon(e.dataset.icon));
  if (e.title) e.setAttribute("aria-label", e.title);
});

const chat = $("canvas"),
  box = $("input"),
  menu = $("menu"),
  modal = $("modal"),
  thread = $("thread"),
  scroll = $("messages");
let config,
  list = [],
  current = null,
  folder = "",
  model = "",
  effort = "",
  imgs = [],
  messages = [],
  updated = 0,
  job = null,
  timer,
  theme = null,
  rev = 0,
  stamp = 0,
  queryID = 0,
  loading = false;
let drafts = new Map(),
  running = {},
  customModel = false,
  customEffort = false;
const levels = {
  low: "Низкий",
  medium: "Средний",
  high: "Высокий",
  xhigh: "Очень высокий",
  max: "Максимальный",
};
const folderName = (s) => s.split(/[\\/]/).pop() || s;
const modelName = (s) =>
  s.replace(
    /^gpt-(.+)-(\w)(.*)$/,
    (_, a, b, c) => "GPT-" + a + " " + b.toUpperCase() + c,
  );
const amount = (v) => (v == null ? "—" : v + "%");
const selected = () => list.find((x) => x.id === current);
function toast(text) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = text;
  timer = setTimeout(() => ($("toast").hidden = true), 4200);
}
async function api(op, args = {}) {
  const res = await fetch("/api", {
    method: "POST",
    headers: { "X-Panel": token, "Content-Type": "application/json" },
    body: JSON.stringify({ op, ...args }),
  });
  if (res.status === 403) throw Error("Откройте OpenCodex заново.");
  if (res.status === 413) throw Error("Слишком большой объём вложений.");
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Не удалось выполнить действие.");
  return data;
}
window.addEventListener("unhandledrejection", (e) => {
  e.preventDefault();
  toast(e.reason?.message || "Нет соединения с локальным приложением.");
});
function hide() {
  menu.hidden = true;
}
function pop(anchor, items) {
  menu.replaceChildren(...items);
  menu.hidden = false;
  const scale = config.ui.scale / 100,
    pos = anchor.getBoundingClientRect();
  const rect = {
    left: pos.left / scale,
    bottom: pos.bottom / scale,
    top: pos.top / scale,
  };
  menu.style.left =
    Math.max(
      8,
      Math.min(innerWidth / scale - menu.offsetWidth - 9, rect.left),
    ) + "px";
  menu.style.top =
    Math.max(
      8,
      Math.min(
        innerHeight / scale - menu.offsetHeight - 9,
        rect.bottom + menu.offsetHeight + 12 > innerHeight / scale
          ? rect.top - menu.offsetHeight - 6
          : rect.bottom + 5,
      ),
    ) + "px";
}
function option(key, label, fn, active = false) {
  const b = button(
    key,
    label,
    () => {
      hide();
      return fn();
    },
    active ? "selected" : "",
  );
  if (active) b.append(icon("check"));
  return b;
}
const heading = (t) => el("div", "heading", t);
document.addEventListener("pointerdown", (e) => {
  if (!menu.contains(e.target)) hide();
  if (
    innerWidth <= 780 &&
    !document.body.classList.contains("minimal") &&
    e.target.closest("main")
  ) {
    document.body.classList.add("minimal");
    e.preventDefault();
  }
});
window.addEventListener("resize", hide);
function dialog(title, desc, ok, value) {
  $("caption").textContent = title;
  $("description").textContent = desc;
  $("entry").hidden = value === undefined;
  $("entry").value = value || "";
  $("entry").placeholder = "Поиск по названию и сообщениям";
  $("entry").oninput = null;
  $("results").replaceChildren();
  $("actions").hidden = !ok;
  $("accept").textContent = ok || "";
  modal.returnValue = "";
  modal.showModal();
  if (value !== undefined) {
    $("entry").focus();
    $("entry").select();
  }
  return new Promise(
    (resolve) =>
      (modal.onclose = () =>
        resolve(
          modal.returnValue === "yes" ? $("entry").value || true : false,
        )),
  );
}
$("back").onclick = $("close").onclick = () => modal.close();
function showImage(url) {
  dialog("Изображение", "", "");
  const img = el("img");
  img.id = "preview";
  img.src = url;
  $("results").append(img);
}
let focused = false,
  edgeTimer;
const addon = (name) => config && !config.ui.pause && config.ui[name];
function focusMode(enabled) {
  if (enabled && !addon("focus"))
    return toast("Включите фокус в разделе «Фокус и избранное».");
  focused = enabled;
  document.body.classList.toggle("concentrate", focused);
  document.body.classList.remove("peek");
  clearTimeout(edgeTimer);
  edgeTimer = null;
  $("exitFocus").hidden = !focused;
  hide();
  box.focus();
}
$("focusMode").onclick = () => focusMode(true);
$("exitFocus").onclick = () => focusMode(false);
document.addEventListener("pointermove", (e) => {
  if (!focused) return;
  if (e.clientX < 8 && !edgeTimer) {
    edgeTimer = setTimeout(() => {
      if (focused) document.body.classList.add("peek");
    }, 250);
  } else if (e.clientX >= 8) {
    clearTimeout(edgeTimer);
    edgeTimer = null;
    if (!e.target.closest("aside") && menu.hidden)
      document.body.classList.remove("peek");
  }
});
async function saveChoice(op, value, add) {
  await api(op, { value, add });
  await refresh();
  toast(add ? "Добавлено в избранное" : "Убрано из избранного");
}
function setContext(element, fn) {
  element.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    fn();
  });
  element.addEventListener("keydown", (e) => {
    if (e.shiftKey && e.key === "F10") {
      e.preventDefault();
      fn();
    }
  });
}
function bookmarkMenu() {
  if (!addon("browser")) return toast("Включите закладки в настройках.");
  const items = [heading("Закладки")];
  for (const url of config.ui.bookmarks) {
    const a = el("a", "bookmarkLink", url);
    a.href = url;
    a.title = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.onclick = hide;
    const row = el("div", "bookmarkRow");
    row.append(
      a,
      tool("x", "Убрать закладку", () => {
        hide();
        return saveChoice("bookmark", url, false);
      }),
    );
    items.push(row);
  }
  items.push(
    option("plus", "Добавить ссылку", async () => {
      const raw = await dialog(
        "Добавить закладку",
        "HTTPS-ссылка без логина и пароля.",
        "Сохранить",
        "https://",
      );
      if (typeof raw !== "string") return;
      let url;
      try {
        url = new URL(raw);
      } catch {
        return toast("Проверьте адрес.");
      }
      if (
        url.protocol !== "https:" ||
        !url.hostname ||
        url.username ||
        url.password
      )
        return toast("Нужна HTTPS-ссылка без логина и пароля.");
      return saveChoice("bookmark", url.href, true);
    }),
  );
  pop(focused ? $("exitFocus") : $("bookmarks"), items);
}
$("bookmarks").onclick = bookmarkMenu;
thread.addEventListener("contextmenu", (e) => {
  const a = e.target.closest('a[href^="https://"]');
  if (!addon("browser") || !a) return;
  e.preventDefault();
  const saved = config.ui.bookmarks.includes(a.href);
  pop(a, [
    option(
      "bookmark",
      saved ? "Убрать из закладок" : "Сохранить в закладки",
      () => saveChoice("bookmark", a.href, !saved),
    ),
    option("copy", "Копировать ссылку", () => copy(a.href)),
  ]);
});
thread.addEventListener("mouseup", async (e) => {
  if (
    !config?.ui.copySelection ||
    e.button !== 0 ||
    !e.target.closest(".markdown")
  )
    return;
  const selection = window.getSelection();
  if (
    !selection.isCollapsed &&
    thread.contains(selection.anchorNode) &&
    thread.contains(selection.focusNode)
  ) {
    await copy(selection.toString());
    if (config.ui.clearSelection) selection.removeAllRanges();
  }
});
function applyTheme() {
  const u = config.ui,
    root = document.documentElement;
  root.style.setProperty("--zoom", u.scale / 100);
  root.style.setProperty("--rail", u.railWidth + "px");
  root.style.setProperty("--dialog-width", u.chatWidth + "px");
  root.style.setProperty("--font-size", u.fontSize + "px");
  root.classList.toggle("compact", u.density === "compact");
  root.classList.toggle("still", !u.motion || u.prefersReducedMotion);
  root.classList.toggle("wrapCode", u.wrap);
  root.classList.toggle("hideHints", !u.hints);
  $("mark").style.display = u.welcome ? "" : "none";
  updateArt();
  $("suggestions").hidden = !u.suggestions;
  $("hint").textContent =
    u.submit === "ctrlEnter"
      ? "Ctrl+Enter — отправить · Enter — новая строка"
      : "Enter — отправить · Shift+Enter — новая строка";
  $("bookmarks").hidden = !addon("browser");
  $("focusMode").hidden = !addon("focus");
  $("focusMode").title = "Режим фокуса · " + u.keyFocus;
  $("search").querySelector("kbd").textContent = u.keySearch;
  $("new").querySelector("kbd").textContent = u.keyNew.replace("Shift+", "⇧");
  $("settings").title = "Настройки · " + u.keySettings;
  $("collapse").title = $("expand").title = "Боковая панель · " + u.keySidebar;
  $("attach").title = u.paste
    ? "Добавить изображение · Ctrl+V"
    : "Добавить изображение";
  if (!addon("focus") && focused) focusMode(false);
  const t = theme || config.theme;
  const dark =
    t === "dark" ||
    (t === "system" && matchMedia("(prefers-color-scheme:dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  $("theme").replaceChildren(icon(dark ? "sun" : "moon"));
}
$("theme").onclick = () => {
  theme = document.documentElement.classList.contains("dark")
    ? "light"
    : "dark";
  applyTheme();
};
function toggle() {
  if (focused) {
    focusMode(false);
    document.body.classList.remove("minimal");
    return;
  }
  document.body.classList.toggle("minimal");
}
$("expand").onclick = $("collapse").onclick = toggle;
function resize() {
  box.style.height = "auto";
  box.style.height = Math.min(innerHeight * 0.28, box.scrollHeight) + "px";
  saveDraft();
  $("send").disabled = !!loading || (!job && !box.value.trim() && !imgs.length);
}
const commands = [
  ["settings", "settings", "Настройки"],
  ["projects", "folder", "Выбрать проект"],
  ["goal", "target", "Поставить цель или управлять ею"],
  ["create-goal", "target", "Сформулировать и выполнить цель"],
  ["focus", "focus", "Переключить фокус"],
  ["bookmarks", "bookmark", "Закладки"],
  ["login", "new", "Добавить аккаунт"],
  ["plugins", "settings", "Плагины ClawGod"],
  ["mcp", "code", "Серверы MCP"],
  ["system", "new", "Системные инструкции"],
  ["lens", "search", "Анализ проекта"],
  ["new", "chat", "Новый чат"],
];
let commandIndex = 0;
const palette = $("commands");
function closeCommands() {
  palette.hidden = true;
  box.removeAttribute("aria-activedescendant");
}
function selectCommand(i) {
  const rows = palette.children;
  if (!rows.length) return;
  rows[commandIndex]?.setAttribute("aria-selected", "false");
  commandIndex = (i + rows.length) % rows.length;
  const row = rows[commandIndex];
  row.setAttribute("aria-selected", "true");
  box.setAttribute("aria-activedescendant", row.id);
  if (row.offsetTop < palette.scrollTop) palette.scrollTop = row.offsetTop;
  else if (
    row.offsetTop + row.offsetHeight >
    palette.scrollTop + palette.clientHeight
  )
    palette.scrollTop = row.offsetTop + row.offsetHeight - palette.clientHeight;
}
function showCommands() {
  const value = box.value;
  if (job || loading || imgs.length || !/^\/[\p{L}-]*$/u.test(value))
    return closeCommands();
  const q = value.slice(1).toLowerCase();
  const options = commands.filter(
    ([cmd, , label]) => cmd.startsWith(q) || label.toLowerCase().includes(q),
  );
  if (!options.length) return closeCommands();
  palette.replaceChildren();
  for (const [cmd, ic, label] of options) {
    const b = button(ic, "/" + cmd, () => {
      closeCommands();
      box.focus();
      box.value = "/" + cmd + (cmd === "create-goal" ? " " : "");
      resize();
      if (cmd !== "create-goal") send();
    });
    b.tabIndex = -1;
    b.setAttribute("role", "option");
    b.id = "cmd-" + cmd;
    b.append(el("small", "cut", label));
    b.onmousedown = (e) => e.preventDefault();
    palette.append(b);
  }
  const scale = config.ui.scale / 100;
  const top = $("composer").getBoundingClientRect().top / scale;
  palette.style.maxHeight = Math.min(292, Math.max(84, top - 18)) + "px";
  palette.hidden = false;
  selectCommand(0);
}
box.oninput = () => {
  resize();
  showCommands();
};
box.onblur = closeCommands;
const narrowWindow = matchMedia("(max-width:780px)");
narrowWindow.addEventListener("change", (e) => {
  document.body.classList.toggle("minimal", e.matches);
});
window.addEventListener("resize", () => {
  if (!palette.hidden) showCommands();
});
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
function animated() {
  return (
    config.ui.motion &&
    !config.ui.prefersReducedMotion &&
    !reducedMotion.matches
  );
}
function updateArt() {
  const v = $("aurora");
  if (!config) return;
  const active =
    !current &&
    animated() &&
    config.ui.welcome &&
    config.ui.aurora &&
    !document.hidden;
  const src =
    config.ui.sky === "orbit" ? "/art/orbit.webm" : "/art/aurora.webm";
  if (active && v.getAttribute("src") !== src) {
    v.src = src;
    v.muted = true;
  }
  if (active && v.paused)
    v.play().catch(() => {
      v.hidden = true;
    });
  if (!active) v.pause();
  v.hidden = !active;
}
document.addEventListener("visibilitychange", updateArt);
reducedMotion.addEventListener("change", updateArt);
let goal = null;
const goalNames = {
  active: "В работе",
  paused: "Пауза",
  complete: "Готово",
  blocked: "Нужен ответ",
  budgetLimited: "Лимит токенов",
  waiting: "Ожидание",
};
async function goalAction(action) {
  if (!current) return;
  if (
    action === "clear" &&
    !(await dialog("Убрать цель?", goal.objective, "Убрать"))
  )
    return;
  goal = (await api("goal", { id: current, action })).goal;
  showGoal();
}
function showGoal() {
  const bar = $("goalBar");
  bar.replaceChildren();
  bar.hidden = !goal;
  if (!goal) return;
  const info = button(
    "target",
    goalNames[goal.status] + " · " + goal.objective,
    () => goalMenu(info),
    "goalText",
  );
  info.title = goal.objective;
  bar.append(
    info,
    el(
      "small",
      "",
      goal.usage.tokensUsed.toLocaleString("ru-RU") +
        (goal.tokenBudget
          ? " / " + goal.tokenBudget.toLocaleString("ru-RU")
          : "") +
        " ток.",
    ),
  );
  if (goal.status === "active")
    bar.append(button(null, "Пауза", () => goalAction("pause")));
  else if (!job && ["paused", "blocked", "waiting"].includes(goal.status))
    bar.append(button(null, "Продолжить", () => send("/goal resume")));
  bar.append(tool("x", "Убрать цель", () => goalAction("clear")));
}
async function goalMenu(anchor = $("goalButton")) {
  if (!goal) {
    if (job) return toast("Дождитесь окончания ответа.");
    const original = box.value;
    const pending = dialog(
      "Поставить цель",
      "Агент проверит результат и сможет продолжить работу сам. Дополнительные запросы расходуют лимит. Сейчас разрешено продолжений: " +
        config.ui.goalRounds +
        ".",
      "Начать",
      original,
    );
    $("entry").placeholder = "Что сделать и как проверить результат?";
    const objective = await pending;
    if (typeof objective === "string" && objective.trim() && !job) {
      box.value = "/goal " + objective.trim();
      resize();
      await send();
    }
    return;
  }
  pop(anchor, [
    heading(goalNames[goal.status] + " · " + goal.usage.activeSeconds + " с"),
    el("div", "engineInfo", goal.objective),
    ...(goal.blockedReason || goal.waitingReason
      ? [el("div", "engineInfo", goal.blockedReason || goal.waitingReason)]
      : []),
    option("copy", "Копировать цель", () => copy(goal.objective)),
    option("trash", "Убрать цель", () => goalAction("clear")),
  ]);
}
$("goalButton").onclick = () => goalMenu();
function compose() {
  updateArt();
  showGoal();
  const full = config.ui["permissions.defaultMode"] === "bypassPermissions";
  const engineMode =
    config.ui.codeMode === "only" ? "Только Code Mode" : "ClawGod · Гибридный";
  $("mode").querySelector("span").textContent = full
    ? "Полный доступ"
    : engineMode;
  $("mode").title = full
    ? engineMode + " · Команды и правка файлов без подтверждения"
    : "Инструменты агента и Code Mode";
  $("model").querySelector("span").textContent = modelName(model);
  $("effort").querySelector("span").textContent = levels[effort];
  $("project").querySelector("span").textContent = folder
    ? folderName(folder)
    : "Выбрать проект";
  $("project").title = folder || "Выбрать проект";
  $("title").replaceChildren(el("span", "", selected()?.title || "Новый чат"));
  if (current) $("title").append(icon("down"));
  $("title").disabled = !current;
  $("send").replaceChildren(icon(job ? "stop" : "up"));
  $("send").title = job
    ? "Остановить ответ"
    : "Отправить · " +
      (config.ui.submit === "ctrlEnter" ? "Ctrl+Enter" : "Enter");
  $("send").setAttribute("aria-label", $("send").title);
  for (let id of ["model", "effort"]) $(id).disabled = !!job || loading;
  $("suggestions").replaceChildren();
  const samples = [
    [
      "folder",
      "Изучить проект",
      "Изучи структуру проекта и расскажи, как он устроен. Пока ничего не меняй.",
    ],
    [
      "search",
      "Проверить изменения",
      "Проверь последние изменения в проекте и укажи возможные ошибки. Не меняй файлы.",
    ],
    [
      "code",
      "Запустить тесты",
      "Определи, как запускаются тесты проекта, и проверь их. Расскажи, что нашёл.",
    ],
  ];
  document.title =
    job && config.ui.progressTitle ? "Работаю · OpenCodex" : "OpenCodex • Чат";
  for (const [ic, label, s] of samples)
    $("suggestions").append(
      button(ic, label, () => {
        box.value += s;
        resize();
        box.focus();
      }),
    );
  resize();
}
$("model").onclick = () =>
  pop($("model"), [
    heading("Модель"),
    ...config.models.map((m) =>
      option(
        "agent",
        modelName(m),
        () => {
          model = m;
          customModel = true;
          compose();
        },
        model === m,
      ),
    ),
  ]);
$("effort").onclick = () =>
  pop($("effort"), [
    heading("Уровень рассуждения"),
    ...config.efforts.map((k) =>
      option(
        null,
        levels[k],
        () => {
          effort = k;
          customEffort = true;
          compose();
        },
        k === effort,
      ),
    ),
  ]);
$("mode").onclick = () =>
  pop($("mode"), [
    heading(
      config.ui.codeMode === "only"
        ? "Только Code Mode"
        : "Инструменты + Code Mode",
    ),
    option("target", "Цель агента", () => goalMenu()),
    option("code", "Серверы MCP", () => settings("mcp")),
    option("new", "Инструкции", () => settings("system")),
    option("settings", "Плагины", () => settings("plugins")),
    option("agent", "Инструменты и шаги", () => settings("agent")),
    option("folder", "Доступ и разрешения", () => settings("safety")),
    option("code", "Настройки ClawGod", () => settings("claw")),
  ]);
function quota(a, total = false, compact = false) {
  const u = config.ui,
    out = el("small", "quotaValues");
  for (const [k, label, visible] of [
    [300, "5 ч", u.statusShort],
    [10080, "7 дн", u.statusWeek],
  ]) {
    if (!visible) continue;
    const nums = config.accounts.map((row) => row[k]).filter(Number.isFinite);
    const sum = nums.reduce((x, y) => x + y, 0);
    const n = total
      ? nums.length
        ? Math.round((sum / nums.length) * 10) / 10
        : null
      : a[k];
    const part = el(
      "span",
      "",
      label +
        "  " +
        amount(n) +
        (total && !compact && nums.length && u.statusRaw
          ? " (" + Math.round(sum * 10) / 10 + "/" + nums.length * 100 + ")"
          : ""),
    );
    if (u.statusColor && n != null)
      part.className =
        n <= u.critical ? "critical" : n <= u.warning ? "warning" : "healthy";
    if (out.childElementCount) out.append(document.createTextNode(" · "));
    out.append(part);
  }
  return out;
}
function account() {
  const u = config.ui,
    a = config.accounts.find((a) => a.active);
  $("avatar").textContent =
    a && u.statusAccount ? "№" + a.id.slice(7) : a ? "GPT" : "+";
  const who = $("identity");
  who.replaceChildren(
    document.createTextNode(
      a
        ? u.statusAccount
          ? "Аккаунт №" + a.id.slice(7)
          : "Аккаунты"
        : "Войти в ChatGPT",
    ),
  );
  if (!a) who.append(el("small", "", "По коду устройства"));
  else if (u.status) {
    if (u.statusAccount) who.append(quota(a));
    if (u.statusTotals && (u.statusShort || u.statusWeek)) {
      const line = quota(null, true, true);
      line.prepend(document.createTextNode("Всего · "));
      who.append(line);
    }
  }
}
function settings(section = "model") {
  const dlg = $("preferences"),
    frame = $("panelFrame");
  if (typeof section !== "string") section = "model";
  $("returnChat").textContent = "←  Вернуться к агенту";
  dlg.showModal();
  const go = () =>
    frame.contentWindow.postMessage(
      {
        section,
        folder,
        connections:
          messages.findLast((m) => m.engine)?.engine.connections || [],
      },
      location.origin,
    );
  if (!frame.getAttribute("src")) {
    frame.onload = go;
    frame.src = "/settings#" + token;
  } else go();
}
$("returnChat").onclick = () => $("preferences").close();
$("preferences").onclose = () => {
  box.focus();
  refresh();
};
function login() {
  return api("login").then(() => toast("Окно входа открыто."));
}
$("account").onclick = () => {
  const items = [heading("Остаток лимитов")];
  for (const a of config.accounts) {
    const row = el(
      "div",
      "quota",
      "Аккаунт №" +
        a.id.slice(7) +
        (a.active ? "   ·   Активен" : a.limited ? "   ·   Пауза" : ""),
    );
    row.append(quota(a));
    items.push(row);
  }
  if (config.ui.statusTotals) {
    const row = el("div", "quota", "Все аккаунты");
    row.append(quota(null, true));
    items.push(row);
  }
  pop($("account"), [
    ...items,
    el("hr"),
    option("refresh", "Обновить лимиты", async () => {
      await api("refresh");
      toast("Обновляю лимиты…");
      setTimeout(refresh, 2800);
    }),
    option("plus", "Добавить аккаунт", login),
    option("settings", "Управление аккаунтами", () => settings("accounts")),
  ]);
};
$("settings").onclick = settings;
function paths() {
  return [
    ...new Set(
      [
        ...config.paths,
        folder,
        ...list.map((x) => x.folder),
        ...[...draftKeys]
          .filter((k) => k.startsWith("@"))
          .map((k) => k.slice(1)),
      ].filter(Boolean),
    ),
  ];
}
function age(t) {
  let n = Math.floor((Date.now() - t) / 60000);
  return n < 1
    ? "сейчас"
    : n < 60
      ? n + " мин"
      : n < 1440
        ? Math.floor(n / 60) + " ч"
        : Math.floor(n / 1440) + " д";
}
function library() {
  const folders = $("folders");
  folders.replaceChildren();
  for (const path of paths()) {
    const b = button(
      "folder",
      folderName(path),
      () => newChat(path),
      path === folder ? "active" : "",
    );
    b.title = path;
    if (draftKeys.has("@" + path))
      b.append(el("small", "draftBadge", "Черновик"));
    if (addon("sidebar")) {
      const pinned = config.paths.includes(path);
      if (pinned) b.append(icon("pin"));
      setContext(b, () =>
        pop(b, [
          option("pin", pinned ? "Открепить проект" : "Закрепить проект", () =>
            saveChoice("projectPin", path, !pinned),
          ),
          option("copy", "Копировать путь", () => copy(path)),
        ]),
      );
    }
    folders.append(b);
  }
  if (!folders.childElementCount)
    folders.append(button("folder", "Открыть папку", choose, "choose"));
  const links = $("savedLinks");
  links.replaceChildren();
  if (addon("browser") && config.ui.bookmarks.length) {
    links.append(heading("Закладки"));
    for (const url of config.ui.bookmarks) {
      const link = el("a", "bookmarkLink");
      link.append(icon("bookmark"), el("span", "cut", new URL(url).hostname));
      link.href = url;
      link.title = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      setContext(link, () =>
        pop(link, [
          option("trash", "Убрать из закладок", () =>
            saveChoice("bookmark", url, false),
          ),
        ]),
      );
      links.append(link);
    }
  }
  const history = $("history");
  history.replaceChildren();
  for (const pinned of [1, 0]) {
    let rows = list.filter((x) => (addon("sidebar") ? x.pinned : 0) === pinned);
    if (!pinned)
      rows = rows
        .sort((a, b) => b.updated - a.updated)
        .filter(
          (x, i) =>
            i < config.ui.recentCount ||
            draftKeys.has(x.id) ||
            x.id === current ||
            Object.hasOwn(running, x.id),
        );
    if (pinned && !rows.length) continue;
    history.append(heading(pinned ? "Закреплённые" : "Недавние чаты"));
    for (const row of rows) {
      const wrap = el("div", "listRow" + (row.id === current ? " active" : ""));
      const b = button(
        pinned ? "pin" : null,
        row.title,
        () => openChat(row.id),
        "recent",
      );
      b.title = row.title;
      setContext(b, () => chatMenu(row, wrap));
      if (draftKeys.has(row.id) && !Object.hasOwn(running, row.id))
        b.append(el("small", "draftBadge", "Черновик"));
      else if (config.ui.chatTimes || Object.hasOwn(running, row.id))
        b.append(
          el(
            "time",
            "",
            Object.hasOwn(running, row.id)
              ? running[row.id]
                ? "Ответить"
                : "•••"
              : age(row.updated),
          ),
        );
      const more = tool("more", "Действия с чатом", () => chatMenu(row, wrap));
      more.className = "more";
      wrap.append(b, more);
      history.append(wrap);
    }
  }
  if (!list.length)
    history.append(el("div", "noHistory", "Здесь появятся ваши диалоги"));
}
async function chatMenu(row, anchor) {
  const id = row.id;
  async function change(op, args = {}) {
    list = (await api(op, { id, ...args })).history;
    if (op === "delete") forgetDraft(id);
    if (op === "delete" && current === id) {
      current = null;
      newChat();
      return;
    }
    library();
    compose();
  }
  pop(anchor, [
    ...(addon("sidebar")
      ? [
          option("pin", row.pinned ? "Открепить" : "Закрепить", () =>
            change("pin"),
          ),
        ]
      : []),
    option("new", "Переименовать", async () => {
      const title = await dialog("Название чата", "", "Сохранить", row.title);
      if (typeof title === "string") await change("rename", { title });
    }),
    option("code", "Открыть ветку в терминале", async () => {
      if (
        await dialog(
          "Продолжить в ClawGod?",
          "Откроется независимая ветка этого диалога в терминале со всеми командами клиента.",
          "Открыть",
        )
      )
        await api("terminal", { id });
    }),
    option("download", "Сохранить как Markdown", async () => {
      const data = await api("read", { id }),
        s = data.body
          .map(
            (m) =>
              "## " +
              (m.role === "user" ? "Вы" : "OpenCodex") +
              "\n\n" +
              m.text,
          )
          .join("\n\n");
      const a = el("a");
      a.href = URL.createObjectURL(
        new Blob(["# " + row.title + "\n\n" + s], {
          type: "text/markdown;charset=utf-8",
        }),
      );
      a.download = "claude-gpt.md";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }),
    el("hr"),
    option("trash", "Удалить из истории", async () => {
      if (
        await dialog(
          "Удалить чат?",
          "«" +
            row.title +
            "» исчезнет из истории этого окна. Файлы проекта и журнал Claude Code останутся на диске.",
          "Удалить",
        )
      )
        await change("delete");
    }),
  ]);
}
$("title").onclick = () => {
  if (selected()) chatMenu(selected(), $("title"));
};
function search() {
  const entry = $("entry"),
    results = $("results");
  const done = dialog("Поиск по чатам", "", "", "");
  entry.placeholder = "Название, сообщение или путь проекта";
  let delay,
    active = 0;
  function select(index) {
    const rows = results.querySelectorAll("button");
    if (!rows.length) return;
    rows[active]?.classList.remove("chosen");
    active = (index + rows.length) % rows.length;
    rows[active].classList.add("chosen");
    rows[active].scrollIntoView({ block: "nearest" });
  }
  entry.onkeydown = (e) => {
    if (e.isComposing) return;
    if (e.key === "Enter") {
      e.preventDefault();
      results.querySelector(".chosen")?.click();
    }
    if (["ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      select(active + (e.key === "ArrowDown" ? 1 : -1));
    }
  };
  async function find(id) {
    const q = entry.value.trim().replace(/\s+/g, " ");
    const hits = q ? (await api("find", { q })).hits : null;
    if (id !== queryID || !modal.open) return;
    results.replaceChildren();
    for (const row of list) {
      if (hits && !Object.hasOwn(hits, row.id)) continue;
      const hit = hits?.[row.id];
      const b = button(
        "chat",
        "",
        async () => {
          modal.close();
          await openChat(row.id);
          if (current !== row.id || hit?.position == null) return;
          const target = thread.children[hit.position];
          if (!target) return;
          target.scrollIntoView({ block: "center" });
          target.classList.add("located");
          setTimeout(() => target.classList.remove("located"), 2600);
        },
        "match",
      );
      const lines = el("span", "matchLines");
      lines.append(el("strong", "cut", row.title));
      const preview = hit?.snippet || row.folder;
      if (preview) {
        const detail = el("span", "excerpt");
        const at = q ? preview.toLowerCase().indexOf(q.toLowerCase()) : -1;
        if (at >= 0)
          detail.append(
            preview.slice(0, at),
            el("mark", "", preview.slice(at, at + q.length)),
            preview.slice(at + q.length),
          );
        else detail.textContent = preview;
        lines.append(detail);
      }
      b.append(lines, el("time", "", age(row.updated)));
      results.append(b);
    }
    if (!results.childElementCount)
      results.append(
        el("p", "noHistory", q ? "Ничего не найдено" : "Пока нет чатов"),
      );
    select(0);
  }
  entry.oninput = () => {
    clearTimeout(delay);
    const id = ++queryID;
    results.replaceChildren();
    delay = setTimeout(() => find(id), 120);
  };
  done.then(() => {
    ++queryID;
    clearTimeout(delay);
    entry.onkeydown = null;
  });
  find(++queryID);
}
$("search").onclick = search;

// A new conversation belongs to a folder, including the no-project workspace.
// Existing chats use their own UUID. Never send draft text to the model on load.
const draftKey = () => current || "@" + folder;
let draftKeys = new Set(),
  activeDraft = null;
function draftStatus() {
  const d = activeDraft,
    status = $("draftStatus");
  status.hidden =
    !d || !(d.error || d.dirty || d.pending || d.rev || d.reading);
  if (status.hidden) return;
  status.classList.toggle("failed", !!d.error);
  status.textContent = d.conflict
    ? "Две версии · Сравнить"
    : d.error
      ? "Не сохранено · Повторить"
      : d.reading
        ? "Загрузка…"
        : d.pending || d.dirty
          ? "Сохранение…"
          : "Черновик сохранён";
  status.title =
    d.error ||
    "Хранится на этом компьютере. Очистите поле и вложения, чтобы удалить.";
}
function saveDraft(now = false) {
  const d = activeDraft;
  if (!d || d.reading || loading) return;
  if (d.text !== box.value || d.images !== imgs) {
    d.text = box.value;
    d.images = imgs;
    d.dirty = true;
  }
  if (!d.dirty) return;
  clearTimeout(d.timer);
  if (now) flushDraft(d);
  else d.timer = setTimeout(() => flushDraft(d), 380);
  draftStatus();
}
async function flushDraft(d) {
  clearTimeout(d.timer);
  if (d.pending) return d.pending;
  if (!d.dirty || d.deleted || d.conflict) return;
  d.dirty = false;
  d.error = "";
  const images = d.images;
  const request = { id: d.id, rev: d.rev, text: d.text };
  if (images !== d.savedImages) request.images = images;
  d.pending = api("writeDraft", request)
    .then(({ rev, conflict }) => {
      if (d.deleted) return;
      if (conflict) {
        d.conflict = true;
        throw Error("Другая версия в соседнем окне. Нажмите «Сравнить».");
      }
      d.rev = rev;
      d.savedImages = images;
      const changed = draftKeys.has(d.id) !== !!rev;
      if (rev) draftKeys.add(d.id);
      else draftKeys.delete(d.id);
      if (changed) library();
    })
    .catch((e) => {
      d.dirty = true;
      d.error = e.message;
      toast("Черновик не сохранён. " + d.error);
    })
    .finally(() => {
      d.pending = null;
      if (!d.error && d.dirty && !d.deleted && !d.sending) flushDraft(d);
      draftStatus();
    });
  draftStatus();
  return d.pending;
}
$("draftStatus").onclick = async () => {
  const d = activeDraft;
  if (!d || loading) return;
  if (!d.conflict) {
    if (d.error) flushDraft(d);
    return;
  }
  const other = await api("draft", { id: d.id });
  if (d !== activeDraft) return;
  const preview = (x) =>
    [
      x.text.slice(0, 240) + (x.text.length > 240 ? "…" : ""),
      x.images.length ? "Фото · " + x.images.length : "",
    ]
      .filter(Boolean)
      .join("\n") || "Пусто";
  const choice = dialog(
    "Какую версию оставить?",
    "В этом окне\n" + preview(d) + "\n\nНа диске\n" + preview(other),
    "Сохранить мою",
  );
  $("back").textContent = "Загрузить с диска";
  $("back").onclick = () => modal.close("disk");
  const overwrite = await choice;
  $("back").textContent = "Отмена";
  $("back").onclick = () => modal.close();
  if (d !== activeDraft || (!overwrite && modal.returnValue !== "disk")) return;
  d.error = "";
  d.conflict = false;
  d.rev = other.rev;
  d.savedImages = other.images;
  if (overwrite) await flushDraft(d);
  else {
    Object.assign(d, other, { dirty: false });
    if (d.rev) draftKeys.add(d.id);
    else draftKeys.delete(d.id);
    restoreDraft();
    library();
    box.focus();
  }
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) saveDraft(true);
});
function restoreDraft() {
  closeCommands();
  const id = draftKey();
  let d = drafts.get(id);
  if (!d) {
    const empty = [];
    d = {
      id,
      text: "",
      images: empty,
      savedImages: empty,
      rev: null,
      reading: draftKeys.has(id),
    };
    drafts.set(id, d);
    if (d.reading)
      api("draft", { id })
        .then((data) => {
          if (d.deleted) return;
          Object.assign(d, data, { reading: false, savedImages: data.images });
          if (!d.rev) draftKeys.delete(id);
          if (d === activeDraft) {
            restoreDraft();
            box.focus();
            library();
          }
        })
        .catch((e) => {
          drafts.delete(id);
          if (d === activeDraft)
            toast(
              "Не удалось загрузить черновик. Откройте чат ещё раз. " +
                e.message,
            );
        });
  }
  activeDraft = d;
  box.readOnly = !!d.reading;
  $("attach").disabled = box.readOnly;
  box.value = d.text;
  imgs = d.images;
  attachments();
  draftStatus();
}
function forgetDraft(id) {
  const d = drafts.get(id);
  if (d) {
    clearTimeout(d.timer);
    d.deleted = true;
  }
  if (d === activeDraft) activeDraft = null;
  drafts.delete(id);
  draftKeys.delete(id);
}
function view() {
  if (innerWidth <= 780) document.body.classList.add("minimal");
  chat.classList.toggle("empty", !current);
  $("approval").hidden = true;
  $("approval").dataset.id = "";
  thread.replaceChildren(...messages.map((m) => message(m)));
  library();
  compose();
  box.focus();
  bottom();
}
function canLeave() {
  return !loading;
}
function newChat(path = "") {
  if (!canLeave()) return;
  saveDraft(true);
  job = null;
  stamp++;
  current = null;
  updated = 0;
  folder = path;
  model = config.model;
  effort = config.effort;
  customModel = customEffort = false;
  goal = null;
  messages = [];
  restoreDraft();
  view();
}
$("new").onclick = () => newChat();
async function openChat(id) {
  if (!canLeave()) return;
  const s = ++stamp;
  const r = await api("read", { id });
  if (s !== stamp || loading) return;
  saveDraft(true);
  current = id;
  const row = selected();
  customModel = customEffort = false;
  folder = row.folder;
  model = row.model;
  effort = row.effort;
  updated = r.updated;
  goal = r.goal;
  messages = r.body;
  restoreDraft();
  job = r.busy ? { id } : null;
  view();
  if (r.busy) {
    rev = -1;
    poll(job);
  }
}
async function choose() {
  if (!canLeave()) return;
  const { folder: path } = await api("choose");
  if (!path) return;
  if (
    !(await dialog(
      "Открыть проект?",
      path +
        "\n\nОткрывайте только доверенные проекты. ClawGod загружает правила, навыки, хуки и серверы MCP проекта. Они могут выполнять команды.",
      "Открыть",
    ))
  )
    return;
  newChat(path);
}
$("addFolder").onclick = choose;
$("project").onclick = () =>
  pop(focused ? $("exitFocus") : $("project"), [
    heading("Новый чат в проекте"),
    option("chat", "Без проекта", () => newChat(), !folder),
    ...paths().map((path) =>
      option("folder", folderName(path), () => newChat(path), path === folder),
    ),
    el("hr"),
    option("folderplus", "Открыть другую папку", choose),
  ]);
function picture(url) {
  const img = el("img");
  img.src = url;
  img.alt = "Изображение";
  img.onclick = () => showImage(url);
  return img;
}
function attachments() {
  closeCommands();
  $("attachments").replaceChildren(
    ...imgs.map((url, i) => {
      const t = el("div", "thumb");
      t.append(
        picture(url),
        tool("x", "Убрать изображение", () => {
          if (loading) return;
          imgs = imgs.filter((_, index) => index !== i);
          attachments();
        }),
      );
      return t;
    }),
  );
  resize();
}
async function attach(files) {
  if (loading || box.readOnly) return;
  if (imgs.length + files.length > 6)
    return toast("До шести изображений за раз.");
  const s = stamp,
    added = [];
  for (const file of files) {
    if (
      !["image/png", "image/jpeg", "image/gif", "image/webp"].includes(
        file.type,
      )
    )
      return toast("Поддерживаются PNG, JPG, WebP и GIF.");
    if (file.size > 5 * 1024 ** 2)
      return toast("Размер одного изображения — до 5 МБ.");
    const url = await new Promise((resolve, reject) => {
      const f = new FileReader();
      f.onload = () => resolve(f.result);
      f.onerror = () => reject(Error("Ошибка чтения файла."));
      f.readAsDataURL(file);
    });
    added.push(url);
  }
  if (s !== stamp || loading || box.readOnly) return;
  if (imgs.length + added.length > 6)
    return toast("До шести изображений за раз.");
  const next = [...imgs, ...added];
  const bytes = next.reduce(
    (n, url) =>
      n +
      ((url.length - url.indexOf(",") - 1) * 3) / 4 -
      (url.endsWith("==") ? 2 : url.endsWith("=") ? 1 : 0),
    0,
  );
  if (bytes > 12 * 1024 ** 2)
    return toast("Общий размер изображений — до 12 МБ.");
  imgs = next;
  attachments();
  box.focus();
}
$("attach").onclick = () => $("file").click();
$("file").onchange = (e) => {
  attach(Array.from(e.target.files));
  e.target.value = "";
};
document.addEventListener("paste", (e) => {
  if (!modal.open && config?.ui.paste && e.clipboardData.files.length) {
    e.preventDefault();
    attach(e.clipboardData.files);
  }
});
document.addEventListener("dragover", (e) => {
  if (e.dataTransfer.types.includes("Files")) {
    e.preventDefault();
    $("drop").hidden = !config?.ui.drop;
  }
});
document.addEventListener("dragleave", (e) => {
  if (!e.relatedTarget) $("drop").hidden = true;
});
document.addEventListener("drop", (e) => {
  e.preventDefault();
  $("drop").hidden = true;
  if (!modal.open && config?.ui.drop) attach(e.dataTransfer.files);
});
async function copy(text) {
  await navigator.clipboard.writeText(text);
  toast("Скопировано");
}
function message(m, phase = "") {
  const root = el("div", m.role);
  if (m.role === "user") {
    if (m.images?.length) {
      const pics = el("div", "pictures");
      pics.append(...m.images.map(picture));
      root.append(pics);
    }
    if (m.text) root.append(el("div", "bubble", m.text));
    return root;
  }
  const by = el("div", "by"),
    logo = el("i", "logo");
  const avatar = el("img");
  avatar.alt = "";
  const sprite = phase
    ? phase.includes("разрешение") || phase.includes("Вопрос")
      ? "ask"
      : "think"
    : "done";
  avatar.src =
    config.ui.sprites && animated() && !m.error
      ? "/art/" + sprite + ".gif"
      : "/art/fox.png";
  logo.append(avatar);
  by.append(
    logo,
    el("strong", "", "OpenCodex"),
    el(
      "span",
      "",
      config.ui.status
        ? [
            config.ui.statusModel && modelName(m.model),
            config.ui.statusEffort && levels[m.effort],
            config.ui.statusProject && folder && folderName(folder),
          ]
            .filter(Boolean)
            .join("  ·  ")
        : "",
    ),
  );
  if (m.engine && config.ui.steps) {
    const e = m.engine;
    const badge = button(
      null,
      m.engine.mode === "only" ? "Code Mode" : "Гибридный",
      () =>
        pop(badge, [
          heading(
            "ClawGod · " +
              (m.engine.mode === "only" ? "Code Mode" : "Гибридный"),
          ),
          el(
            "div",
            "engineInfo",
            "Инструменты · " +
              e.tools +
              "  /  Навыки · " +
              e.skills +
              "  /  Плагины · " +
              e.plugins +
              "  /  MCP · " +
              e.mcp,
          ),
          option("settings", "Управление плагинами", () => settings("plugins")),
          ...e.commands.map((c) =>
            option("code", "/" + c, () => {
              box.value = "/" + c + " ";
              resize();
              box.focus();
            }),
          ),
        ]),
      "engineBadge",
    );
    by.append(badge);
  }
  root.append(by);
  if (m.steps?.length && config.ui.steps && config.ui.viewMode !== "focus") {
    const t = el("details", "tools");
    t.open = config.ui.viewMode === "verbose";
    t.append(el("summary", "", "Действия в проекте · " + m.steps.length));
    for (const s of m.steps)
      t.append(
        el(
          "div",
          "",
          (s.parent ? "↳ " : "") +
            (s.state === "done" ? "✓ " : s.state === "error" ? "× " : "· ") +
            s.name +
            "  " +
            s.label,
        ),
      );
    root.append(t);
  }
  const md = el("div", "markdown");
  if (config.ui.raw) {
    md.textContent = m.text;
    md.style.whiteSpace = "pre-wrap";
  } else md.innerHTML = m.html || "";
  for (const pre of md.querySelectorAll("pre")) {
    const wrap = el("div", "snippet"),
      head = el(
        "div",
        "",
        pre.querySelector("code")?.className.replace("language-", "") || "Код",
      );
    head.append(tool("copy", "Копировать код", () => copy(pre.textContent)));
    pre.replaceWith(wrap);
    wrap.append(head, pre);
  }
  root.append(md);
  if (m.error) root.append(el("div", "error", m.error));
  if (phase) root.append(el("div", "phase", phase));
  else {
    const a = el("div", "msgActions");
    const u = config.ui,
      info = [];
    if (u.duration && m.seconds != null) info.push(m.seconds + " с");
    if (u.usage && m.tokens)
      info.push(m.tokens.toLocaleString("ru-RU") + " ток.");
    if (u.status && u.statusContext && m.tokens)
      info.push(
        "Контекст ≈ " + Math.round((m.tokens / u.contextWindow) * 100) + "%",
      );
    if (info.length) a.append(el("small", "", info.join(" · ")));
    if (m.text) a.append(tool("copy", "Копировать ответ", () => copy(m.text)));
    a.append(
      tool("new", "Вернуть запрос в поле ввода", async () => {
        if (box.readOnly) return;
        if (
          (box.value || imgs.length) &&
          !(await dialog(
            "Заменить черновик?",
            "Текущий текст и вложения будут заменены предыдущим запросом.",
            "Заменить",
          ))
        )
          return;
        const src = messages[messages.indexOf(m) - 1];
        if (src?.role === "user") {
          box.value = src.text;
          imgs = [...src.images];
          attachments();
          box.focus();
        }
      }),
    );
    root.append(a);
  }
  return root;
}
function bottom() {
  scroll.scrollTop = scroll.scrollHeight;
}
function approval(prompt) {
  const pane = $("approval");
  if (!prompt) {
    pane.hidden = true;
    pane.dataset.id = "";
    return;
  }
  if (pane.dataset.id === prompt.id) return;
  pane.hidden = false;
  pane.dataset.id = prompt.id;
  const answerFields = [];
  async function decide(allow) {
    const answers = Object.fromEntries(
      answerFields.map(([key, read]) => [key, read()]),
    );
    await api("allow", { id: current, request: prompt.id, allow, answers });
    pane.hidden = true;
  }
  if (prompt.questions?.length) {
    pane.replaceChildren(el("b", "", "Вопрос от ClawGod"));
    for (const [index, q] of prompt.questions.entries()) {
      const field = el("fieldset");
      field.append(el("legend", "", q.question));
      for (const opt of q.options || []) {
        const label = el("label"),
          radio = el("input");
        radio.type = q.multiSelect ? "checkbox" : "radio";
        radio.name = "q" + index;
        radio.value = opt.label;
        label.append(
          radio,
          el(
            "span",
            "",
            opt.label + (opt.description ? " · " + opt.description : ""),
          ),
        );
        field.append(label);
      }
      const custom = el("input");
      custom.placeholder = "Свой ответ";
      custom.maxLength = 8000;
      field.append(custom);
      pane.append(field);
      answerFields.push([
        q.question,
        () =>
          custom.value.trim() ||
          [...field.querySelectorAll("input:checked")]
            .map((x) => x.value)
            .join(", "),
      ]);
    }
    pane.append(
      button(null, "Ответить", () => decide(true), "primary"),
      button(null, "Пропустить", () => decide(false)),
    );
    return;
  }
  pane.replaceChildren(
    el(
      "b",
      "",
      "Разрешить действие " +
        prompt.tool +
        "?" +
        (prompt.count > 1 ? " · В очереди " + prompt.count : ""),
    ),
    ...(config.ui.permissionHint
      ? [
          el(
            "small",
            "",
            ["Write", "Edit"].includes(prompt.tool)
              ? "ClawGod запрашивает изменение файла. Проверьте путь и содержимое."
              : "Разрешение действует один раз. Проверьте аргументы команды.",
          ),
        ]
      : []),
    el("pre", "", prompt.details),
    button(null, "Разрешить один раз", () => decide(true), "primary"),
    button(null, "Отклонить", () => decide(false)),
  );
}
async function poll(turn) {
  if (turn !== job) return;
  try {
    const r = await api("poll", { id: turn.id, rev });
    if (turn !== job) return;
    if (r.msg) {
      if (r.prompt && $("preferences").open)
        $("returnChat").textContent = "Агент ждёт ответа · Вернуться";
      const follow =
        scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 110;
      const prev = $("stream"),
        next = message(r.msg, r.done ? "" : r.phase);
      if (!r.done) next.id = "stream";
      if (prev) {
        if (
          prev.querySelector("details")?.open &&
          next.querySelector("details")
        )
          next.querySelector("details").open = true;
        prev.replaceWith(next);
      } else thread.append(next);
      approval(r.prompt);
      if (r.done) {
        goal = r.goal;
        delete running[turn.id];
        job = null;
        messages.push(r.msg);
        updated = r.updated;
        list = r.history;
        compose();
        library();
        refresh();
      }
      rev = r.rev;
      if (follow && config.ui.autoScrollEnabled) bottom();
    }
    turn.fail = 0;
  } catch (e) {
    turn.fail = (turn.fail || 0) + 1;
    if (turn.fail === 3)
      toast("Нет связи с приложением. Повторяю подключение…");
  }
  if (job === turn) setTimeout(() => poll(turn), turn.fail ? 1800 : 220);
}
async function send(override) {
  if (!config || loading || activeDraft?.reading) return;
  closeCommands();
  if (job) {
    await api("stop", { id: job.id });
    return;
  }
  const injected = typeof override === "string";
  const text = injected ? override : box.value.trim();
  if (!text && !imgs.length) return;
  if (
    !imgs.length &&
    [
      "/settings",
      "/mcp",
      "/system",
      "/lens",
      "/login",
      "/new",
      "/focus",
      "/bookmarks",
      "/projects",
      "/plugins",
      "/gpt-plugins",
    ].includes(text)
  ) {
    box.value = "";
    resize();
    if (text === "/plugins" || text === "/gpt-plugins")
      return settings("plugins");
    if (text === "/mcp") return settings("mcp");
    if (text === "/system") return settings("system");
    if (text === "/lens") return settings("claw");
    if (text === "/new") return newChat();
    if (text === "/focus") return focusMode(!focused);
    if (text === "/bookmarks") return bookmarkMenu();
    if (text === "/projects") return $("project").click();
    return text === "/settings" ? settings() : login();
  }
  let objective,
    replace = false,
    resumeGoal = false;
  const goalMatch = text.match(/^\/(goal|create-goal)(?:\s+([\s\S]*))?$/);
  if (goalMatch) {
    const arg = (goalMatch[2] || "").trim();
    if (!arg) {
      box.value = "";
      resize();
      return goalMenu();
    }
    if (["pause", "clear", "copy"].includes(arg)) {
      box.value = "";
      resize();
      if (!goal) return toast("Пока нет цели.");
      return arg === "copy" ? copy(goal.objective) : goalAction(arg);
    }
    if (arg === "resume") {
      if (!goal || !["paused", "waiting", "blocked"].includes(goal.status))
        return toast("Нет цели для продолжения.");
      resumeGoal = true;
    } else {
      objective = arg;
      if (goal && goal.status !== "complete") {
        replace = await dialog(
          "Заменить текущую цель?",
          goal.objective,
          "Заменить",
        );
        if (!replace) return;
      }
    }
  }
  if (!config.accounts.length) {
    toast("Сначала подключите аккаунт ChatGPT.");
    return login();
  }
  const sent = injected ? null : activeDraft;
  if (sent) {
    clearTimeout(sent.timer);
    sent.sending = true;
  }
  loading = true;
  box.readOnly = true;
  $("attach").disabled = true;
  compose();
  try {
    const user = { role: "user", text, images: injected ? [] : [...imgs] };
    if (sent?.pending) await sent.pending;
    if (sent?.conflict)
      throw Error("Сначала выберите версию черновика под полем ввода.");
    const r = await api("start", {
      draftRev: sent?.rev,
      id: current,
      updated,
      folder,
      model,
      effort,
      text,
      images: user.images,
      objective,
      resumeGoal,
      replace,
    });
    if (sent) forgetDraft(sent.id);
    current = r.id;
    goal = r.goal;
    updated = r.updated;
    list = r.history;
    messages.push(user);
    stamp++;
    if (!injected) {
      box.value = "";
      restoreDraft();
    }
    chat.classList.remove("empty");
    thread.append(message(user));
    running[current] = false;
    job = { id: current };
    rev = -1;
    library();
    bottom();
    poll(job);
  } catch (error) {
    if (sent?.rev && !sent.deleted && !sent.conflict) {
      const saved = await api("draft", { id: sent.id }).catch(() => null);
      if (saved && saved.rev !== sent.rev) {
        sent.conflict = sent.dirty = true;
        sent.error = "Сохранённая версия изменилась в другом окне.";
        draftStatus();
      }
    }
    throw error;
  } finally {
    loading = false;
    if (sent) {
      sent.sending = false;
      if (!sent.deleted) saveDraft();
    }
    box.readOnly = false;
    $("attach").disabled = false;
    compose();
    box.focus();
  }
}
$("send").onclick = send;
box.addEventListener("keydown", (e) => {
  if (!palette.hidden && !e.isComposing) {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      closeCommands();
      return;
    }
    if (["ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      selectCommand(commandIndex + (e.key === "ArrowDown" ? 1 : -1));
      return;
    }
    if (e.key === "Tab" && !e.shiftKey) {
      e.preventDefault();
      box.value =
        palette.children[commandIndex].querySelector("span").textContent;
      closeCommands();
      resize();
      return;
    }
    if (
      e.key === "Enter" &&
      !e.shiftKey &&
      (config.ui.submit !== "ctrlEnter" || e.ctrlKey)
    ) {
      e.preventDefault();
      palette.children[commandIndex].click();
      return;
    }
  }
  if (
    e.key === "Enter" &&
    !e.shiftKey &&
    !e.isComposing &&
    (!config || config.ui.submit !== "ctrlEnter" || e.ctrlKey)
  ) {
    e.preventDefault();
    if (!job) send();
    else if (box.value.trim() === "/goal pause" && goal) {
      box.value = "";
      resize();
      goalAction("pause");
    }
  }
});
document.addEventListener("keydown", (e) => {
  if (!config || $("preferences").open) return;
  if (modal.open) {
    if (
      e.key === "Escape" &&
      config.ui.escape &&
      $("entry").oninput &&
      $("entry").value
    ) {
      e.preventDefault();
      $("entry").value = "";
      $("entry").oninput();
    }
    return;
  }
  if (e.key === "Escape") {
    if (job && goal?.status === "active" && menu.hidden) {
      api("stop", { id: current });
      return;
    }
    if (menu.hidden && focused) focusMode(false);
    hide();
    if (innerWidth <= 780) document.body.classList.add("minimal");
  }
  const key =
    (e.ctrlKey ? "Ctrl+" : "") +
    (e.altKey ? "Alt+" : "") +
    (e.shiftKey ? "Shift+" : "") +
    ({ Comma: ",", Backslash: "\\" }[e.code] || e.code.replace(/^Key/, ""));
  const u = config.ui;
  const fn = {
    [u.keySearch]: search,
    [u.keyNew]: () => newChat(),
    [u.keySettings]: settings,
    [u.keySidebar]: toggle,
    [u.keyFocus]: () => focusMode(!focused),
  }[key];
  if (fn && !e.metaKey) {
    e.preventDefault();
    fn();
  }
});
window.addEventListener("beforeunload", (e) => {
  if (
    job ||
    Object.keys(running).length ||
    loading ||
    [...drafts.values()].some((d) => d.dirty || d.pending)
  ) {
    e.preventDefault();
    e.returnValue = true;
  }
});
async function refresh() {
  if (!config) return;
  const p = await api("prefs");
  if (p.theme !== config.theme) theme = null;
  const changed =
    JSON.stringify([p.paths, p.ui]) !==
    JSON.stringify([config.paths, config.ui]);
  const focusChanged = p.ui.viewMode !== config.ui.viewMode;
  const modelChanged = p.model !== config.model,
    effortChanged = p.effort !== config.effort;
  if (modelChanged) {
    model = p.model;
    customModel = false;
  }
  if (effortChanged) {
    effort = p.effort;
    customEffort = false;
  }
  Object.assign(config, p);
  account();
  applyTheme();
  if (changed || modelChanged || effortChanged) {
    if (focusChanged)
      focusMode(config.ui.viewMode === "focus" && addon("focus"));
    library();
    compose();
    if (current && !job) {
      const top = scroll.scrollTop;
      thread.replaceChildren(...messages.map((m) => message(m)));
      scroll.scrollTop = top;
    }
  }
  if (!current && !loading) {
    if (!customModel) model = config.model;
    if (!customEffort) effort = config.effort;
    compose();
  }
}
async function init() {
  config = await api("init");
  running = config.jobs;
  draftKeys = new Set(config.drafts);
  list = config.history;
  applyTheme();
  account();
  newChat();
  if (config.ui.resumeLast && list.length)
    await openChat([...list].sort((a, b) => b.updated - a.updated)[0].id);
  if (config.ui.viewMode === "focus" && addon("focus")) focusMode(true);
  if (config.startup === "--projects") $("project").click();
  if (config.startup === "--bookmarks") bookmarkMenu();
  if (config.accounts.some((a) => a[300] == null && a[10080] == null))
    setTimeout(refresh, 3800);
  setInterval(async () => {
    const before = stamp,
      r = await api("jobs");
    if (before !== stamp || loading) return;
    for (const id of Object.keys(running)) {
      if (id !== current && config.ui.notifyDone && !(id in r.jobs))
        toast(
          "Готово · " + (list.find((x) => x.id === id)?.title || "Другой чат"),
        );
      if (
        config.ui.notifyPermission &&
        id !== current &&
        r.jobs[id] &&
        !running[id]
      )
        toast("В другом чате требуется разрешение.");
    }
    if (
      !job &&
      current &&
      (Object.hasOwn(r.jobs, current) ||
        r.history.find((x) => x.id === current)?.updated > updated)
    ) {
      list = r.history;
      await openChat(current);
    }
    if (
      JSON.stringify(running) !== JSON.stringify(r.jobs) ||
      JSON.stringify(list) !== JSON.stringify(r.history)
    ) {
      running = r.jobs;
      list = r.history;
      if (current && !selected() && !job) {
        if (!box.value && !imgs.length) {
          forgetDraft(current);
          newChat();
        }
        toast("Чат удалён в другом окне.");
      }
      library();
      compose();
    }
  }, 1600);
  window.addEventListener("focus", () => refresh().catch(() => {}));
  setInterval(
    () =>
      refresh().catch(() => toast("Чат отключён. Откройте OpenCodex заново.")),
    4000,
  );
}
init().catch(() => toast("Запустите claude-gpt-chat в PowerShell заново."));
