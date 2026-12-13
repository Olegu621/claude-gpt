import os
import json
import threading
import queue
import tkinter as tk
import tempfile
import ctypes
import sys
from pathlib import Path

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
base = Path.home() / ".config/litellm/chatgpt"
slots = base / "accounts"
status = base / "enroll-status.txt"
url = "https://auth.openai.com/codex/device"
title = "Claude GPT  •  Вход в ChatGPT"
mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\ClaudeGPTLoginSingle")
if ctypes.windll.kernel32.GetLastError() == 183:
    win = ctypes.windll.user32.FindWindowW(None, title)
    if win:
        ctypes.windll.user32.ShowWindow(win, 9)
        ctypes.windll.user32.SetForegroundWindow(win)
    sys.exit()
q = queue.Queue()


def emit(kind, msg=""):
    q.put((kind, msg))


def load(p):
    return json.loads(p.read_bytes())


def slot(n):
    return slots / f"account{n}.json"


def install(rec, n):
    if (
        not rec.get("account_id")
        or not rec.get("refresh_token")
        or not rec.get("access_token")
    ):
        raise ValueError()
    if any(
        load(p).get("account_id") == rec["account_id"]
        for p in slots.glob("account*.json")
    ):
        return False
    with tempfile.NamedTemporaryFile(
        "w", dir=slots, suffix=".pending", delete=False
    ) as f:
        json.dump(rec, f)
    tmp = Path(f.name)
    try:
        os.link(tmp, slot(n))
    finally:
        tmp.unlink(missing_ok=True)
    if not (slots / "state.json").is_file() and n == 1:
        import runpy

        rot = runpy.run_path(str(base / "auth_rotator.py"))
        rot["install_link"]("account1")
        rot["save_state"](
            dict(active="account1", burned={}, switched_at=0, switched_from=None)
        )
    return True


def worker(n):
    try:
        from litellm.llms.chatgpt.authenticator import (
            Authenticator,
            CHATGPT_DEVICE_VERIFY_URL,
        )

        if CHATGPT_DEVICE_VERIFY_URL != url:
            raise ValueError()
        au = Authenticator(auth_file=str(slots / "unused.pending"))
        info = au._request_device_code()
        emit("code", info["user_code"])
        response = au._poll_for_authorization_code(info)
        rec = au._build_auth_record(au._exchange_code_for_tokens(response))
        if not install(rec, n):
            emit(
                "duplicate",
                "Этот аккаунт уже подключён. Выберите другой аккаунт в браузере и повторите вход.",
            )
        else:
            emit("ok")
            try:
                import runpy

                runpy.run_path(
                    str(base.parent / "claude-gpt-dev" / "quota_refresh.py")
                )["refresh"]()
            except Exception:
                pass
    except Exception as e:
        emit(
            "error",
            "Вход не завершён. Повторите попытку.  "
            + type(e).__name__
            + " "
            + str(getattr(e, "status_code", "")),
        )


if "--wizard" in sys.argv:
    # The parent WPF window consumes this private pipe. Never log the device code.
    def emit(kind, msg=""):
        print(kind + (" " + msg if kind == "code" else ""), flush=True)

    number = 1
    while slot(number).exists():
        number += 1
    worker(number)
    sys.exit()

root = tk.Tk()
root.title(title)
root.attributes("-topmost", True)
root.configure(bg="#f4f6fa")
root.resizable(False, False)


def label(size, bold=False, fg="#202a42"):
    w = tk.Label(
        root,
        bg="#f4f6fa",
        fg=fg,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        wraplength=390,
        justify="center",
    )
    w.pack(padx=18, pady=5)
    return w


heading = label(15, True)
hint = label(11)
value = tk.StringVar()
code = tk.Entry(
    root,
    textvariable=value,
    font=("Consolas", 23, "bold"),
    justify="center",
    width=16,
    readonlybackground="#f4f6fa",
    fg="#1155a0",
    state="readonly",
    relief="flat",
)
code.pack(padx=18, pady=5)
code.bind("<ButtonRelease-1>", lambda e: code.select_range(0, "end"))
button = tk.Button(
    root,
    font=("Segoe UI", 11, "bold"),
    bg="#1155a0",
    fg="white",
    relief="flat",
    padx=18,
    pady=7,
)
button.pack(padx=25, pady=8)
foot = label(9, False, "#53627a")


def open_login():
    try:
        os.startfile(url)
    except OSError:
        foot.config(text="Откройте вручную https://auth.openai.com/codex/device")


def record(kind):
    status.write_text(f"{current} {kind}", encoding="ascii")


def start():
    global current
    current = 1
    while slot(current).exists():
        current += 1
    value.set("")
    foot.config(text="Вводите код только на auth.openai.com/codex/device")
    record("starting")
    heading.config(text=f"ChatGPT   •   Новый аккаунт №{current}")
    hint.config(text="Запрашиваю одноразовый код у OpenAI…")
    button.config(text="Ожидание…", state="disabled")
    threading.Thread(target=worker, args=(current,), daemon=True).start()


def poll():
    while not q.empty():
        kind, msg = q.get()
        record(kind)
        if kind == "code":
            hint.config(
                text="Выберите "
                + ("первый" if current == 1 else "другой")
                + " аккаунт в браузере. Введите код на странице OpenAI и подтвердите вход."
            )
            value.set(msg)
            button.config(
                text="Открыть страницу входа", state="normal", command=open_login
            )
            open_login()
        elif kind == "ok":
            value.set("✓")
            heading.config(text=f"Аккаунт №{current} подключён")
            hint.config(
                text="Аккаунт добавлен в список переключения. Текущий выбор сохранён."
            )
            button.config(text="Готово", state="normal", command=root.destroy)
            foot.config(text="Следующий аккаунт — claude-bat в PowerShell")
        else:
            value.set("")
            hint.config(text=msg)
            button.config(text="Повторить вход", state="normal", command=start)
    root.after(250, poll)


root.geometry(f"+{max(0, root.winfo_screenwidth() - 480)}+95")
root.minsize(440, 285)
root.protocol("WM_DELETE_WINDOW", lambda: (record("closed"), root.destroy()))
start()
poll()
root.mainloop()
