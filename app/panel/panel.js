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
let codexDraft = {},
  codexQuery = "",
  codexGroup = "model",
  onlyDraft = false;
const invalidDraft = new Map();
let exportedDraft = "{}";
const icons = {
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
  codex: "M8 5l-6 7 6 7 M16 5l6 7-6 7 M14 3l-4 18",
  shortcuts: "M2 5h20v14H2z M6 9h1 M10 9h1 M14 9h1 M18 9h.1 M7 15h10",
};
const groups = {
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
    "Язык и стиль клиента применятся после перезапуска. Пожелания модели — со следующего запроса.",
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
  plus: [
    "Codex++",
    "Настройки окна для Windows по мотивам расширений Codex++.",
  ],
  codex: [
    "Параметры Codex",
    "Импортируйте совместимые параметры или соберите отдельный файл TOML.",
  ],
  shortcuts: [
    "Быстрые команды",
    "Команды и сочетания для Claude GPT и этого окна.",
  ],
};
const buckets = [
  ["Профиль", ["model", "accounts", "routing", "writing", "context", "agents"]],
  [
    "Рабочее место",
    ["terminal", "status", "alerts", "tools", "safety", "network"],
  ],
  ["Дополнения", ["plus", "codex", "shortcuts"]],
];
const labels = {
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
    body: JSON.stringify({ op, ...args }),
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
  root.classList.toggle("motion", data["ui.motion"]);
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
  desc.append(el("b", "", label));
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
const nativeLabel = {
  model: "Модели",
  features: "Флаги функций",
  tui: "Терминал",
  desktop: "Рабочий стол",
  memories: "Память",
  agents: "Агенты",
  browser_use: "Браузер",
  windows: "Windows",
  history: "История",
  general: "Основные",
  audio: "Звук",
  permissions: "Разрешения",
  mcp_servers: "Серверы MCP",
};
function nativeGroup(k) {
  return k.startsWith("model")
    ? "model"
    : k.includes(".")
      ? k.split(".")[0]
      : "general";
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
      "Перенесём совместимые изменения в черновик Claude GPT. Для применения нажмите «Сохранить».",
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
function native() {
  const line = el("div", "line");
  for (const item of config.imports) {
    const keys = Object.keys(item.changes);
    const imp = btn("Из " + item.name + " · " + keys.length, () =>
      preview(item),
    );
    imp.disabled = !keys.length;
    line.append(imp);
  }
  const open = el("a", "", "Открыть Codex ↗");
  open.href = "codex://settings";
  line.append(open);
  page.append(line);
  page.append(
    el(
      "div",
      "note",
      "Редактор Codex · " +
        Object.keys(config.codex).length +
        " полей. Перенесите совместимые значения в профиль или скачайте отдельный TOML. Черновик редактора хранится до закрытия окна. Файлы Codex не изменяются. Не вводите секреты.",
    ),
  );
  const controls = el("div", "line"),
    queryBox = el("input"),
    group = el("select"),
    filter = btn("", () => {
      onlyDraft = !onlyDraft;
      display();
    });
  queryBox.placeholder = "Поиск по ключу Codex";
  queryBox.value = codexQuery;
  group.add(new Option("Все группы", "all"));
  for (const g of [
    ...new Set(Object.keys(config.codex).map(nativeGroup)),
  ].sort())
    group.add(new Option(nativeLabel[g] || g, g));
  group.value = codexGroup;
  group.onchange = () => {
    codexGroup = group.value;
    onlyDraft = false;
    display();
  };
  queryBox.oninput = () => {
    codexQuery = queryBox.value;
    onlyDraft = false;
    display();
  };
  const exp = btn("Скачать TOML", async () => {
    const snapshot = JSON.stringify(codexDraft);
    const { content } = await api("toml", { items: codexDraft });
    const a = el("a");
    a.href = URL.createObjectURL(
      new Blob([content], { type: "text/plain;charset=utf-8" }),
    );
    a.download = "codex-settings.toml";
    a.click();
    exportedDraft = snapshot;
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    say("Экспортирован отдельный файл TOML.");
  });
  const convert = btn("Перенести в Claude GPT", async () =>
    preview({
      name: "редактора Codex",
      ...(await api("convert", { items: codexDraft })),
    }),
  );
  controls.append(queryBox, group, filter, exp, convert);
  page.append(controls);
  const box = el("div", "card");
  page.append(box);
  function count() {
    const invalid = invalidDraft.size;
    const n = Object.keys(codexDraft).length;
    filter.textContent =
      (onlyDraft ? "Показать все" : "Выбрано") +
      " · " +
      (n + invalid) +
      (invalid ? " · Ошибок " + invalid : "");
    convert.disabled = exp.disabled = !n || invalid > 0;
  }
  function display() {
    box.replaceChildren();
    for (const [key, kind] of Object.entries(config.codex)) {
      if (
        onlyDraft
          ? !Object.hasOwn(codexDraft, key) && !invalidDraft.has(key)
          : codexQuery
            ? !key.includes(codexQuery.toLowerCase())
            : codexGroup !== "all" && nativeGroup(key) !== codexGroup
      )
        continue;
      const r = el("div", "row"),
        desc = el("div");
      desc.append(
        el("div", "code", key),
        el(
          "small",
          "",
          kind === "json"
            ? "JSON · строка в кавычках, массив или объект"
            : Array.isArray(kind)
              ? "Выбор значения"
              : kind,
        ),
      );
      r.append(desc);
      let e,
        options =
          kind === "boolean"
            ? ["true", "false"]
            : Array.isArray(kind)
              ? kind
              : null;
      if (options) {
        e = el("select");
        e.add(new Option("Не задано", ""));
        for (const s of options) e.add(new Option(s, s));
      } else {
        e = el("input");
        e.placeholder = "Не задано";
        if (["integer", "number"].includes(kind)) {
          e.type = "number";
          e.step = kind === "integer" ? 1 : "any";
        }
      }
      e.setAttribute("aria-label", key);
      if (invalidDraft.has(key)) {
        e.value = invalidDraft.get(key);
        e.setCustomValidity("Проверьте значение");
      }
      if (Object.hasOwn(codexDraft, key))
        e.value =
          kind === "json"
            ? JSON.stringify(codexDraft[key])
            : String(codexDraft[key]);
      e.oninput = () => {
        e.setCustomValidity("");
        invalidDraft.delete(key);
        try {
          if (!e.validity.valid) throw new Error();
          if (!e.value) delete codexDraft[key];
          else
            codexDraft[key] =
              kind === "json"
                ? JSON.parse(e.value)
                : kind === "boolean"
                  ? e.value === "true"
                  : e.type === "number"
                    ? e.valueAsNumber
                    : e.value;
          if (
            codexDraft[key] === null ||
            (kind === "integer" &&
              e.value &&
              !Number.isSafeInteger(codexDraft[key]))
          )
            throw new Error();
        } catch {
          e.setCustomValidity(
            kind === "json"
              ? "Проверьте JSON. TOML не поддерживает null."
              : "Проверьте число",
          );
          invalidDraft.set(key, e.value);
          delete codexDraft[key];
        }
        count();
      };
      r.append(e);
      box.append(r);
    }
    if (!box.children.length)
      box.append(el("div", "row", "Нет параметров по этому фильтру."));
    count();
  }
  display();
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
    const link = btn("Искать «" + query + "» в схеме Codex", () => {
      codexQuery = query;
      onlyDraft = false;
      navigate("codex");
    });
    const l = el("div", "line");
    l.append(link);
    page.append(l);
  } else if (section === "accounts") accountPage();
  else if (section === "codex") native();
  else if (section === "shortcuts") {
    const box = el("div", "card");
    for (const [a, b] of [
      ["/settings", "Панель настроек"],
      ["/login", "Добавить аккаунт"],
      ["/persistent on · off", "Дополнительный проход"],
      ["/model · /effort", "Модель и усилие"],
      ["claude-bat", "Следующий аккаунт в PowerShell"],
      ["Ctrl + V · Alt + V", "Вставить изображение"],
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
      "Проверьте выбор. Настройки запуска и политики могут переопределять профиль.",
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
        : "Сохранено. Перезапустите claude-gpt для применения настроек клиента.",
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
  if (
    config &&
    (Object.keys(delta()).length ||
      invalidDraft.size ||
      (Object.keys(codexDraft).length &&
        JSON.stringify(codexDraft) !== exportedDraft))
  ) {
    e.preventDefault();
    e.returnValue = true;
  }
});
async function init() {
  config = await api("init");
  data = structuredClone(config.values);
  focus = innerWidth < 681;
  draw();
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
      "Запустите /settings в Claude GPT или claude-gpt-settings в PowerShell.",
    ),
  );
});
