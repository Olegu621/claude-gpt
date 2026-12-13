"""Only these fields may cross the local settings UI boundary."""

MODELS = ["gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-terra"]
FIELDS = {}


def set_effort(profile, model, effort):
    """2.1.346 accepts max at runtime but silently ignores it in effortLevel."""
    env = profile["env"]
    if effort == "max":
        env["CLAUDE_CODE_EFFORT_LEVEL"] = effort
        profile.pop("effortLevel", None)
        profile.get("modelSettings", {}).get(model, {}).pop("effortLevel", None)
    else:
        env.pop("CLAUDE_CODE_EFFORT_LEVEL", None)
        profile["effortLevel"] = effort
        profile.setdefault("modelSettings", {}).setdefault(model, {})["effortLevel"] = (
            effort
        )


def add(group, key, label, default, options=None, help=""):
    FIELDS[key] = {
        "group": group,
        "label": label,
        "default": default,
        "options": options,
        "help": help,
    }


def flags(group, values):
    for line in values.strip().splitlines():
        key, default, label, *hint = line.split("|")
        add(group, key, label, default == "1", None, hint[0] if hint else "")


add("model", "model", "Основная модель", MODELS[0], MODELS)
add(
    "model",
    "effortLevel",
    "Уровень рассуждения",
    "high",
    ["low", "medium", "high", "xhigh", "max"],
    "Доступные уровни зависят от модели и версии клиента.",
)
flags(
    "model",
    """
alwaysThinkingEnabled|1|Расширенное рассуждение
showThinkingSummaries|1|Показывать сводку рассуждений|Если модель вернула сводку.
autoCompactEnabled|1|Автоматически сжимать диалог
""",
)
for slot, idx in (("OPUS", 1), ("SONNET", 2), ("HAIKU", 3), ("FABLE", 0)):
    add(
        "routing",
        f"env.ANTHROPIC_DEFAULT_{slot}_MODEL",
        slot.title(),
        MODELS[idx],
        MODELS,
    )
add("routing", "env.ANTHROPIC_SMALL_FAST_MODEL", "Быстрые операции", MODELS[3], MODELS)
add("routing", "env.CLAUDE_CODE_SUBAGENT_MODEL", "Модель субагентов", MODELS[2], MODELS)
add("routing", "teammateDefaultModel", "Модель участников команды", MODELS[2], MODELS)
add(
    "context",
    "env.CLAUDE_CODE_MAX_CONTEXT_TOKENS",
    "Контекст, токенов",
    272000,
    [8192, 1000000],
)
add(
    "context",
    "env.CLAUDE_CODE_AUTO_COMPACT_WINDOW",
    "Порог сжатия, токенов",
    272000,
    [4096, 1000000],
)
add(
    "context",
    "env.CLAUDE_CODE_MAX_OUTPUT_TOKENS",
    "Максимум токенов ответа",
    128000,
    [1024, 128000],
)
add(
    "context",
    "env.MAX_THINKING_TOKENS",
    "Бюджет рассуждения",
    32000,
    [0, 127999],
    "В адаптивном режиме клиент может игнорировать этот предел.",
)
add("context", "cleanupPeriodDays", "Хранить историю, дней", 30, [1, 3650])
flags(
    "context",
    """
autoMemoryEnabled|1|Автоматическая память проекта
fileCheckpointingEnabled|1|Контрольные точки файлов
showClearContextOnPlanAccept|1|Предлагать очистку контекста после плана
awaySummaryEnabled|1|Краткое резюме после перерыва
""",
)
add(
    "writing",
    "language",
    "Язык ответов",
    "Russian",
    [
        "Russian",
        "English",
        "Spanish",
        "French",
        "German",
        "Chinese",
        "Japanese",
        "Ukrainian",
        "Portuguese",
        "Italian",
    ],
)
add(
    "writing",
    "outputStyle",
    "Стиль Claude Code",
    "default",
    ["default", "Explanatory", "Learning"],
)
add(
    "writing",
    "ui.verbosity",
    "Подробность ответов",
    "auto",
    ["auto", "low", "medium", "high"],
    "Пожелание модели при отправке запроса.",
)
add(
    "writing",
    "ui.personality",
    "Тон",
    "auto",
    ["auto", "friendly", "pragmatic", "mentor", "formal"],
)
add(
    "writing",
    "ui.instructions",
    "Мои инструкции",
    "",
    None,
    "Отправляются модели с запросами. Не указывайте пароли и ключи.",
)
flags(
    "writing",
    """
ui.progress|0|Сообщать о ходе длинных задач
ui.tests|0|Напоминать о проверке изменений
ui.sources|0|Просить ссылки для проверяемых утверждений
ui.summary|0|Краткая сводка в конце задачи
""",
)
add(
    "terminal",
    "theme",
    "Оформление терминала",
    "auto",
    [
        "auto",
        "dark",
        "light",
        "dark-daltonized",
        "light-daltonized",
        "dark-ansi",
        "light-ansi",
    ],
)
add(
    "terminal", "viewMode", "Детали диалога", "default", ["default", "verbose", "focus"]
)
add("terminal", "tui", "Режим терминала", "default", ["default", "fullscreen"])
add("terminal", "editorMode", "Редактирование ввода", "normal", ["normal", "vim"])
add("terminal", "defaultShell", "Оболочка для команд !", "bash", ["bash", "powershell"])
flags(
    "terminal",
    """
ui.paste|1|Вставка фото по Ctrl+V|Windows Terminal. Штатное сочетание Alt+V останется доступным.
prefersReducedMotion|0|Уменьшить анимацию
terminalProgressBarEnabled|1|Прогресс в панели задач
autoScrollEnabled|1|Автоматическая прокрутка
wheelScrollAccelerationEnabled|1|Ускорение прокрутки
spinnerTipsEnabled|1|Подсказки во время работы
syntaxHighlightingDisabled|0|Отключить подсветку синтаксиса
emojiCompletionEnabled|1|Подстановка эмодзи
axScreenReader|0|Режим экранного диктора
showTurnDuration|1|Время выполнения запроса
verbose|0|Подробный вывод инструментов
""",
)
flags(
    "status",
    """
ui.status|1|Показывать строку состояния
ui.statusModel|1|Название модели
ui.statusEffort|1|Уровень рассуждения
ui.statusAccount|1|Активный аккаунт
ui.statusTotals|1|Общие лимиты
ui.statusRaw|1|Сумма и максимум в скобках
ui.statusShort|1|Период 5 часов
ui.statusWeek|1|Период 7 дней
ui.statusColor|1|Цветовые индикаторы
ui.statusContext|0|Заполнение контекста
ui.statusProject|0|Папка текущего проекта
ui.refresh|1|Обновлять лимиты в фоне
""",
)
add("status", "ui.interval", "Частота обновления, секунд", 120, [30, 3600])
add("status", "ui.warning", "Жёлтый остаток, %", 25, [1, 99])
add("status", "ui.critical", "Красный остаток, %", 10, [0, 98])
add("agents", "teammateMode", "Окна участников", "auto", ["auto", "in-process", "tmux"])
add(
    "agents",
    "workflowSizeGuideline",
    "Размер команды",
    "medium",
    ["small", "medium", "large", "unrestricted"],
)
flags(
    "agents",
    """
workflowKeywordTriggerEnabled|1|Предлагать процессы по ключевым словам
disableWorkflows|0|Отключить процессы с несколькими агентами
disableAgentView|0|Скрыть представление агентов
disableBundledSkills|0|Отключить встроенные навыки
disableSkillShellExecution|0|Запретить команды оболочки внутри навыков
""",
)
add("tools", "diffTool", "Просмотр изменений", "auto", ["auto", "terminal"])
flags(
    "tools",
    """
includeGitInstructions|1|Инструкции для Git и pull request
respectGitignore|1|Учитывать .gitignore при выборе файлов
externalEditorContext|1|Передавать контекст во внешний редактор
autoConnectIde|1|Подключаться к IDE
autoInstallIdeExtension|0|Автоустановка расширения IDE
disableClaudeAiConnectors|0|Отключить коннекторы Claude.ai
disableBrowserExternalNavigation|0|Запретить внешнюю навигацию браузера
disableMobileSimulatorTools|0|Отключить инструменты симулятора
""",
)
add(
    "safety",
    "permissions.defaultMode",
    "Разрешения при запуске",
    "inherit",
    ["inherit", "default", "plan", "acceptEdits", "dontAsk"],
    "«Как в лаунчере» сохраняет действующий режим запуска. «Стандартный» запрашивает подтверждение для действий, требующих разрешения.",
)
flags(
    "safety",
    """
permissionExplainerEnabled|1|Объяснять запросы разрешений
permissions.blockWritesOutsideWorkingDirectories|0|Блокировать запись вне рабочих каталогов
disableRemoteControl|0|Отключить удалённое управление
disableAutoMode|0|Отключить автоматический режим
disableDeepLinkRegistration|0|Не регистрировать ссылки приложения
env.DISABLE_TELEMETRY|1|Отключить телеметрию Claude Code
env.DISABLE_ERROR_REPORTING|1|Отключить отправку ошибок
env.CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC|1|Сократить вспомогательный трафик
env.DISABLE_COST_WARNINGS|0|Скрыть предупреждения о расходах
""",
)
add(
    "alerts",
    "preferredNotifChannel",
    "Канал уведомлений",
    "auto",
    ["auto", "terminal_bell", "notifications_disabled"],
)
add(
    "alerts",
    "askUserQuestionTimeout",
    "Ожидание ответа",
    "never",
    ["60s", "5m", "10m", "never"],
    "По таймауту клиент может продолжить с выбранным вариантом.",
)
flags(
    "alerts",
    """
agentPushNotifEnabled|0|Уведомления от агентов
inputNeededNotifEnabled|0|Уведомлять, если требуется ответ
""",
)
for name, label, default in [
    ("API_TIMEOUT_MS", "Ответ модели", 1800000),
    ("MCP_TIMEOUT", "Подключение MCP", 60000),
    ("MCP_TOOL_TIMEOUT", "Вызов инструмента MCP", 900000),
]:
    add("network", "env." + name, label + ", мс", default, [1000, 7200000])
add(
    "network",
    "autoUpdatesChannel",
    "Канал обновлений Claude Code",
    "stable",
    ["stable", "latest"],
)
flags(
    "network",
    """
env.DISABLE_AUTOUPDATER|1|Отключить автообновление Claude Code
""",
)
add("plus", "ui.theme", "Оформление меню", "system", ["system", "light", "dark"])
add("plus", "ui.density", "Плотность списка", "normal", ["normal", "compact"])
add("plus", "ui.scale", "Масштаб меню, %", 100, [85, 130])
flags(
    "plus",
    """
ui.pause|0|Приостановить функции Codex++|Сохраняет выбор модулей ниже.
ui.sidebar|1|Better Sidebar|Закрепляйте избранные разделы кнопкой со звездой.
ui.focus|1|Focus Mode|Ctrl+Shift+\\ скрывает боковую панель этого окна.
ui.browser|1|Better Browser|Закладки в меню. Используется обычный браузер Windows.
ui.motion|1|Плавные переходы
ui.escape|1|Esc очищает поиск
""",
)
add("plus", "ui.pins", "Закреплённые разделы", [], None)
add("plus", "ui.projects", "Избранные проекты", [], None)
add("plus", "ui.bookmarks", "Закладки", [], None)
