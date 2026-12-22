#!/usr/bin/env python3
"""OpenPerf installer: copies the portable exe to the user profile and creates
shortcuts. Built as a single setup exe with the app exe embedded."""
import ctypes
import os
import shutil
import subprocess
import sys
import winreg

APP_NAME = "OpenPerf"
VERSION = "1.0.2"

MESSAGES = {
    "fr": {
        "title": "Installation de %s %s",
        "intro": "Ce programme installe %s sur votre ordinateur.\nAucun droit administrateur n'est nécessaire pour l'installation.",
        "dest": "Destination : %s",
        "desktop": "Créer un raccourci sur le Bureau",
        "launch": "Lancer %s après l'installation",
        "install": "Installer",
        "cancel": "Annuler",
        "close": "Fermer",
        "launch_btn": "Lancer %s",
        "installing": "Installation en cours…",
        "done": "Installation terminée. %s est installé.",
        "launching": "Démarrage de %s… Acceptez la demande d'administrateur de Windows.",
        "launch_fail": "Impossible de démarrer %s. Utilisez le raccourci OpenPerf du menu Démarrer.",
        "already": "%s est déjà installé. Remplacer la version existante ?",
        "error": "Erreur pendant l'installation :",
        "uac_note": "OpenPerf demande l'autorisation administrateur au démarrage pour lire la température du CPU.",
    },
    "en": {
        "title": "%s %s Setup",
        "intro": "This program installs %s on your computer.\nAdministrator rights are not needed for setup.",
        "dest": "Destination: %s",
        "desktop": "Create a Desktop shortcut",
        "launch": "Launch %s after setup",
        "install": "Install",
        "cancel": "Cancel",
        "close": "Close",
        "launch_btn": "Launch %s",
        "installing": "Installing…",
        "done": "Setup complete. %s is installed.",
        "launching": "Starting %s… Accept the Windows administrator prompt.",
        "launch_fail": "Cannot start %s. Use the OpenPerf shortcut in the Start menu.",
        "already": "%s is already installed. Replace the existing version?",
        "error": "Setup failed:",
        "uac_note": "OpenPerf asks for administrator rights on start to read the CPU temperature.",
    },
}


def detect_lang():
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if (langid & 0x3FF) == 0x0C:
            return "fr"
    except Exception:
        pass
    return "en"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


def install_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_NAME)


def launch_app(target):
    """Start the app with a UAC prompt (the exe needs admin for CPU temperature)."""
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", target, None,
                                                 os.path.dirname(target), 1)
        return rc > 32
    except Exception:
        return False


def create_shortcut(lnk_path, target, icon, workdir):
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
          "$s.TargetPath='%s';$s.IconLocation='%s';$s.WorkingDirectory='%s';$s.Save()"
          % (lnk_path, target, icon, workdir))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-Command", ps], capture_output=True, creationflags=0x08000000)


def write_uninstaller(dest_dir):
    bat = os.path.join(dest_dir, "Uninstall.bat")
    lines = [
        "@echo off",
        'del "%s\\Desktop\\%s.lnk" >nul 2>&1' % (os.environ.get("USERPROFILE", ""), APP_NAME),
        'del "%s\\Microsoft\\Windows\\Start Menu\\Programs\\%s.lnk" >nul 2>&1'
        % (os.environ.get("APPDATA", ""), APP_NAME),
        'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\%s" /f >nul 2>&1'
        % APP_NAME,
        'start "" cmd /c "ping -n 3 127.0.0.1 >nul & rmdir /s /q \\"%s\\""' % dest_dir,
    ]
    with open(bat, "w", encoding="mbcs", errors="replace") as f:
        f.write("\r\n".join(lines) + "\r\n")
    return bat


def register_uninstall(dest_dir, uninstall_bat, size_kb):
    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Uninstall\\" + APP_NAME)
    exe = os.path.join(dest_dir, APP_NAME + ".exe")
    for name, value in (
        ("DisplayName", "%s %s" % (APP_NAME, VERSION)),
        ("DisplayVersion", VERSION),
        ("Publisher", "Verolelb"),
        ("InstallLocation", dest_dir),
        ("DisplayIcon", exe),
        ("UninstallString", '"%s"' % uninstall_bat),
        ("NoModify", 1),
        ("NoRepair", 1),
        ("EstimatedSize", int(size_kb)),
    ):
        winreg.SetValueEx(key, name, 0,
                          winreg.REG_SZ if isinstance(value, str) else winreg.REG_DWORD, value)
    winreg.CloseKey(key)


def do_install(make_desktop):
    src = resource_path(APP_NAME + ".exe")
    dest = install_dir()
    os.makedirs(dest, exist_ok=True)
    target = os.path.join(dest, APP_NAME + ".exe")
    if os.path.abspath(src).lower() != os.path.abspath(target).lower():
        shutil.copy2(src, target)
    start_menu = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                              "Start Menu", "Programs", APP_NAME + ".lnk")
    create_shortcut(start_menu, target, target, dest)
    if make_desktop:
        desktop = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop", APP_NAME + ".lnk")
        create_shortcut(desktop, target, target, dest)
    bat = write_uninstaller(dest)
    register_uninstall(dest, bat, os.path.getsize(target) // 1024)
    return target


def main():
    lang = detect_lang()
    m = MESSAGES[lang]
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title(m["title"] % (APP_NAME, VERSION))
    root.configure(bg="#0b0f16")
    root.resizable(False, False)
    fg, muted, accent = "#e8eef6", "#7e8da1", "#58a6ff"

    tk.Label(root, text=APP_NAME + "  " + VERSION, bg="#0b0f16", fg=fg,
             font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=24, pady=(22, 4))
    tk.Label(root, text=m["intro"] % APP_NAME, bg="#0b0f16", fg=muted,
             font=("Segoe UI", 10), justify="left").pack(anchor="w", padx=24, pady=(0, 10))
    tk.Label(root, text=m["dest"] % install_dir(), bg="#0b0f16", fg=muted,
             font=("Segoe UI", 9)).pack(anchor="w", padx=24, pady=(0, 14))

    desk_var = tk.BooleanVar(value=True)
    desk_chk = tk.Checkbutton(root, text=m["desktop"], variable=desk_var, bg="#0b0f16", fg=fg,
                              selectcolor="#131a24", activebackground="#0b0f16",
                              activeforeground=fg, font=("Segoe UI", 10))
    desk_chk.pack(anchor="w", padx=24, pady=2)
    launch_var = tk.BooleanVar(value=True)
    launch_chk = tk.Checkbutton(root, text=m["launch"] % APP_NAME, variable=launch_var,
                                bg="#0b0f16", fg=fg, selectcolor="#131a24",
                                activebackground="#0b0f16", activeforeground=fg,
                                font=("Segoe UI", 10))
    launch_chk.pack(anchor="w", padx=24, pady=(2, 2))
    tk.Label(root, text=m["uac_note"], bg="#0b0f16", fg=muted,
             font=("Segoe UI", 8)).pack(anchor="w", padx=44, pady=(0, 10))

    status = tk.Label(root, text="", bg="#0b0f16", fg=muted, font=("Segoe UI", 9),
                      wraplength=560, justify="left")
    status.pack(anchor="w", padx=24)
    btns = tk.Frame(root, bg="#0b0f16")
    btns.pack(fill="x", padx=24, pady=(10, 20))

    def make_btn(text, primary, command):
        if primary:
            return tk.Button(btns, text=text, font=("Segoe UI", 10, "bold"),
                             bg=accent, fg="#0b0f16", activebackground="#7ab8ff",
                             relief="flat", padx=18, pady=6, bd=0, command=command)
        return tk.Button(btns, text=text, font=("Segoe UI", 10), bg="#131a24", fg=fg,
                         activebackground="#1b2533", activeforeground=fg, relief="flat",
                         padx=18, pady=6, bd=0, command=command)

    install_btn = make_btn(m["install"], True, None)
    install_btn.pack(side="right")
    cancel_btn = make_btn(m["cancel"], False, root.destroy)
    cancel_btn.pack(side="right", padx=(0, 8))
    state = {"target": None, "installed": False}

    def on_launch():
        target = state["target"] or os.path.join(install_dir(), APP_NAME + ".exe")
        status.configure(text=m["launching"] % APP_NAME, fg=muted)
        root.update_idletasks()
        if launch_app(target):
            root.destroy()
        else:
            status.configure(text=m["launch_fail"] % APP_NAME, fg="#ffb454")

    def on_install():
        dest = install_dir()
        if os.path.exists(os.path.join(dest, APP_NAME + ".exe")):
            if not messagebox.askyesno(APP_NAME, m["already"] % APP_NAME, parent=root):
                return
        install_btn.configure(state="disabled")
        status.configure(text=m["installing"], fg=muted)
        root.update_idletasks()
        try:
            state["target"] = do_install(bool(desk_var.get()))
        except Exception as e:
            status.configure(text="")
            install_btn.configure(state="normal")
            messagebox.showerror(APP_NAME, m["error"] + "\n" + str(e), parent=root)
            return
        state["installed"] = True
        status.configure(text=m["done"] % APP_NAME, fg="#3ddc97")
        desk_chk.configure(state="disabled")
        launch_chk.configure(state="disabled")
        for w in btns.winfo_children():
            w.pack_forget()
        make_btn(m["close"], False, root.destroy).pack(side="right")
        make_btn(m["launch_btn"] % APP_NAME, True, on_launch).pack(side="right", padx=(0, 8))
        root.update_idletasks()
        if launch_var.get():
            on_launch()

    install_btn.configure(command=on_install)
    root.update_idletasks()
    w = max(580, root.winfo_reqwidth())
    root.geometry("%dx%d+%d+%d" % (w, root.winfo_reqheight(), 200, 160))
    root.mainloop()


if __name__ == "__main__":
    main()
