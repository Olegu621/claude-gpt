import json
import runpy
import subprocess
import sys
from pathlib import Path


def main():
    event = json.load(sys.stdin)
    if event.get("hook_event_name") != "UserPromptExpansion" or event.get(
        "command_name"
    ) not in (
        "login",
        "settings",
        "focus",
        "bookmarks",
        "projects",
        "plugins",
        "gpt-plugins",
    ):
        print("{}")
        return
    root = Path(__file__).resolve().parent
    tag = event["command_name"]
    if tag == "gpt-plugins":
        tag = "plugins"
    if tag == "focus":
        try:
            panel = runpy.run_path(str(root / "panel.py"))
            rev = panel["revision"]()
            v = panel["values"](
                panel["read"](panel["PROFILE"]), panel["read"](panel["PREFS"])
            )
            enabled = v["viewMode"] != "focus"
            if enabled and (v["ui.pause"] or not v["ui.focus"]):
                message = "Включите фокус в /settings."
            else:
                panel["save"]({"viewMode": "focus" if enabled else "default"}, rev)
                message = (
                    "Фокус включён." if enabled else "Фокус выключен."
                ) + " Для применения в терминале перезапустите claude-gpt."
        except (ValueError, OSError):
            message = "Не удалось переключить фокус. Проверьте профиль в /settings."
        print(json.dumps({"continue": False, "stopReason": message}))
        return
    filename, command, message = {
        "login": (
            "enroll.pyw",
            "claude-gpt-login",
            "Вход в ChatGPT открыт в отдельном окне. Подтвердите код на сайте OpenAI.",
        ),
        "plugins": (
            "panel.py",
            "claude-gpt-settings",
            "Плагины Claude GPT открыты в отдельном окне.",
        ),
        "settings": (
            "panel.py",
            "claude-gpt-settings",
            "Настройки Claude GPT открыты в отдельном окне.",
        ),
        "projects": (
            "chat.py",
            "claude-gpt-chat",
            "Открыт выбор проекта в Claude GPT.",
        ),
        "bookmarks": ("chat.py", "claude-gpt-chat", "Открыты закладки в Claude GPT."),
    }[tag]
    script = root / filename
    args = ["--" + tag] if filename == "chat.py" or tag == "plugins" else []
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    try:
        if not script.is_file():
            raise FileNotFoundError()
        subprocess.Popen(
            [str(pythonw), "-I", str(script), *args],
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    except OSError:
        message = f"Не удалось открыть окно. Запустите {command} в PowerShell."
    print(json.dumps({"continue": False, "stopReason": message}))


if __name__ == "__main__":
    main()
