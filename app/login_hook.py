import json
import subprocess
import sys
from pathlib import Path


def main():
    event = json.load(sys.stdin)
    if event.get("hook_event_name") != "UserPromptExpansion" or event.get(
        "command_name"
    ) not in ("login", "settings"):
        print("{}")
        return
    root = Path(__file__).resolve().parent
    panel = event["command_name"] == "settings"
    script = root / ("panel.py" if panel else "enroll.pyw")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    message = "Вход в ChatGPT открыт в отдельном окне. Подтвердите код на сайте OpenAI."
    if panel:
        message = "Настройки Claude GPT открыты в отдельном окне."
    try:
        if not script.is_file():
            raise FileNotFoundError()
        subprocess.Popen(
            [str(pythonw), "-I", str(script)],
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    except OSError:
        command = "claude-gpt-settings" if panel else "claude-gpt-login"
        message = f"Не удалось открыть окно. Запустите {command} в PowerShell."
    print(json.dumps({"continue": False, "stopReason": message}))


if __name__ == "__main__":
    main()
