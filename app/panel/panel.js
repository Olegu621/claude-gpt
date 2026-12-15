"use strict";
const $ = (id) => document.getElementById(id);
const token = location.hash.slice(1) || sessionStorage.getItem("panel");
if (token) sessionStorage.setItem("panel", token);
history.replaceState(null, "", "/");
let config,
  data = {},
  section = "model",
  timer,
  query = "",
  focus = false,
  saving = false;
const icons = {
  system: "M5 3h10l4 4v14H5z M14 3v6h5 M8 13h8 M8 17h6",
  mcp: "M4 3h16v7H4z M4 14h16v7H4z M7 6.5h2 M7 17.5h2",
  model: "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10",
  routing: "M3 5h4v4H3z M17 3h4v4h-4z M17 17h4v4h-4z M7 7h5v12h5 M12 7V5h5",
  context:
    "M4 5q0-3 8-3t8 3v14q0 3-8 3t-8-3z M4 5q0 3 8 3t8-3 M4 12q0 3 8 3t8-3",
  writing: "M4 20l5-1L21 7l-4-4L5 15z M14 6l4 4 M3 22h18",
  terminal: "M2 4h20v16H2z M6 9l3 3-3 3 M12 15h5",
  status: "M3 5h18v14H3z M3 14h18 M7 17h4",
  agents:
    "M6 20v-3q0-4 6-4t6 4v3 M12 3a4 4 0 1 1-.01 0 M2 17v-2q0-3 3-3 M22 17v-2q0-3-3-3",
  tools: "M4 8h16l2 12H2z M8 8V4h8v4 M3 13h18 M11 12h2v3h-2z",
  safety: "M12 2l9 4v6q-1 6-9 10-8-4-9-10V6z M8 12l3 3 5-6",
  alerts: "M4 17h16l-2-4V9a6 6 0 1 0-12 0v4z M10 20q2 3 4 0",
  network: "M12 2a10 10 0 1 1-.01 0 M2 12h20 M12 2q-9 10 0 20 9-10 0-20",
  accounts: "M12 2a10 10 0 1 1-.01 0 M12 6a3 3 0 1 1-.01 0 M5 19q7-11 14 0",
  plus: "M7 4v8M3 8h8 M17 10v10M12 15h10",
  chat: "M4 4h16v13H9l-5 4z M8 9h8 M8 13h5",
  agent: "M5 8h14v11H5z M12 4v4 M9 13h.1 M15 13h.1 M2 12v4 M22 12v4",
  plugins: "M4 3h7v7H4z M14 14h7v7h-7z M4 14h7v7H4z M17 3v7 M14 6h7",
  claw: "M8 5l-6 7 6 7 M16 5l6 7-6 7 M14 3l-4 18",
  shortcuts: "M2 5h20v14H2z M6 9h1 M10 9h1 M14 9h1 M18 9h.1 M7 15h10",
};
const groups = {
  system: [
    "Инструкции",
    "APPEND_SYSTEM.md дополняет системный промпт со следующего запроса. Инструкции доверенного проекта имеют приоритет над личными.",
  ],
  mcp: [
    "Серверы MCP",
    "Подключайте инструменты через stdio или HTTP. Для каждого сервера можно выбрать, как агент увидит его инструменты.",
  ],
  plugins: [
    "Плагины",
    "Локальные плагины Claude и свои расширения. Изменения применяются сразу к следующему запросу агента и новым сеансам терминала.",
  ],
  model: [
    "Модель и мышление",
    "Выберите основную модель и глубину рассуждения.",
  ],
  accounts: [
    "Аккаунты",
    "Выбор применяется сразу ко всем сессиям этого прокси.",
  ],
  routing: [
    "Модели по задачам",
    "Назначьте GPT для каждого пункта /model и фоновых задач.",
  ],
  writing: [
    "Стиль ответов",
    "В чате изменения действуют со следующего запроса. В терминале перезапустите claude-gpt.",
  ],
  context: [
    "Память и контекст",
    "Настройте историю и бюджет токенов в пределах возможностей модели.",
  ],
  agents: [
    "Агенты и навыки",
    "Поведение команд и встроенных навыков Claude Code.",
  ],
  terminal: ["Терминал", "Оформление диалога, ввод и поведение терминала."],
  status: [
    "Строка состояния",
    "Изменения видны при следующем обновлении строки.",
  ],
  alerts: [
    "Уведомления",
    "Доступность оповещений зависит от клиента и терминала.",
  ],
  tools: [
    "Инструменты и Git",
    "Работа с файлами, редактором, Git и интеграциями.",
  ],
  safety: [
    "Доступ и данные",
    "Разрешения и диагностические данные Claude Code.",
  ],
  network: ["Подключение", "Время ожидания запросов и обновления клиента."],
  chat: [
    "Интерфейс чата",
    "Настройки окна OpenCodex Chat применяются при возврате в чат.",
  ],
  agent: [
    "Агент проекта",
    "ClawGod применяет выбор инструментов со следующего запроса в чате и при новом запуске claude-gpt в терминале.",
  ],
  plus: [
    "Фокус и избранное",
    "Общие настройки чата и панели. Избранные проекты и ссылки сохраняются на компьютере.",
  ],
  claw: [
    "ClawGod",
    "Эти значения передаются клиенту через профиль OpenCodex. Для терминала откройте новую сессию.",
  ],
  shortcuts: [
    "Быстрые команды",
    "Команды и сочетания для OpenCodex и этого окна.",
  ],
};
const buckets = [
  [
    "Профиль",
    [
      "model",
      "accounts",
      "claw",
      "system",
      "mcp",
      "routing",
      "writing",
      "context",
      "agents",
      "agent",
    ],
  ],
  [
    "Рабочее место",
    ["chat", "terminal", "status", "alerts", "tools", "safety", "network"],
  ],
  ["Дополнения", ["plugins", "plus", "shortcuts"]],
];
const labels = {
  aurora: "Сияние",
  orbit: "Орбиты",
  on: "Гибридный",
  only: "Только Code Mode",
  agent: "Агент проекта",
  off: "Отключены",
  both: "Bash и PowerShell",
  enter: "Enter",
  ctrlEnter: "Ctrl+Enter",
  auto: "Автоматически",
  default: "Стандартный",
  normal: "Обычный",
  dark: "Тёмная",
  light: "Светлая",
  system: "Как в системе",
  compact: "Компактно",
  low: "Низкий",
  medium: "Средний",
  high: "Высокий",
  xhigh: "Очень высокий",
  max: "Максимальный",
  focus: "Фокус",
  verbose: "Подробный",
  fullscreen: "Полноэкранный",
  friendly: "Дружелюбный",
  pragmatic: "Деловой",
  mentor: "Наставник",
  formal: "Формальный",
  terminal_bell: "Звонок терминала",
  notifications_disabled: "Выключены",
  never: "Без ограничения",
  Russian: "Русский",
  English: "Английский",
  Spanish: "Испанский",
  French: "Французский",
  Chinese: "Китайский",
  German: "Немецкий",
  Japanese: "Японский",
  Italian: "Итальянский",
  Ukrainian: "Украинский",
  Portuguese: "Португальский",
  Explanatory: "С пояснениями",
  Learning: "Обучение",
  inherit: "Как в лаунчере",
  plan: "Планирование",
  acceptEdits: "Принимать правки",
  dontAsk: "Отклонять без запроса",
  bypassPermissions: "Полный доступ",
  stable: "Стабильный",
  latest: "Новейший",
  small: "Малая",
  large: "Большая",
  unrestricted: "Без рекомендации",
};
const fmt = (v) =>
  String(v).startsWith("gpt-")
    ? v.replace(
        /^gpt-(.+)-(\w)(.*)$/,
        (_, a, b, c) => "GPT-" + a + " " + b.toUpperCase() + c,
      )
    : labels[v] || v;
function el(tag, cls = "", text = "") {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== "") e.textContent = text;
  return e;
}
function btn(name, fn, cls = "") {
  const e = el("button", cls, name);
  e.type = "button";
  e.onclick = fn;
  return e;
}
function say(s) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = s;
  timer = setTimeout(() => ($("toast").hidden = true), 4200);
}
async function api(op, args = {}) {
  const res = await fetch("/api", {
    method: "POST",
    headers: { "X-Panel": token, "Content-Type": "application/json" },
    body: JSON.stringify({ op, ...args, panel: window.parent !== window }),
  });
  if (res.status === 403) throw Error("Откройте /settings заново.");
  const obj = await res.json();
  if (!res.ok) throw Error(obj.error);
  return obj;
}
function confirmAction(title, text, label, items = []) {
  const d = $("dialog");
  $("dlgTitle").textContent = title;
  $("dlgBody").textContent = text;
  $("accept").textContent = label;
  $("dlgExtra").replaceChildren(...items.map((s) => el("p", "code", s)));
  d.returnValue = "";
  d.showModal();
  return new Promise(
    (resolve) => (d.onclose = () => resolve(d.returnValue === "yes")),
  );
}
const explicit = new Set();
function delta() {
  return Object.fromEntries(
    Object.keys(data)
      .filter(
        (k) =>
          explicit.has(k) ||
          JSON.stringify(data[k]) !== JSON.stringify(config.values[k]),
      )
      .map((k) => [k, data[k]]),
  );
}
const active = (k) => !data["ui.pause"] && data["ui." + k];
function style() {
  const root = document.documentElement;
  const theme = data["ui.theme"];
  root.classList.toggle(
    "dark",
    theme === "dark" ||
      (theme === "system" && matchMedia("(prefers-color-scheme:dark)").matches),
  );
  root.classList.toggle("compact", data["ui.density"] === "compact");
  root.classList.toggle(
    "motion",
    data["ui.motion"] && !data.prefersReducedMotion,
  );
  root.style.setProperty(
    "--font",
    Math.min(130, Math.max(85, data["ui.scale"] || 100)) * 0.15 + "px",
  );
  document.body.classList.toggle("hideNav", focus);
}
function dirty() {
  const diff = delta(),
    n = Object.keys(diff).length;
  $("dirty").textContent = n ? "Изменений: " + n : "Все изменения сохранены";
  $("save").disabled = $("cancel").disabled = !n || saving;
  $("undo").disabled = n > 0 || !config.canUndo || saving;
  document
    .querySelectorAll(".row[data-key]")
    .forEach((r) =>
      r.classList.toggle("changed", Object.hasOwn(diff, r.dataset.key)),
    );
  style();
}
function navigate(id) {
  section = id;
  query = $("search").value = "";
  if (innerWidth < 681) focus = true;
  draw();
}
function nav() {
  const panel = $("nav"),
    top = panel.scrollTop;
  panel.replaceChildren();
  const pins = active("sidebar")
    ? data["ui.pins"].filter((k) => Object.hasOwn(groups, k))
    : [];
  for (const [label, ids] of [["Избранное", pins], ...buckets]) {
    if (!ids.length) continue;
    panel.append(el("h3", "", label));
    for (const id of ids) {
      const b = btn(
        groups[id][0],
        () => navigate(id),
        "nav" + (section === id && !query ? " sel" : ""),
      );
      b.dataset.section = id;
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      const p = document.createElementNS(svg.namespaceURI, "path");
      p.setAttribute("d", icons[id]);
      svg.append(p);
      b.prepend(svg);
      panel.append(b);
    }
  }
  if (active("sidebar") && data["ui.projects"].length) {
    panel.append(el("h3", "", "Проекты"));
    for (const folder of data["ui.projects"]) {
      const b = btn(
        "▱   " + (folder.split(/[\\/]/).pop() || folder),
        () => api("explore", { folder }),
        "nav project",
      );
      b.title = folder + " · Открыть в Проводнике";
      panel.append(b);
    }
  }
  panel.scrollTop = top;
  $("pin").hidden = !active("sidebar") || !!query;
  $("pin").textContent = pins.includes(section) ? "★" : "☆";
  const a = config.accounts.find((a) => a.active);
  $("active").replaceChildren(
    el("i", "dot"),
    document.createTextNode(
      a ? "Аккаунт №" + a.id.slice(7) : "Открыть аккаунты",
    ),
    el("small", "", fmt(data.model)),
  );
}
function field(key) {
  const { label, options, help, default: def } = config.fields[key];
  const row = el("div", "row");
  row.dataset.key = key;
  const desc = el("div");
  desc.append(
    el("b", "", label),
    el("span", "scope", config.fields[key].scope),
  );
  if (config.inherited.includes(key)) {
    const set = btn(
      "Не задано",
      () => {
        explicit.add(key);
        dirty();
      },
      "inherit",
    );
    set.title =
      "Профиль наследует настройку клиента. Нажмите, чтобы записать предложенное значение в профиль.";
    desc.append(set);
  }
  if (help) desc.append(el("small", "", help));
  const v = data[key];
  let e;
  if (typeof def === "boolean") {
    e = el("input", "switch");
    e.type = "checkbox";
    e.checked = v;
    e.setAttribute("role", "switch");
  } else if (typeof def === "number") {
    e = el("input");
    e.type = "number";
    [e.min, e.max] = options;
    e.step = 1;
    e.required = true;
    e.value = v;
  } else if (options) {
    e = el("select");
    for (let x of options) e.add(new Option(fmt(x), x));
    e.value = v;
  } else {
    e = el("textarea");
    e.maxLength = 6000;
    e.value = v;
    e.placeholder = "Например, поясняй изменения кода по-русски";
    row.classList.add("col");
  }
  e.setAttribute("aria-label", label);
  e.title = key;
  e.oninput = () => {
    data[key] =
      e.type === "checkbox"
        ? e.checked
        : e.type === "number"
          ? e.valueAsNumber
          : e.value;
    dirty();
    if (["ui.pause", "ui.sidebar", "ui.browser"].includes(key)) {
      const pos = $("scroll").scrollTop;
      draw();
      $("scroll").scrollTop = pos;
    }
    if (["model", "effortLevel"].includes(key)) {
      nav();
      if ($("summary"))
        $("summary").textContent =
          fmt(data.model) + "  /  " + fmt(data.effortLevel);
    }
  };
  row.append(desc, e);
  return row;
}
const page = $("page");
function modelBanner() {
  const b = el("div", "banner");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 380 126");
  svg.setAttribute("preserveAspectRatio", "none");
  for (let i = 0; i < 24; i++) {
    const p = document.createElementNS(svg.namespaceURI, "path");
    p.setAttribute("fill", "none");
    p.setAttribute("stroke", "#89E1B7");
    p.setAttribute("opacity", 0.21 + i * 0.013);
    p.setAttribute(
      "d",
      "M-4 " +
        (123 + i * 4) +
        " Q 90 " +
        (164 - i * 5) +
        " 166 " +
        (61 + i * 3) +
        " T 310 " +
        (51 + i * 3) +
        " T 430 " +
        (0 + i * 4),
    );
    svg.append(p);
  }
  const t = el("strong", "", "");
  t.id = "summary";
  t.textContent = fmt(data.model) + "  /  " + fmt(data.effortLevel);
  b.append(
    svg,
    el("div", "eyebrow", "Профиль GPT"),
    t,
    el(
      "small",
      "",
      "Подключено аккаунтов: " +
        config.accounts.length +
        "    ·    LiteLLM  127.0.0.1",
    ),
  );
  page.append(b);
}
function rows(keys) {
  const box = el("div", "card");
  for (const k of keys) box.append(field(k));
  page.append(box);
}
function projects() {
  if (!active("sidebar")) return;
  const list = data["ui.projects"];
  page.append(el("div", "sub", "Проекты в боковой панели · Проводник"));
  const card = el("div", "card");
  for (const folder of list) {
    const r = el("div", "row");
    r.append(
      el("div", "code", folder),
      btn("Убрать", () => {
        data["ui.projects"] = list.filter((x) => x !== folder);
        draw();
      }),
    );
    card.append(r);
  }
  const r = el("div", "row"),
    choose = btn("Выбрать папку", async () => {
      choose.disabled = true;
      try {
        const { folder } = await api("choose");
        if (!folder) return;
        if (!/^[a-zA-Z]:[\\/]/.test(folder))
          return say("Выберите локальную папку Windows.");
        if (data["ui.projects"].includes(folder))
          return say("Проект уже закреплён.");
        data["ui.projects"] = [...data["ui.projects"], folder];
        draw();
        say("Нажмите «Сохранить», чтобы открыть проект из боковой панели.");
      } finally {
        choose.disabled = false;
      }
    });
  choose.disabled = list.length >= 12;
  r.append(el("div", "", "Закреплено " + list.length + " из 12"), choose);
  card.append(r);
  page.append(card);
}
function bookmarks() {
  if (!active("browser")) return;
  page.append(el("div", "sub", "Закладки · HTTPS"));
  const card = el("div", "card"),
    list = data["ui.bookmarks"];
  for (const u of list) {
    const r = el("div", "row"),
      a = el("a", "link", u);
    a.href = u;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    r.append(
      a,
      btn("Убрать", () => {
        data["ui.bookmarks"] = list.filter((x) => x !== u);
        draw();
      }),
    );
    card.append(r);
  }
  const r = el("div", "row"),
    i = el("input");
  i.placeholder = "https://…";
  i.type = "url";
  i.setAttribute("aria-label", "Новая закладка");
  r.append(
    i,
    btn("Добавить", () => {
      try {
        const u = new URL(i.value);
        if (
          u.protocol !== "https:" ||
          u.password ||
          u.username ||
          list.includes(u.href) ||
          list.length >= 40
        )
          throw Error();
        data["ui.bookmarks"] = [...list, u.href];
        draw();
      } catch {
        say("Введите новый HTTPS-адрес без логина и пароля.");
      }
    }),
  );
  card.append(r);
  page.append(card);
}
function accountPage() {
  const line = el("div", "line");
  line.append(
    btn(
      "＋  Добавить аккаунт",
      async () => {
        await api("login");
        say("Открываю окно входа в ChatGPT.");
      },
      "primary",
    ),
    btn("Обновить лимиты", async () => {
      await api("refresh");
      say("Обновляю данные…");
      setTimeout(refreshAccounts, 2600);
    }),
  );
  page.append(line);
  const box = el("div", "card");
  box.id = "accountList";
  page.append(box);
  accountRows();
  page.append(
    el(
      "div",
      "note",
      "Проценты показывают остаток. Прочерк означает, что для периода нет актуальных данных. При исчерпании лимита прокси переходит к следующему доступному аккаунту.",
    ),
  );
}
function accountRows() {
  const box = $("accountList");
  if (!box) return;
  box.replaceChildren();
  for (const a of config.accounts) {
    const r = el("div", "acct"),
      head = el("div");
    head.append(
      el("b", "", "Аккаунт №" + a.id.slice(7)),
      el(
        "small",
        "",
        a.active ? "Используется" : a.limited ? "Лимит исчерпан" : "В резерве",
      ),
    );
    r.append(head);
    for (const [k, l] of [
      ["300", "5 ч"],
      ["10080", "7 дн"],
    ]) {
      const v = a[k],
        d = el("div");
      d.append(el("small", "", l + " · " + (v == null ? "—" : v + "%")));
      const bar = el("div", "bar"),
        fill = el("i", v < 15 ? "low" : "");
      fill.style.width = (v || 0) + "%";
      bar.append(fill);
      d.append(bar);
      r.append(d);
    }
    if (a.active || a.limited)
      r.append(el("span", "pill", a.active ? "Активен" : "Пауза"));
    else
      r.append(
        btn("Выбрать", async () => {
          if (
            !(await confirmAction(
              "Сменить аккаунт?",
              "Следующие запросы всех сессий на этом прокси пойдут через аккаунт №" +
                a.id.slice(7) +
                ".",
              "Выбрать",
            ))
          )
            return;
          config.accounts = (await api("switch", { id: a.id })).accounts;
          nav();
          accountRows();
          say("Аккаунт переключён.");
        }),
      );
    box.append(r);
  }
  if (!config.accounts.length)
    box.append(el("div", "row", "Нет подключённых аккаунтов."));
}
async function refreshAccounts() {
  config.accounts = (await api("accounts")).accounts;
  accountRows();
  nav();
}
async function preview(item) {
  const keys = Object.keys(item.changes).filter(
    (k) =>
      data[k] !== item.changes[k] ||
      (config.inherited.includes(k) && !explicit.has(k)),
  );
  if (!keys.length) return say("Нет совместимых изменений для переноса.");
  if (
    !(await confirmAction(
      "Импорт из " + item.name,
      "Перенесём совместимые изменения в черновик OpenCodex. Для применения нажмите «Сохранить».",
      "Перенести",
      keys.map(
        (k) =>
          config.fields[k].label +
          " · " +
          fmt(data[k]) +
          " → " +
          fmt(item.changes[k]),
      ),
    ))
  )
    return;
  for (const k of keys) if (config.inherited.includes(k)) explicit.add(k);
  Object.assign(data, item.changes);
  navigate("model");
  say("Параметры добавлены в черновик.");
}
function importProfile() {
  const line = el("div", "line");
  const load = btn("Перенести совместимые настройки из Codex…", async () => {
    const { imports } = await api("import");
    if (!imports.some((x) => Object.keys(x.changes).length))
      return say("Совместимых настроек не найдено.");
    line.replaceChildren();
    for (const item of imports) {
      if (Object.keys(item.changes).length)
        line.append(btn(item.name, () => preview(item)));
    }
  });
  line.append(load);
  page.append(line);
}
let featureFolder = "",
  featureScope = "user",
  connections = [];
const systemDrafts = new Map();
async function featurePage() {
  const area = el("div", "featureArea");
  page.append(area);
  const kind = section;
  const update = async (action = "list", args = {}) => {
    const info = await api("features", {
      folder: featureFolder,
      scope: featureScope,
      action,
      ...args,
    });
    if (!area.isConnected) return;
    area.replaceChildren();
    const change = async (op, args = {}) => {
      if (area.inert) return;
      area.inert = true;
      const controls = area.querySelectorAll("input,button,select,textarea");
      const states = Array.from(controls, (e) => e.disabled);
      controls.forEach((e) => (e.disabled = true));
      try {
        await update(op, { revision: info.revision, ...args });
      } finally {
        area.inert = false;
        controls.forEach((e, i) => (e.disabled = states[i]));
      }
    };
    const line = el("div", "line");
    const scope = (value) => {
      featureScope = value;
      update();
    };
    line.append(
      btn("Личные", () => scope("user"), info.project ? "" : "primary"),
    );
    if (featureFolder) {
      if (info.trusted)
        line.append(
          btn("Проект", () => scope("project"), info.project ? "primary" : ""),
        );
      line.append(
        btn(
          info.trusted ? "Отозвать доверие" : "Доверять проекту…",
          async () => {
            if (
              !info.trusted &&
              !(await confirmAction(
                "Доверять этой папке?",
                featureFolder +
                  "\nФайлы .pi/APPEND_SYSTEM.md и .pi/mcp.json будут загружаться автоматически. Серверы могут выполнять команды на вашем компьютере. Включится проверка Pi Lens, если она разрешена в настройках.",
                "Доверять",
              ))
            )
              return;
            featureScope = info.trusted ? "user" : "project";
            await update("trust", { enabled: !info.trusted });
          },
        ),
      );
    }
    line.append(btn("Обновить", () => update()));
    area.append(line, el("small", "path", info.path));
    if (kind === "system") {
      const input = el("textarea", "systemEditor");
      const draft = systemDrafts.get(info.path);
      input.value = draft?.text ?? info.text;
      if (draft && draft.revision !== info.revision)
        say("Файл изменился. Проверьте черновик перед записью.");
      input.maxLength = 64000;
      input.placeholder =
        "Например, отвечай по-русски. Перед правкой проверь тесты проекта.";
      const bar = el("div", "line"),
        save = btn(
          "Записать APPEND_SYSTEM.md",
          async () => {
            if (
              draft &&
              draft.revision !== info.revision &&
              !(await confirmAction(
                "Записать черновик?",
                "Файл был изменён в другом окне.",
                "Заменить",
              ))
            )
              return;
            systemDrafts.delete(info.path);
            try {
              await change("prompt", { text: input.value });
            } catch (err) {
              systemDrafts.set(info.path, {
                text: input.value,
                revision: info.revision,
              });
              throw err;
            }
            say("Инструкции записаны.");
          },
          "primary",
        );
      save.disabled = input.value === info.text;
      input.oninput = () => {
        save.disabled = input.value === info.text;
        if (!save.disabled)
          systemDrafts.set(info.path, {
            text: input.value,
            revision: info.revision,
          });
        else systemDrafts.delete(info.path);
      };
      bar.append(
        save,
        btn("Сбросить черновик", () => {
          systemDrafts.delete(info.path);
          input.value = info.text;
          save.disabled = true;
        }),
      );
      if (info.exists)
        bar.append(
          btn("Убрать файл", async () => {
            if (
              await confirmAction(
                "Убрать инструкции?",
                "Сохранится резервная копия файла.",
                "Убрать",
              )
            ) {
              systemDrafts.delete(info.path);
              await change("resetPrompt");
            }
          }),
        );
      area.append(
        input,
        bar,
        el(
          "div",
          "note",
          "Файл отправляется модели. Не добавляйте пароли или ключи. Для общего файла Pi включите «Использовать личные файлы Pi» в разделе ClawGod.",
        ),
      );
      return;
    }
    const form = el("div", "mcpForm");
    const select = (pairs) => {
      let e = el("select");
      for (const [v, label] of pairs) e.add(new Option(label, v));
      return e;
    };
    const input = (hint) => {
      const e = el("input");
      e.placeholder = hint;
      e.setAttribute("aria-label", hint);
      return e;
    };
    const name = input("Название"),
      transport = select([
        ["stdio", "stdio"],
        ["http", "HTTP"],
      ]),
      address = input("Программа, например node"),
      argsField = input('Аргументы JSON, например ["server.js"]');
    transport.onchange = () => {
      argsField.hidden = transport.value === "http";
      address.placeholder = argsField.hidden
        ? "https://…/mcp"
        : "Программа, например node";
    };
    form.append(
      name,
      transport,
      address,
      argsField,
      btn(
        "Добавить сервер",
        () =>
          change("add", {
            name: name.value,
            transport: transport.value,
            address: address.value,
            args: argsField.value,
          }),
        "primary",
      ),
    );
    area.append(form, el("div", "sub", "Серверы · " + info.servers.length));
    for (const server of info.servers) {
      const row = el("div", "mcpRow"),
        tag = el("div");
      const state = connections.find((c) => c.name === server.name)?.status;
      tag.append(
        el("b", "", server.name),
        el(
          "small",
          "",
          server.kind +
            " · " +
            (server.enabled ? state || "со следующего запроса" : "выключен"),
        ),
      );
      const visible = select([
        ["codemode", "Через Code Mode"],
        ["direct", "Прямой доступ"],
        ["deferred", "Через поиск"],
        ["hidden", "Скрыть"],
      ]);
      visible.value = server.exposure;
      visible.onchange = () =>
        change("visibility", { name: server.name, value: visible.value });
      row.append(
        tag,
        visible,
        btn(server.enabled ? "Выключить" : "Включить", async () => {
          if (
            !server.enabled &&
            !(await confirmAction(
              "Включить " + server.name + "?",
              "Сервер получит доступ к проекту. Включайте только проверенные серверы.",
              "Включить",
            ))
          )
            return;
          await change("toggle", {
            name: server.name,
            enabled: !server.enabled,
          });
        }),
        btn("Убрать", async () => {
          if (
            await confirmAction(
              "Убрать " + server.name + "?",
              "Запись будет удалена из mcp.json.",
              "Убрать",
            )
          )
            await change("remove", { name: server.name });
        }),
      );
      area.append(row);
    }
    if (connections.length) {
      area.append(el("div", "sub", "Последний запуск ClawGod"));
      for (const c of connections)
        area.append(el("div", "mcpStatus", c.name + " · " + c.status));
    }
    area.append(
      el(
        "div",
        "note",
        "Новый сервер выключен до подтверждения. Для каждого проекта сначала включите доверие. Прямые вызовы и поиск доступны в гибридном режиме. После правок в mcp.json следующий запрос перезапустит сессию с сохранением контекста.",
      ),
    );
  };
  await update();
}
async function pluginPage() {
  const area = el("div", "pluginArea");
  page.append(area);
  async function update(action = "list", args = {}) {
    const { plugins } = await api("plugins", { action, ...args });
    area.replaceChildren();
    const bar = el("div", "line");
    const create = btn("Создать своё", () => {
      const line = el("div", "line"),
        input = el("input");
      input.placeholder = "my-extension";
      input.maxLength = 43;
      line.append(
        input,
        btn("Создать шаблон", () => update("create", { name: input.value })),
        btn("Отмена", () => line.remove()),
      );
      bar.after(line);
      input.focus();
    });
    bar.append(
      btn("Подключить папку", async () => {
        const { folder } = await api("choose");
        if (folder) await update("add", { path: folder });
      }),
      create,
      btn("Обновить", () => update()),
    );
    area.append(
      bar,
      el(
        "div",
        "note",
        "Новые плагины отключены. Проверьте код перед включением. Шаблон содержит свою команду /имя:hello и инструмент в extension.mjs. Расширения запускаются с правами вашего пользователя.",
      ),
    );
    const search = el("input");
    search.type = "search";
    search.placeholder = "Поиск по плагинам";
    search.hidden = plugins.length < 4;
    const box = el("div", "card");
    area.append(
      search,
      el(
        "div",
        "sub",
        "Включено " +
          plugins.filter((x) => x.active).length +
          " из " +
          plugins.length,
      ),
      box,
    );
    for (const x of plugins) {
      const row = el("div", "row pluginItem"),
        desc = el("div"),
        actions = el("div", "pluginButtons");
      desc.append(
        el("b", "", x.name),
        el("span", "scope", x.version || "Локальный"),
        el("small", "", x.description),
        el("small", "", x.components.join(" · ")),
        el("small", "", x.path),
      );
      const path = x.path;
      const toggle = btn(
        x.active ? "Выключить" : "Включить",
        async () => {
          if (
            !x.active &&
            !(await confirmAction(
              "Доверяете плагину " + x.name + "?",
              path +
                " — проверьте скрипты, хуки и MCP-серверы. Они могут выполнять команды на компьютере.",
              "Включить",
            ))
          )
            return;
          await update(x.active ? "disable" : "enable", { path });
        },
        x.active ? "" : "primary",
      );
      actions.append(
        toggle,
        btn("Папка", () => api("plugins", { action: "open", path })),
      );
      if (!x.builtin)
        actions.append(
          btn("Отключить и убрать", async () => {
            if (
              await confirmAction(
                "Убрать " + x.name + "?",
                "Файлы плагина останутся на диске.",
                "Убрать",
              )
            )
              await update("remove", { path });
          }),
        );
      row.append(desc, actions);
      box.append(row);
    }
    search.oninput = () => {
      for (const r of box.children)
        r.hidden = !r.textContent
          .toLowerCase()
          .includes(search.value.toLowerCase());
    };
  }
  await update();
}
function draw() {
  nav();
  page.replaceChildren();
  $("scroll").scrollTop = 0;
  const [name, desc] = query
    ? ["Поиск", "Результаты по всем разделам профиля."]
    : groups[section];
  $("crumb").textContent = "Настройки   /   " + name;
  page.append(el("h1", "", name), el("p", "", desc));
  const keys = Object.keys(config.fields).filter(
    (k) => !["ui.pins", "ui.bookmarks", "ui.projects"].includes(k),
  );
  if (query) {
    const found = keys.filter((k) =>
      (k + " " + config.fields[k].label + " " + config.fields[k].help)
        .toLowerCase()
        .includes(query.toLowerCase()),
    );
    for (const g in groups) {
      const selected = found.filter((k) => config.fields[k].group === g);
      if (selected.length) {
        page.append(el("div", "sub", groups[g][0]));
        rows(selected);
      }
    }
    if (!found.length)
      page.append(
        el("div", "note", "Ничего не найдено. Попробуйте другое название."),
      );
  } else if (section === "mcp" || section === "system") featurePage();
  else if (section === "accounts") accountPage();
  else if (section === "plugins") pluginPage();
  else if (section === "shortcuts") {
    rows(keys.filter((k) => config.fields[k].group === section));
    page.append(el("div", "sub", "Команды терминала и панели"));
    const box = el("div", "card");
    for (const [a, b] of [
      ["/goal", "Поставить цель агенту"],
      ["/mcp", "Серверы и видимость инструментов"],
      ["/system", "Дополнительные инструкции"],
      ["/plugins", "Управление плагинами и создание своих"],
      ["/settings", "Панель настроек"],
      ["/login", "Добавить аккаунт"],
      ["/persistent on · off", "Дополнительный проход"],
      ["/model · /effort", "Модель и усилие"],
      ["claude-bat", "Следующий аккаунт в PowerShell"],
      ["Ctrl + V · Alt + V", "Вставить изображение"],
      ["/focus", "Режим фокуса в чате или профиле терминала"],
      ["/projects · /bookmarks", "Проекты и закладки в окне чата"],
      ["Ctrl + K", "Поиск по настройкам"],
      ["Ctrl + S", "Сохранить профиль"],
      ["Ctrl + Shift + \\", "Скрыть панель навигации"],
    ]) {
      const r = el("div", "row");
      r.append(el("b", "code", a), el("span", "", b));
      box.append(r);
    }
    page.append(box);
  } else {
    if (section === "model") modelBanner();
    rows(keys.filter((k) => config.fields[k].group === section));
    if (section === "claw") importProfile();
    if (section === "plus") {
      projects();
      bookmarks();
    }
    if (section === "status")
      page.append(
        el(
          "div",
          "note",
          "Общий процент — среднее по аккаунтам, для которых доступен этот период. При отключении обновления используются последние ответы прокси и кэш.",
        ),
      );
    if (section === "safety")
      page.append(
        el(
          "div",
          "note",
          "Правила организации и параметры запуска могут иметь приоритет над профилем. Вне рабочего каталога ограничиваются операции записи Claude Code, но не команды оболочки.",
        ),
      );
    const l = el("div", "line");
    l.append(
      btn("Сбросить раздел", async () => {
        if (
          !(await confirmAction(
            "Вернуть начальные значения?",
            "Изменения раздела попадут в черновик. Их можно отменить до сохранения.",
            "Сбросить",
          ))
        )
          return;
        for (const k of keys)
          if (config.fields[k].group === section)
            data[k] = config.fields[k].default;
        draw();
      }),
    );
    page.append(l);
  }
  dirty();
}
async function persist(undo = false) {
  if (saving || (!undo && !Object.keys(delta()).length)) return;
  const changes = delta();
  if (
    undo &&
    !(await confirmAction(
      "Вернуть предыдущие настройки?",
      "Будет отменено последнее сохранение профиля.",
      "Вернуть",
    ))
  )
    return;
  if (
    !undo &&
    "permissions.defaultMode" in changes &&
    !(await confirmAction(
      "Изменить режим разрешений?",
      changes["permissions.defaultMode"] === "bypassPermissions"
        ? "ClawGod сможет выполнять команды, менять и удалять файлы без подтверждения в чате и терминале. Открывайте только доверенные проекты."
        : "Проверьте выбор. Настройки запуска и политики могут переопределять профиль.",
      "Подтвердить",
    ))
  )
    return;
  saving = true;
  dirty();
  try {
    const fresh = await api(undo ? "undo" : "save", {
      revision: config.revision,
      changes,
    });
    Object.assign(config, fresh);
    explicit.clear();
    data = structuredClone(config.values);
    const scroll = $("scroll").scrollTop;
    draw();
    $("scroll").scrollTop = scroll;
    say(
      undo
        ? "Предыдущие параметры восстановлены."
        : "Сохранено. Вернитесь в чат или откройте новую сессию claude-gpt.",
    );
  } finally {
    saving = false;
    dirty();
  }
}
function toggleFocus() {
  focus = !focus;
  style();
}
window.addEventListener("unhandledrejection", (e) => {
  e.preventDefault();
  say(e.reason?.message || "Откройте /settings заново.");
});
$("pin").onclick = () => {
  const p = data["ui.pins"];
  data["ui.pins"] = p.includes(section)
    ? p.filter((k) => k !== section)
    : [...p, section];
  nav();
  dirty();
};
$("active").onclick = () => navigate("accounts");
$("focus").onclick = toggleFocus;
$("search").oninput = (e) => {
  query = e.target.value.trim();
  draw();
};
$("save").onclick = () => persist();
$("undo").onclick = () => persist(true);
$("cancel").onclick = () => {
  explicit.clear();
  data = structuredClone(config.values);
  draw();
};
document.addEventListener("keydown", (e) => {
  if (!config || $("dialog").open) return;
  if (e.ctrlKey && e.code === "KeyS") {
    e.preventDefault();
    persist();
  }
  if (e.ctrlKey && e.code === "KeyK") {
    e.preventDefault();
    focus = false;
    style();
    $("search").focus();
    $("search").select();
  }
  if (e.ctrlKey && e.shiftKey && e.code === "Backslash" && active("focus")) {
    e.preventDefault();
    toggleFocus();
  }
  if (e.key === "Escape" && query && data["ui.escape"]) {
    navigate(section);
  }
});
window.addEventListener("beforeunload", (e) => {
  if (systemDrafts.size || (config && Object.keys(delta()).length)) {
    e.preventDefault();
    e.returnValue = true;
  }
});
let requested = null;
window.addEventListener("message", (e) => {
  if (
    e.origin !== location.origin ||
    e.source !== window.parent ||
    !Object.hasOwn(groups, e.data?.section)
  )
    return;
  if (featureFolder !== e.data.folder) featureScope = "user";
  featureFolder = e.data.folder || "";
  connections = e.data.connections || [];
  requested = e.data.section;
  if (config) {
    navigate(requested);
    window.dispatchEvent(new Event("focus"));
  }
});
async function init() {
  config = await api("init");
  data = structuredClone(config.values);
  if (config.startup === "plugins") section = "plugins";
  if (requested) section = requested;
  focus = innerWidth < 681;
  draw();
  window.addEventListener("focus", async () => {
    // Chat and the terminal can change favorites or the view mode.
    const revision = config.revision;
    const editing = () =>
      saving || $("dialog").open || Object.keys(delta()).length > 0;
    if (editing()) return;
    const fresh = await api("init");
    if (
      editing() ||
      config.revision !== revision ||
      fresh.revision === revision
    )
      return;
    const top = $("scroll").scrollTop;
    config = fresh;
    data = structuredClone(config.values);
    draw();
    $("scroll").scrollTop = top;
  });
  setInterval(
    () =>
      api("ping").catch(() =>
        say("Сеанс завершён. Откройте /settings заново."),
      ),
    35000,
  );
  setInterval(() => {
    if (section === "accounts" && !query && !$("dialog").open)
      refreshAccounts();
  }, 7000);
}
init().catch(() => {
  page.append(
    el("h2", "", "Откройте настройки заново"),
    el(
      "p",
      "",
      "Запустите /settings в OpenCodex или claude-gpt-settings в PowerShell.",
    ),
  );
});
