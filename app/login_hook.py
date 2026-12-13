import json
import subprocess
import sys
from pathlib import Path


def main():
    event = json.load(sys.stdin)
    if (
        event.get("hook_event_name") != "UserPromptExpansion"
        or event.get("command_name") != "login"
    ):
        print("{}")
        return
    root = Path(__file__).resolve().parent
    script = root / "enroll.pyw"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    message = "Вход в ChatGPT открыт в отдельном окне. Подтвердите код на сайте OpenAI."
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
        message = "Не удалось открыть окно. Запустите claude-gpt-login в PowerShell."
    print(json.dumps({"continue": False, "stopReason": message}))


if __name__ == "__main__":
    main()
