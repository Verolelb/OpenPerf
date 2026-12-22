#!/usr/bin/env python3
"""OpenPerf installer: copies the portable exe to the user profile and creates
shortcuts. Built as a single setup exe with the app exe embedded."""
import ctypes
import os
import shutil
import subprocess
import sys
import time
import winreg

APP_NAME = "OpenPerf"
VERSION = "1.0.7"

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
        "close_fail": "%s est en cours d'exécution et n'a pas pu être fermé. Fermez-le, puis réessayez.",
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
        "close_fail": "%s is running and could not be closed. Close it, then try again.",
    },
    "de": {
        "title": "Installation von %s %s",
        "intro": "Dieses Programm installiert %s auf Ihrem Computer.\nFür die Installation sind keine Administratorrechte nötig.",
        "dest": "Ziel: %s",
        "desktop": "Desktop-Verknüpfung erstellen",
        "launch": "%s nach der Installation starten",
        "install": "Installieren",
        "cancel": "Abbrechen",
        "close": "Schließen",
        "launch_btn": "%s starten",
        "installing": "Installation läuft…",
        "done": "Installation abgeschlossen. %s ist installiert.",
        "launching": "%s wird gestartet… Bestätigen Sie die Administratorabfrage von Windows.",
        "launch_fail": "%s konnte nicht gestartet werden. Nutzen Sie die OpenPerf-Verknüpfung im Startmenü.",
        "already": "%s ist bereits installiert. Vorhandene Version ersetzen?",
        "error": "Fehler bei der Installation:",
        "uac_note": "OpenPerf fordert beim Start Administratorrechte an, um die CPU-Temperatur zu lesen.",
        "close_fail": "%s läuft noch und konnte nicht geschlossen werden. Schließen Sie es und versuchen Sie es erneut.",
    },
    "es": {
        "title": "Instalación de %s %s",
        "intro": "Este programa instala %s en su ordenador.\nNo se necesitan permisos de administrador para la instalación.",
        "dest": "Destino: %s",
        "desktop": "Crear un acceso directo en el Escritorio",
        "launch": "Iniciar %s después de la instalación",
        "install": "Instalar",
        "cancel": "Cancelar",
        "close": "Cerrar",
        "launch_btn": "Iniciar %s",
        "installing": "Instalando…",
        "done": "Instalación completada. %s está instalado.",
        "launching": "Iniciando %s… Acepte la solicitud de administrador de Windows.",
        "launch_fail": "No se pudo iniciar %s. Use el acceso directo OpenPerf del menú Inicio.",
        "already": "%s ya está instalado. ¿Reemplazar la versión existente?",
        "error": "Error durante la instalación:",
        "uac_note": "OpenPerf pide permisos de administrador al inicio para leer la temperatura de la CPU.",
        "close_fail": "%s está en ejecución y no se pudo cerrar. Ciérrelo e inténtelo de nuevo.",
    },
    "it": {
        "title": "Installazione di %s %s",
        "intro": "Questo programma installa %s sul tuo computer.\nL'installazione non richiede privilegi di amministratore.",
        "dest": "Destinazione: %s",
        "desktop": "Crea un collegamento sul Desktop",
        "launch": "Avvia %s dopo l'installazione",
        "install": "Installa",
        "cancel": "Annulla",
        "close": "Chiudi",
        "launch_btn": "Avvia %s",
        "installing": "Installazione in corso…",
        "done": "Installazione completata. %s è installato.",
        "launching": "Avvio di %s… Accetta la richiesta di amministratore di Windows.",
        "launch_fail": "Impossibile avviare %s. Usa il collegamento OpenPerf nel menu Start.",
        "already": "%s è già installato. Sostituire la versione esistente?",
        "error": "Errore durante l'installazione:",
        "uac_note": "OpenPerf chiede i privilegi di amministratore all'avvio per leggere la temperatura della CPU.",
        "close_fail": "%s è in esecuzione e non è stato possibile chiuderlo. Chiudilo e riprova.",
    },
    "pl": {
        "title": "Instalacja %s %s",
        "intro": "Ten program instaluje %s na Twoim komputerze.\nDo instalacji nie są potrzebne uprawnienia administratora.",
        "dest": "Lokalizacja: %s",
        "desktop": "Utwórz skrót na pulpicie",
        "launch": "Uruchom %s po instalacji",
        "install": "Zainstaluj",
        "cancel": "Anuluj",
        "close": "Zamknij",
        "launch_btn": "Uruchom %s",
        "installing": "Instalowanie…",
        "done": "Instalacja zakończona. %s jest zainstalowany.",
        "launching": "Uruchamianie %s… Zaakceptuj monit administratora Windows.",
        "launch_fail": "Nie można uruchomić %s. Użyj skrótu OpenPerf w menu Start.",
        "already": "%s jest już zainstalowany. Zastąpić istniejącą wersję?",
        "error": "Błąd podczas instalacji:",
        "uac_note": "OpenPerf prosi o uprawnienia administratora przy starcie, aby odczytać temperaturę CPU.",
        "close_fail": "%s jest uruchomiony i nie można go zamknąć. Zamknij go i spróbuj ponownie.",
    },
    "ru": {
        "title": "Установка %s %s",
        "intro": "Эта программа установит %s на ваш компьютер.\nДля установки права администратора не нужны.",
        "dest": "Назначение: %s",
        "desktop": "Создать ярлык на рабочем столе",
        "launch": "Запустить %s после установки",
        "install": "Установить",
        "cancel": "Отмена",
        "close": "Закрыть",
        "launch_btn": "Запустить %s",
        "installing": "Установка…",
        "done": "Установка завершена. %s установлен.",
        "launching": "Запуск %s… Подтвердите запрос администратора Windows.",
        "launch_fail": "Не удалось запустить %s. Используйте ярлык OpenPerf в меню «Пуск».",
        "already": "%s уже установлен. Заменить существующую версию?",
        "error": "Ошибка установки:",
        "uac_note": "OpenPerf запрашивает права администратора при запуске для чтения температуры CPU.",
        "close_fail": "%s запущен, и его не удалось закрыть. Закройте его и повторите попытку.",
    },
    "zh": {
        "title": "安装 %s %s",
        "intro": "此程序将在您的电脑上安装 %s。\n安装不需要管理员权限。",
        "dest": "目标位置：%s",
        "desktop": "在桌面创建快捷方式",
        "launch": "安装后启动 %s",
        "install": "安装",
        "cancel": "取消",
        "close": "关闭",
        "launch_btn": "启动 %s",
        "installing": "正在安装…",
        "done": "安装完成。%s 已安装。",
        "launching": "正在启动 %s… 请接受 Windows 管理员请求。",
        "launch_fail": "无法启动 %s。请使用开始菜单中的 OpenPerf 快捷方式。",
        "already": "%s 已安装。是否替换现有版本？",
        "error": "安装出错：",
        "uac_note": "OpenPerf 启动时会请求管理员权限，以读取 CPU 温度。",
        "close_fail": "%s 正在运行，无法关闭。请先关闭它，然后重试。",
    },
    "pt": {
        "title": "Instalação do %s %s",
        "intro": "Este programa instala o %s no seu computador.\nNão são necessários direitos de administrador para a instalação.",
        "dest": "Destino: %s",
        "desktop": "Criar um atalho na Área de Trabalho",
        "launch": "Iniciar %s após a instalação",
        "install": "Instalar",
        "cancel": "Cancelar",
        "close": "Fechar",
        "launch_btn": "Iniciar %s",
        "installing": "Instalando…",
        "done": "Instalação concluída. %s está instalado.",
        "launching": "Iniciando %s… Aceite o pedido de administrador do Windows.",
        "launch_fail": "Não foi possível iniciar %s. Use o atalho OpenPerf no menu Iniciar.",
        "already": "%s já está instalado. Substituir a versão existente?",
        "error": "Erro durante a instalação:",
        "uac_note": "O OpenPerf pede direitos de administrador ao iniciar para ler a temperatura da CPU.",
        "close_fail": "%s está em execução e não foi possível fechá-lo. Feche-o e tente novamente.",
    },
    "nl": {
        "title": "Installatie van %s %s",
        "intro": "Dit programma installeert %s op uw computer.\nEr zijn geen administratorrechten nodig voor de installatie.",
        "dest": "Bestemming: %s",
        "desktop": "Snelkoppeling op het bureaublad maken",
        "launch": "%s starten na de installatie",
        "install": "Installeren",
        "cancel": "Annuleren",
        "close": "Sluiten",
        "launch_btn": "%s starten",
        "installing": "Bezig met installeren…",
        "done": "Installatie voltooid. %s is geïnstalleerd.",
        "launching": "%s wordt gestart… Accepteer de administratorvraag van Windows.",
        "launch_fail": "Kan %s niet starten. Gebruik de OpenPerf-snelkoppeling in het Startmenu.",
        "already": "%s is al geïnstalleerd. Bestaande versie vervangen?",
        "error": "Fout tijdens de installatie:",
        "uac_note": "OpenPerf vraagt bij het starten administratorrechten om de CPU-temperatuur te lezen.",
        "close_fail": "%s is actief en kon niet worden gesloten. Sluit het en probeer het opnieuw.",
    },
    "ja": {
        "title": "%s %s のインストール",
        "intro": "このプログラムは %s をコンピューターにインストールします。\nインストールには管理者権限は必要ありません。",
        "dest": "インストール先: %s",
        "desktop": "デスクトップにショートカットを作成",
        "launch": "インストール後に %s を起動",
        "install": "インストール",
        "cancel": "キャンセル",
        "close": "閉じる",
        "launch_btn": "%s を起動",
        "installing": "インストール中…",
        "done": "インストール完了。%s をインストールしました。",
        "launching": "%s を起動しています… Windows の管理者確認を承認してください。",
        "launch_fail": "%s を起動できません。スタートメニューの OpenPerf ショートカットを使用してください。",
        "already": "%s は既にインストールされています。既存のバージョンを置き換えますか？",
        "error": "インストールエラー:",
        "uac_note": "OpenPerf は CPU 温度を読み取るため、起動時に管理者権限を要求します。",
        "close_fail": "%s は実行中で、閉じることができませんでした。閉じてからもう一度お試しください。",
    },
}

LANGIDS = {
    0x04: "zh", 0x07: "de", 0x0A: "es", 0x0C: "fr", 0x10: "it",
    0x11: "ja", 0x13: "nl", 0x15: "pl", 0x16: "pt", 0x19: "ru",
}
FONT = "Segoe UI"


def detect_lang():
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return LANGIDS.get(langid & 0x3FF, "en")
    except Exception:
        pass
    return "en"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


def install_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Programs", APP_NAME)


def quit_flag_path():
    base = os.environ.get("APPDATA", os.path.expanduser("~"))
    return os.path.join(base, APP_NAME, "quit.flag")


def is_running(path):
    """True when the exe file is locked by a running process."""
    if not os.path.exists(path):
        return False
    try:
        with open(path, "r+b"):
            return False
    except OSError:
        return True


def _pids_for(target):
    """Process ids whose image path is target."""
    pids = []
    try:
        k32 = ctypes.windll.kernel32

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                ("th32ProcessID", ctypes.c_uint32), ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", ctypes.c_uint32), ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32), ("pcPriClassBase", ctypes.c_int32),
                ("dwFlags", ctypes.c_uint32), ("szExeFile", ctypes.c_wchar * 260),
            ]

        want = os.path.normcase(os.path.abspath(target))
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        if snap == ctypes.c_void_p(-1).value or not snap:
            return pids
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(entry)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == (APP_NAME + ".exe").lower():
                    h = k32.OpenProcess(0x1000, False, entry.th32ProcessID)
                    if h:
                        try:
                            buf = ctypes.create_unicode_buffer(1024)
                            size = ctypes.c_uint32(1024)
                            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                                if os.path.normcase(buf.value) == want:
                                    pids.append(int(entry.th32ProcessID))
                        finally:
                            k32.CloseHandle(h)
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)
    except Exception:
        pass
    return pids


def kill_target(target):
    """End OpenPerf processes that run the exe at target. True when the file is free."""
    if not is_running(target):
        return True
    for force, wait in ((False, 1.0), (True, 2.0)):
        for pid in _pids_for(target):
            cmd = ["taskkill"] + (["/F"] if force else []) + ["/PID", str(pid)]
            try:
                subprocess.run(cmd, capture_output=True, creationflags=0x08000000)
            except Exception:
                pass
        deadline = time.time() + wait
        while time.time() < deadline:
            time.sleep(0.1)
            if not is_running(target):
                return True
    return not is_running(target)


class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32), ("fMask", ctypes.c_uint32), ("hwnd", ctypes.c_void_p),
        ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p),
        ("lpParameters", ctypes.c_wchar_p), ("lpDirectory", ctypes.c_wchar_p),
        ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p), ("lpIDList", ctypes.c_void_p),
        ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p), ("dwHotKey", ctypes.c_uint32),
        ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p),
    ]


def run_elevated(args, timeout=30.0):
    """Run this program with admin rights and wait for it. Shows one UAC prompt."""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        params = subprocess.list2cmdline(args)
    else:
        exe = sys.executable
        params = subprocess.list2cmdline([os.path.abspath(__file__)] + args)
    sei = _SHELLEXECUTEINFOW()
    sei.cbSize = ctypes.sizeof(sei)
    sei.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb = "runas"
    sei.lpFile = exe
    sei.lpParameters = params
    sei.nShow = 0
    try:
        if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):
            return False
        h = sei.hProcess
        if not h:
            return False
        k32 = ctypes.windll.kernel32
        k32.WaitForSingleObject(ctypes.c_void_p(h), int(timeout * 1000))
        code = ctypes.c_uint32(1)
        k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k32.CloseHandle(ctypes.c_void_p(h))
        return code.value == 0
    except Exception:
        return False


def close_running(target):
    """Silently close a running OpenPerf before replacing its exe.

    1. quit.flag: the app closes itself quietly (saves its settings).
    2. End the processes directly (works when setup runs as administrator).
    3. Old versions (1.0.3 and older) run as administrator and do not watch
       quit.flag. Windows needs one UAC prompt to let an elevated helper
       close them.
    """
    if not is_running(target):
        return True
    flag = quit_flag_path()
    try:
        os.makedirs(os.path.dirname(flag), exist_ok=True)
        with open(flag, "w", encoding="utf-8") as f:
            f.write("quit")
    except Exception:
        pass
    try:
        deadline = time.time() + 2.5
        while time.time() < deadline:
            time.sleep(0.12)
            if not is_running(target):
                return True
    finally:
        try:
            os.remove(flag)
        except Exception:
            pass
    if kill_target(target):
        return True
    if not is_running(target):
        return True
    run_elevated(["--close-app", target])
    return not is_running(target)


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
        'schtasks /delete /tn "%s" /f >nul 2>&1' % APP_NAME,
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
    was_running = is_running(target)
    if was_running and not close_running(target):
        raise RuntimeError("__close_fail__")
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
    return target, was_running


def main():
    global FONT
    # Elevated helper mode: close the running app, no window, then exit.
    for i, a in enumerate(sys.argv):
        if a == "--close-app":
            tgt = (sys.argv[i + 1] if i + 1 < len(sys.argv)
                   else os.path.join(install_dir(), APP_NAME + ".exe"))
            sys.exit(0 if kill_target(tgt) else 1)
    lang = detect_lang()
    for i, a in enumerate(sys.argv):
        if a == "--lang" and i + 1 < len(sys.argv) and sys.argv[i + 1] in MESSAGES:
            lang = sys.argv[i + 1]
    m = MESSAGES[lang]
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import messagebox

    root = tk.Tk()
    for fam in ({"zh": ["Microsoft YaHei UI", "Microsoft YaHei", "SimHei"],
                 "ja": ["Yu Gothic UI", "Meiryo UI", "MS UI Gothic"]}.get(lang, []) + ["Segoe UI"]):
        try:
            if fam in tkfont.families(root):
                FONT = fam
                break
        except Exception:
            pass
    root.title(m["title"] % (APP_NAME, VERSION))
    root.configure(bg="#0b0f16")
    root.resizable(False, False)
    fg, muted, accent = "#e8eef6", "#7e8da1", "#58a6ff"

    tk.Label(root, text=APP_NAME + "  " + VERSION, bg="#0b0f16", fg=fg,
             font=(FONT, 18, "bold")).pack(anchor="w", padx=24, pady=(22, 4))
    tk.Label(root, text=m["intro"] % APP_NAME, bg="#0b0f16", fg=muted,
             font=(FONT, 10), justify="left").pack(anchor="w", padx=24, pady=(0, 10))
    tk.Label(root, text=m["dest"] % install_dir(), bg="#0b0f16", fg=muted,
             font=(FONT, 9)).pack(anchor="w", padx=24, pady=(0, 14))

    desk_var = tk.BooleanVar(value=True)
    desk_chk = tk.Checkbutton(root, text=m["desktop"], variable=desk_var, bg="#0b0f16", fg=fg,
                              selectcolor="#131a24", activebackground="#0b0f16",
                              activeforeground=fg, font=(FONT, 10))
    desk_chk.pack(anchor="w", padx=24, pady=2)
    launch_var = tk.BooleanVar(value=True)
    launch_chk = tk.Checkbutton(root, text=m["launch"] % APP_NAME, variable=launch_var,
                                bg="#0b0f16", fg=fg, selectcolor="#131a24",
                                activebackground="#0b0f16", activeforeground=fg,
                                font=(FONT, 10))
    launch_chk.pack(anchor="w", padx=24, pady=(2, 2))
    tk.Label(root, text=m["uac_note"], bg="#0b0f16", fg=muted,
             font=(FONT, 8)).pack(anchor="w", padx=44, pady=(0, 10))

    status = tk.Label(root, text="", bg="#0b0f16", fg=muted, font=(FONT, 9),
                      wraplength=560, justify="left")
    status.pack(anchor="w", padx=24)
    btns = tk.Frame(root, bg="#0b0f16")
    btns.pack(fill="x", padx=24, pady=(10, 20))

    def make_btn(text, primary, command):
        if primary:
            return tk.Button(btns, text=text, font=(FONT, 10, "bold"),
                             bg=accent, fg="#0b0f16", activebackground="#7ab8ff",
                             relief="flat", padx=18, pady=6, bd=0, command=command)
        return tk.Button(btns, text=text, font=(FONT, 10), bg="#131a24", fg=fg,
                         activebackground="#1b2533", activeforeground=fg, relief="flat",
                         padx=18, pady=6, bd=0, command=command)

    install_btn = make_btn(m["install"], True, None)
    install_btn.pack(side="right")
    cancel_btn = make_btn(m["cancel"], False, root.destroy)
    cancel_btn.pack(side="right", padx=(0, 8))
    state = {"target": None, "installed": False, "was_running": False}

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
            target, was_running = do_install(bool(desk_var.get()))
            state["target"] = target
            state["was_running"] = was_running
        except Exception as e:
            status.configure(text="")
            install_btn.configure(state="normal")
            msg = m["close_fail"] % APP_NAME if str(e) == "__close_fail__" else str(e)
            messagebox.showerror(APP_NAME, m["error"] + "\n" + msg, parent=root)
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
        # If the app was running before setup, restart the new version silently
        # so the user keeps their monitor.
        if launch_var.get() or state.get("was_running"):
            on_launch()

    install_btn.configure(command=on_install)
    root.update_idletasks()
    w = max(580, root.winfo_reqwidth())
    root.geometry("%dx%d+%d+%d" % (w, root.winfo_reqheight(), 200, 160))
    root.mainloop()


if __name__ == "__main__":
    main()
