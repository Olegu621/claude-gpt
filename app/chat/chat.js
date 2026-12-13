"use strict";
const $ = (id) => document.getElementById(id);
const token = location.hash.slice(1) || sessionStorage.getItem("chat");
if (token) sessionStorage.setItem("chat", token);
history.replaceState(null, "", "/");
const shapes = {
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
function drawMark() {
  const svg = $("mark"),
    ns = svg.namespaceURI;
  for (let n = 0; n < 40; n++) {
    const t = (n * Math.PI) / 40,
      p = document.createElementNS(ns, "path");
    let d = "";
    for (let i = 0; i <= 100; i++) {
      const a = (i / 100) * Math.PI * 2,
        x = 40 * Math.cos(a),
        y = (14 + 4 * Math.sin(t * 4)) * Math.sin(a),
        z = Math.cos(a * 2 + t * 2) * 4;
      const u = (x * Math.cos(t) - y * Math.sin(t)) * 1.12,
        v = (x * Math.sin(t) + y * Math.cos(t)) * 0.93 + z;
      d += (i ? "L" : "M") + u.toFixed(2) + " " + v.toFixed(2);
    }
    p.setAttribute("d", d + "Z");
    p.setAttribute("opacity", 0.44 + 0.36 * Math.sin(t));
    svg.append(p);
  }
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
drawMark();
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
  if (res.status === 403) throw Error("Откройте Claude GPT заново.");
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
  $("send").disabled = !!loading || (!job && !box.value.trim() && !imgs.length);
}
box.oninput = resize;
function compose() {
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
    job && config.ui.progressTitle
      ? "Работаю · Claude GPT"
      : "Claude GPT • Чат";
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
    heading("Агент ClawGod · Только Code Mode"),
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
    frame.contentWindow.postMessage({ section }, location.origin);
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
      [...config.paths, folder, ...list.map((x) => x.folder)].filter(Boolean),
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
      if (config.ui.chatTimes || Object.hasOwn(running, row.id))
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
    if (op === "delete" && current === id) {
      drafts.delete(id);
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
              (m.role === "user" ? "Вы" : "Claude GPT") +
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
  dialog("Поиск по чатам", "", "", "");
  async function find() {
    const id = ++queryID,
      q = $("entry").value.trim(),
      keys = q ? (await api("find", { q })).ids : null;
    if (id !== queryID) return;
    const results = $("results");
    results.replaceChildren();
    for (const row of list)
      if (!keys || keys.includes(row.id))
        results.append(
          button("chat", row.title, () => {
            modal.close();
            openChat(row.id);
          }),
        );
    if (!results.childElementCount)
      results.append(
        el("p", "noHistory", q ? "Ничего не найдено" : "Пока нет чатов"),
      );
  }
  $("entry").oninput = find;
  find();
}
$("search").onclick = search;
function saveDraft() {
  if (box.value || imgs.length)
    drafts.set(current || "new", { text: box.value, imgs });
  else drafts.delete(current || "new");
}
function restoreDraft() {
  const d = drafts.get(current || "new");
  box.value = d?.text || "";
  imgs = d?.imgs || [];
  attachments();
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
  saveDraft();
  job = null;
  stamp++;
  current = null;
  updated = 0;
  folder = path;
  model = config.model;
  effort = config.effort;
  customModel = customEffort = false;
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
  saveDraft();
  current = id;
  const row = selected();
  folder = row.folder;
  model = row.model;
  effort = row.effort;
  updated = r.updated;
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
  $("attachments").replaceChildren(
    ...imgs.map((url, i) => {
      const t = el("div", "thumb");
      t.append(
        picture(url),
        tool("x", "Убрать изображение", () => {
          imgs.splice(i, 1);
          attachments();
        }),
      );
      return t;
    }),
  );
  resize();
}
async function attach(files) {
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
  if (s !== stamp) return;
  if (imgs.length + added.length > 6)
    return toast("До шести изображений за раз.");
  imgs.push(...added);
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
  logo.append(icon("logo"));
  by.append(
    logo,
    el("strong", "", "Claude GPT"),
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
      "Code Mode",
      () =>
        pop(badge, [
          heading("ClawGod · Только Code Mode"),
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
      tool("new", "Вернуть запрос в поле ввода", () => {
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
async function send() {
  if (!config || loading) return;
  if (job) {
    await api("stop", { id: job.id });
    return;
  }
  const text = box.value.trim();
  if (!text && !imgs.length) return;
  if (
    !imgs.length &&
    [
      "/settings",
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
    if (text === "/new") return newChat();
    if (text === "/focus") return focusMode(!focused);
    if (text === "/bookmarks") return bookmarkMenu();
    if (text === "/projects") return $("project").click();
    return text === "/settings" ? settings() : login();
  }
  if (!config.accounts.length) {
    toast("Сначала подключите аккаунт ChatGPT.");
    return login();
  }
  loading = true;
  box.readOnly = true;
  $("attach").disabled = true;
  compose();
  try {
    const user = { role: "user", text, images: [...imgs] };
    const r = await api("start", {
      id: current,
      updated,
      folder,
      model,
      effort,
      text,
      images: user.images,
    });
    drafts.delete(current || "new");
    current = r.id;
    updated = r.updated;
    list = r.history;
    messages.push(user);
    stamp++;
    box.value = "";
    imgs = [];
    attachments();
    chat.classList.remove("empty");
    thread.append(message(user));
    running[current] = false;
    job = { id: current };
    rev = -1;
    library();
    bottom();
    poll(job);
  } finally {
    loading = false;
    box.readOnly = false;
    $("attach").disabled = false;
    compose();
    box.focus();
  }
}
$("send").onclick = send;
box.addEventListener("keydown", (e) => {
  if (
    e.key === "Enter" &&
    !e.shiftKey &&
    !e.isComposing &&
    (!config || config.ui.submit !== "ctrlEnter" || e.ctrlKey)
  ) {
    e.preventDefault();
    if (!job) send();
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
    box.value ||
    imgs.length ||
    [...drafts.entries()].some(([k]) => k !== (current || "new"))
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
  Object.assign(config, p);
  account();
  applyTheme();
  if (changed) {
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
    if (!current && !list.length) return;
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
    if (JSON.stringify(running) !== JSON.stringify(r.jobs)) {
      running = r.jobs;
      list = r.history;
      library();
    }
  }, 1600);
  window.addEventListener("focus", () => refresh().catch(() => {}));
  setInterval(
    () =>
      refresh().catch(() => toast("Чат отключён. Откройте Claude GPT заново.")),
    4000,
  );
}
init().catch(() => toast("Запустите claude-gpt-chat в PowerShell заново."));
