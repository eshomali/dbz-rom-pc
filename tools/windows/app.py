"""Trilogy Setup. Run as a module from source or as a stand-alone Windows app."""
from pathlib import Path
import ctypes
import os
import queue
import subprocess
import sys
import threading

from tools.windows import setup


def folder():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[2]


def log(root, message):
    try:
        with (root / "setup.log").open("a", encoding="utf8") as stream:
            print(message, file=stream)
    except OSError:
        pass
    if sys.stdout is not None:
        print(message, flush=True)


def window(root, initial):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    ctypes.windll.user32.SetProcessDPIAware()
    app = tk.Tk()
    app.title("Trilogy Setup")
    app.configure(bg="#edf1f5")
    app.resizable(True, False)
    style = ttk.Style(app)
    style.theme_use("clam")
    style.configure("TButton", font=("Segoe UI", 10), padding=(12, 7),
                    background="#e3eaf2", foreground="#17293e", borderwidth=0)
    style.map("TButton", background=[("active", "#cbd9e9")])
    style.configure("Go.TButton", font=("Segoe UI Semibold", 10),
                    foreground="white", background="#1455ac")
    style.map("Go.TButton", background=[("disabled", "#d0d9e4"), ("active", "#0d418a")],
              foreground=[("disabled", "#516275")])
    style.configure("Horizontal.TProgressbar", background="#2465b6", troughcolor="#dce4ee",
                    borderwidth=0, thickness=5)

    def label(parent, text, size=10, color="#152d46", bold=False, **options):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color, anchor="w", justify="left",
                        font=("Segoe UI Semibold" if bold else "Segoe UI", size), **options)

    header = tk.Frame(app, bg="#142a43", padx=26, pady=18)
    header.pack(fill="x")
    label(header, "TRILOGY   /   WINDOWS", 9, "#fec466", True).pack(anchor="w")
    label(header, "Set up your games", 19, "white", True).pack(anchor="w")
    body = tk.Frame(app, bg=app["bg"], padx=26, pady=19)
    body.pack(fill="both", expand=True)
    label(body, "Select your three standalone US .gba files in any order.", 11, bold=True).pack(anchor="w")
    label(body, "Setup works offline. Once installed, you can play without the original files.",
          color="#495e72").pack(anchor="w", pady=(0, 13))
    table = tk.Frame(body, bg="white", padx=16, pady=5)
    table.pack(fill="x")
    table.columnconfigure(0, weight=1)
    inputs, tags, controls = {}, {}, []
    events = queue.Queue()
    data = root / "userdata"
    live = data / "content"
    busy = False

    def button(parent, text, callback, main=False):
        b = ttk.Button(parent, text=text, command=callback, style="Go.TButton" if main else "TButton")
        controls.append(b)
        return b

    def refresh():
        for key, field in tags.items():
            if key in inputs:
                name = inputs[key].name
                field.configure(text="Verified  ·  " + (name if len(name) <= 48 else name[:44] + "…"),
                                fg="#116548")
            else:
                field.configure(text="Choose a file", fg="#586e87")
        for control in controls:
            control.configure(state="disabled" if busy else "normal")
        if busy:
            return
        if len(inputs) != 3:
            install.state(["disabled"])
        if not (data / "pack-backups").is_dir():
            restore.state(["disabled"])
        if not all((live / key / "pack.json").is_file() for key in setup.LAYERS):
            play.state(["disabled"])

    def select(paths):
        rejected = []
        batch = set()
        for path in map(Path, paths):
            try:
                key, _, _ = setup.read_image(path)
                if key in batch:
                    raise setup.Invalid(f"duplicate of {setup.TITLES[key]}")
                batch.add(key)
                inputs[key] = path
            except setup.Invalid as error:
                rejected.append(f"{path.name} — {error}")
        refresh()
        if rejected:
            messagebox.showwarning("Check game files", "\n".join(rejected), parent=app)
        if len(inputs) == 3:
            status.configure(text="All three inputs verified. Close any running game before installing.")
        elif paths:
            status.configure(text=f"{len(inputs)} of 3 games selected. Choose the remaining files.")

    def browse():
        select(filedialog.askopenfilenames(parent=app, title="Select one or more games",
                                           filetypes=[("Game Boy Advance", "*.gba"), ("All files", "*.*")]))

    def run(action):
        nonlocal busy
        if busy:
            return
        if action in ("install", "restore") and live.exists():
            prompt = ("Switch to the previous content? This includes its mods and overrides."
                      if action == "restore" else
                      "Replace the generated packs? Current mods and override folders will be copied forward.")
            if not messagebox.askokcancel("Confirm content change",
                    prompt + "\n\nCurrent content will be archived. Saves and controls stay in place.", parent=app):
                return
        busy = True
        refresh()
        bar["value"] = 1
        status.configure(text="Checking installation…", fg="#152d46")
        sources = list(inputs.values())

        def worker():
            def progress(text, n):
                events.put(("progress", text, n))
            try:
                result = setup.execute(root, action, sources, progress)
                events.put(("done", result, 100))
            except Exception as exc:
                events.put(("error", str(exc), 0))

        threading.Thread(target=worker).start()
        app.after(80, pump)

    def pump():
        nonlocal busy
        while not events.empty():
            kind, text, n = events.get()
            log(root, text)
            bar["value"] = n
            if kind == "error":
                status.configure(text="Check the message and try again. Details are in setup.log.", fg="#a43724")
                messagebox.showerror("Setup needs attention", text, parent=app)
            else:
                status.configure(text=text, fg="#116548" if kind == "done" else "#152d46")
            if kind != "progress":
                busy = False
                refresh()
        if busy:
            app.after(80, pump)

    def start():
        try:
            subprocess.Popen([root / "Play Trilogy.exe"], cwd=root)
        except OSError as exc:
            messagebox.showerror("Could not launch Trilogy", str(exc), parent=app)
        else:
            app.destroy()

    for i, (key, title) in enumerate(setup.TITLES.items()):
        if i:
            ttk.Separator(table).grid(row=i*3-1, column=0, columnspan=2, sticky="ew")
        label(table, title, 11, bold=True).grid(row=i*3, column=0, sticky="w", pady=(10, 0))
        tags[key] = label(table, "", 9)
        tags[key].grid(row=i*3+1, column=0, sticky="w", pady=(0, 10))
        button(table, "Browse…", browse).grid(row=i*3, column=1, rowspan=2, sticky="e", padx=(18, 0))
    bar = ttk.Progressbar(body, mode="determinate")
    bar.pack(fill="x", pady=(17, 8))
    status = label(body, "Choose Browse to select one or more games.", height=2)
    status.pack(fill="x")
    status.bind("<Configure>", lambda e: status.configure(wraplength=max(100, e.width - 8)))
    actions = tk.Frame(body, bg=body["bg"])
    actions.pack(fill="x", pady=(12, 0))
    button(actions, "Check files", lambda: run("check")).pack(side="left")
    restore = button(actions, "Restore previous", lambda: run("restore"))
    restore.pack(side="left", padx=(8, 25))
    play = button(actions, "Play Trilogy", start)
    play.pack(side="right")
    install = button(actions, "Install Trilogy", lambda: run("install"), True)
    install.pack(side="right", padx=(0, 8))
    refresh()
    if not play.instate(["disabled"]):
        status.configure(text="Installed. Check the local packs or open Trilogy.")
    app.update_idletasks()
    app.minsize(app.winfo_reqwidth(), app.winfo_reqheight())
    app.protocol("WM_DELETE_WINDOW", lambda: app.bell() if busy else app.destroy())
    if (data / ".trilogy-previous").exists():
        run("recover")
    else:
        select(initial or sorted((root / "input").glob("*.gba")))
    app.mainloop()


def main():
    root = folder()
    args = sys.argv[1:]
    if not args or not args[0].startswith("--"):
        window(root, args)
        return 0
    try:
        action = args[0][2:]
        if action not in {"install", "check", "restore", "recover"} or (action != "install" and len(args) != 1):
            raise setup.Invalid("Use --install GAME GAME GAME, --check, --restore or --recover.")
        result = setup.execute(root, action, list(map(Path, args[1:])), lambda text, n: log(root, f"{n}% {text}"))
        log(root, result)
        return 0
    except Exception as exc:
        log(root, f"Setup failed. {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
