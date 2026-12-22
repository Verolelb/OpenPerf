#!/usr/bin/env python3
"""OpenPerf - compact and resizable PC performance monitor for Windows.

Shows CPU, GPU, RAM, network and disk activity with live graphs, plus CPU and
GPU temperatures. CPU temperature needs administrator rights (sensor driver).
The interface follows the Windows display language and can be changed with
the small language selector in the header.
"""
import ctypes
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import winreg
from collections import deque

import psutil
import tkinter as tk
import tkinter.font as tkfont

# ---------------------------------------------------------------- palette ---
BG = "#0b0f16"
CARD = "#131a24"
CARD_BORDER = "#202b3a"
TRACK = "#1b2533"
GRID = "#1c2736"
AXIS = "#283748"
TEXT = "#e8eef6"
MUTED = "#7e8da1"
DIM = "#566478"
GRIP = "#4d617d"

ACCENT_CPU = "#58a6ff"
ACCENT_GPU = "#bc8cff"
ACCENT_RAM = "#3ddc97"
ACCENT_NET = "#ffd166"
ACCENT_DISK = "#ff8f6b"

OK = "#3ddc97"
WARN = "#ffb454"
HOT = "#ff6259"

HIST_N = 60
SAMPLE_PERIOD = 1.0
K_MIN = 0.25
BASE_W, BASE_H = 400.0, 378.0
DONATE_URL = "https://paypal.me/NicolasDEROUSSEAUX"
DONATE_LABEL = "Buy me a coffee"
APP_VERSION = "1.0.9"
AUTO_TASK = "OpenPerf"
GITHUB_REPO = "Verolelb/OpenPerf"
UPDATE_API = "https://api.github.com/repos/%s/releases/latest" % GITHUB_REPO


# --------------------------------------------------------------- language ---
LANGIDS = {
    0x04: "zh",  # Chinese
    0x07: "de",  # German
    0x0A: "es",  # Spanish
    0x0C: "fr",  # French
    0x10: "it",  # Italian
    0x11: "ja",  # Japanese
    0x13: "nl",  # Dutch
    0x15: "pl",  # Polish
    0x16: "pt",  # Portuguese
    0x19: "ru",  # Russian
}
DEC_COMMA = {"fr", "de", "es", "it", "pl", "ru", "pt", "nl"}
FONT_CANDIDATES = {
    "zh": ["Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "Segoe UI"],
    "ja": ["Yu Gothic UI", "Meiryo UI", "MS UI Gothic", "Segoe UI"],
}
# Native names shown in the language selector, in this order.
LANG_NAMES = {
    "fr": "Fran\u00e7ais",
    "en": "English",
    "de": "Deutsch",
    "es": "Espa\u00f1ol",
    "it": "Italiano",
    "pl": "Polski",
    "ru": "\u0420\u0443\u0441\u0441\u043a\u0438\u0439",
    "zh": "\u4e2d\u6587",
    "pt": "Portugu\u00eas",
    "nl": "Nederlands",
    "ja": "\u65e5\u672c\u8a9e",
}


def detect_lang():
    """Language of the Windows display language; English if not supported."""
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return LANGIDS.get(langid & 0x3FF, "en")
    except Exception:
        pass
    return "en"


def resolve_font_family():
    for fam in FONT_CANDIDATES.get(LANG, ["Segoe UI"]):
        try:
            if fam in tkfont.families():
                return fam
        except Exception:
            pass
    return "Segoe UI"


STRINGS = {
    "fr": {
        "cpu": "PROCESSEUR",
        "gpu": "CARTE GRAPHIQUE",
        "gpu_short": "GPU",
        "ram": "MÉMOIRE",
        "net": "RÉSEAU",
        "disks": "DISQUES",
        "read": "lecture",
        "write": "écriture",
        "gpu_ded": "GPU dédiée",
        "gpu_shared": "GPU partagée",
        "no_gpu": "Aucun GPU NVIDIA détecté",
        "no_disk": "Aucun disque détecté",
        "hint": "Temp. CPU : relancer en administrateur",
        "hint_short": "Temp. CPU : admin requis",
        "ram_sub": "{0} / {1} Go utilisés",
        "disk_info": "{pct} % · {free} libres",
        "pin": "Au premier plan",
        "autostart": "Démarrer avec Windows",
        "go": "Go",
        "units": ("o", "Ko", "Mo", "Go", "To"),
        "tray_toggle": "Afficher / masquer la fenêtre",
        "tray_quit": "Quitter",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Mise à jour %s…",
        "upd_ready": "Mise à jour %s, redémarrage…",
    },
    "en": {
        "cpu": "CPU",
        "gpu": "GRAPHICS CARD",
        "gpu_short": "GPU",
        "ram": "MEMORY",
        "net": "NETWORK",
        "disks": "DISKS",
        "read": "read",
        "write": "write",
        "gpu_ded": "Dedicated GPU",
        "gpu_shared": "Shared GPU",
        "no_gpu": "No NVIDIA GPU detected",
        "no_disk": "No disk detected",
        "hint": "CPU temp: run as administrator",
        "hint_short": "CPU temp: admin required",
        "ram_sub": "{0} / {1} GB used",
        "disk_info": "{pct}% · {free} free",
        "pin": "Always on top",
        "autostart": "Start with Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Show / hide window",
        "tray_quit": "Quit",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Updating to %s…",
        "upd_ready": "Update %s, restarting…",
    },
    "de": {
        "cpu": "PROZESSOR",
        "gpu": "GRAFIKKARTE",
        "gpu_short": "GPU",
        "ram": "ARBEITSSPEICHER",
        "net": "NETZWERK",
        "disks": "LAUFWERKE",
        "read": "Lesen",
        "write": "Schreiben",
        "gpu_ded": "GPU dediziert",
        "gpu_shared": "GPU geteilt",
        "no_gpu": "Keine NVIDIA-GPU gefunden",
        "no_disk": "Kein Laufwerk gefunden",
        "hint": "CPU-Temp.: als Administrator starten",
        "hint_short": "CPU-Temp.: Admin nötig",
        "ram_sub": "{0} / {1} GB verwendet",
        "disk_info": "{pct} % · {free} frei",
        "pin": "Immer im Vordergrund",
        "autostart": "Mit Windows starten",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Fenster anzeigen / ausblenden",
        "tray_quit": "Beenden",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Update auf %s…",
        "upd_ready": "Update %s, Neustart…",
    },
    "es": {
        "cpu": "PROCESADOR",
        "gpu": "TARJETA GRÁFICA",
        "gpu_short": "GPU",
        "ram": "MEMORIA",
        "net": "RED",
        "disks": "DISCOS",
        "read": "lectura",
        "write": "escritura",
        "gpu_ded": "GPU dedicada",
        "gpu_shared": "GPU compartida",
        "no_gpu": "No se detectó ninguna GPU NVIDIA",
        "no_disk": "No se detectó ningún disco",
        "hint": "Temp. CPU: ejecutar como administrador",
        "hint_short": "Temp. CPU: requiere admin",
        "ram_sub": "{0} / {1} GB usados",
        "disk_info": "{pct} % · {free} libres",
        "pin": "Siempre visible",
        "autostart": "Iniciar con Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Mostrar / ocultar ventana",
        "tray_quit": "Salir",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Actualizando a %s…",
        "upd_ready": "Actualización %s, reiniciando…",
    },
    "it": {
        "cpu": "PROCESSORE",
        "gpu": "SCHEDA GRAFICA",
        "gpu_short": "GPU",
        "ram": "MEMORIA",
        "net": "RETE",
        "disks": "DISCHI",
        "read": "lettura",
        "write": "scrittura",
        "gpu_ded": "GPU dedicata",
        "gpu_shared": "GPU condivisa",
        "no_gpu": "Nessuna GPU NVIDIA rilevata",
        "no_disk": "Nessun disco rilevato",
        "hint": "Temp. CPU: esegui come amministratore",
        "hint_short": "Temp. CPU: serve admin",
        "ram_sub": "{0} / {1} GB usati",
        "disk_info": "{pct} % · {free} liberi",
        "pin": "Sempre in primo piano",
        "autostart": "Avvia con Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Mostra / nascondi finestra",
        "tray_quit": "Esci",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Aggiornamento a %s…",
        "upd_ready": "Aggiornamento %s, riavvio…",
    },
    "pl": {
        "cpu": "PROCESOR",
        "gpu": "KARTA GRAFICZNA",
        "gpu_short": "GPU",
        "ram": "PAMIĘĆ",
        "net": "SIEĆ",
        "disks": "DYSKI",
        "read": "odczyt",
        "write": "zapis",
        "gpu_ded": "GPU dedykowana",
        "gpu_shared": "GPU współdzielona",
        "no_gpu": "Nie znaleziono karty NVIDIA",
        "no_disk": "Nie znaleziono dysku",
        "hint": "Temp. CPU: uruchom jako administrator",
        "hint_short": "Temp. CPU: wymaga admina",
        "ram_sub": "{0} / {1} GB użyte",
        "disk_info": "{pct}% · {free} wolne",
        "pin": "Zawsze na wierzchu",
        "autostart": "Uruchom z Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Pokaż / ukryj okno",
        "tray_quit": "Zakończ",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Aktualizacja do %s…",
        "upd_ready": "Aktualizacja %s, restart…",
    },
    "ru": {
        "cpu": "ПРОЦЕССОР",
        "gpu": "ВИДЕОКАРТА",
        "gpu_short": "GPU",
        "ram": "ПАМЯТЬ",
        "net": "СЕТЬ",
        "disks": "ДИСКИ",
        "read": "чтение",
        "write": "запись",
        "gpu_ded": "Выделенная GPU",
        "gpu_shared": "Общая GPU",
        "no_gpu": "Видеокарта NVIDIA не найдена",
        "no_disk": "Диск не найден",
        "hint": "Темп. CPU: запустите от администратора",
        "hint_short": "Темп. CPU: нужен админ",
        "ram_sub": "{0} / {1} ГБ занято",
        "disk_info": "{pct} % · свободно {free}",
        "pin": "Поверх всех окон",
        "autostart": "Запуск с Windows",
        "go": "ГБ",
        "units": ("Б", "КБ", "МБ", "ГБ", "ТБ"),
        "tray_toggle": "Показать / скрыть окно",
        "tray_quit": "Выход",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Обновление до %s…",
        "upd_ready": "Обновление %s, перезапуск…",
    },
    "zh": {
        "cpu": "处理器",
        "gpu": "显卡",
        "gpu_short": "GPU",
        "ram": "内存",
        "net": "网络",
        "disks": "磁盘",
        "read": "读",
        "write": "写",
        "gpu_ded": "专用 GPU",
        "gpu_shared": "共享 GPU",
        "no_gpu": "未检测到 NVIDIA 显卡",
        "no_disk": "未检测到磁盘",
        "hint": "CPU 温度：请以管理员身份运行",
        "hint_short": "CPU 温度：需要管理员",
        "ram_sub": "已用 {0} / {1} GB",
        "disk_info": "{pct}% · 可用 {free}",
        "pin": "窗口置顶",
        "autostart": "随 Windows 启动",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "显示 / 隐藏窗口",
        "tray_quit": "退出",
        "tray_tip": "OpenPerf %s",
        "upd_download": "正在更新到 %s…",
        "upd_ready": "已更新 %s，正在重启…",
    },
    "pt": {
        "cpu": "PROCESSADOR",
        "gpu": "PLACA DE VÍDEO",
        "gpu_short": "GPU",
        "ram": "MEMÓRIA",
        "net": "REDE",
        "disks": "DISCOS",
        "read": "leitura",
        "write": "gravação",
        "gpu_ded": "GPU dedicada",
        "gpu_shared": "GPU compartilhada",
        "no_gpu": "Nenhuma GPU NVIDIA detectada",
        "no_disk": "Nenhum disco detectado",
        "hint": "Temp. da CPU: executar como administrador",
        "hint_short": "Temp. CPU: requer admin",
        "ram_sub": "{0} / {1} GB usados",
        "disk_info": "{pct}% · {free} livres",
        "pin": "Sempre visível",
        "autostart": "Iniciar com o Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Mostrar / ocultar janela",
        "tray_quit": "Sair",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Atualizando para %s…",
        "upd_ready": "Atualização %s, reiniciando…",
    },
    "nl": {
        "cpu": "PROCESSOR",
        "gpu": "GRAFISCHE KAART",
        "gpu_short": "GPU",
        "ram": "GEHEUGEN",
        "net": "NETWERK",
        "disks": "SCHIJVEN",
        "read": "lezen",
        "write": "schrijven",
        "gpu_ded": "Toegewezen GPU",
        "gpu_shared": "Gedeelde GPU",
        "no_gpu": "Geen NVIDIA-GPU gevonden",
        "no_disk": "Geen schijf gevonden",
        "hint": "CPU-temp.: als administrator uitvoeren",
        "hint_short": "CPU-temp.: admin nodig",
        "ram_sub": "{0} / {1} GB gebruikt",
        "disk_info": "{pct}% · {free} vrij",
        "pin": "Altijd op voorgrond",
        "autostart": "Starten met Windows",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "Venster tonen / verbergen",
        "tray_quit": "Afsluiten",
        "tray_tip": "OpenPerf %s",
        "upd_download": "Bijwerken naar %s…",
        "upd_ready": "Update %s, opnieuw starten…",
    },
    "ja": {
        "cpu": "CPU",
        "gpu": "グラフィックカード",
        "gpu_short": "GPU",
        "ram": "メモリ",
        "net": "ネットワーク",
        "disks": "ディスク",
        "read": "読み取り",
        "write": "書き込み",
        "gpu_ded": "専用 GPU",
        "gpu_shared": "共有 GPU",
        "no_gpu": "NVIDIA GPU が見つかりません",
        "no_disk": "ディスクが見つかりません",
        "hint": "CPU 温度: 管理者として実行してください",
        "hint_short": "CPU 温度: 管理者が必要",
        "ram_sub": "{0} / {1} GB 使用中",
        "disk_info": "{pct}% · {free} 空き",
        "pin": "最前面に表示",
        "autostart": "Windows と共に起動",
        "go": "GB",
        "units": ("B", "KB", "MB", "GB", "TB"),
        "tray_toggle": "ウィンドウを表示 / 非表示",
        "tray_quit": "終了",
        "tray_tip": "OpenPerf %s",
        "upd_download": "%s に更新中…",
        "upd_ready": "更新 %s、再起動中…",
    },
}

LANG = detect_lang()
T = STRINGS[LANG]
DEC_SEP = "," if LANG in DEC_COMMA else "."
UNITS = T["units"]
U_GO = T["go"]


def blend(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def num(s):
    """Use the decimal separator of the interface language."""
    return s.replace(".", DEC_SEP)


def fmt_size(nbytes):
    n = float(nbytes)
    for unit in UNITS:
        if abs(n) < 1024 or unit == UNITS[-1]:
            if unit == UNITS[0]:
                return "%d %s" % (int(round(n)), unit)
            return num("%.1f %s" % (n, unit))
        n /= 1024.0
    return "0 " + UNITS[0]


def fmt_rate(bps):
    return fmt_size(bps) + "/s"


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def hide_own_console():
    """Hide the console window if this process owns it (pythonw with console)."""
    try:
        k32 = ctypes.windll.kernel32
        hwnd = k32.GetConsoleWindow()
        if not hwnd:
            return
        buf = (ctypes.c_uint * 4)()
        n = k32.GetConsoleProcessList(buf, 4)
        if n == 1:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


def temp_color(t, warn, hot):
    if t is None:
        return DIM
    if t >= hot:
        return HOT
    if t >= warn:
        return WARN
    return OK


# ---------------------------------------------------------- data sources ---
class GpuReader:
    """Reads NVIDIA GPU stats with nvidia-smi (no admin needed)."""

    QUERY = "name,utilization.gpu,memory.used,memory.total,temperature.gpu"

    def __init__(self):
        self.exe = shutil.which("nvidia-smi")
        if not self.exe:
            for p in (r"C:\Windows\System32\nvidia-smi.exe",
                      r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
                if os.path.exists(p):
                    self.exe = p
                    break

    def read(self):
        if not self.exe:
            return None
        try:
            out = subprocess.run(
                [self.exe, "--query-gpu=" + self.QUERY, "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=3,
                creationflags=0x08000000,
            )
            lines = out.stdout.strip().splitlines()
            if not lines:
                return None
            parts = [p.strip() for p in lines[0].split(",")]
            vals = [float(p.replace(",", ".")) for p in parts[1:5]]
            return {
                "name": parts[0],
                "util": max(0.0, min(100.0, vals[0])),
                "mem_used": vals[1],
                "mem_total": vals[2],
                "temp": vals[3],
                "shared": None,
            }
        except Exception:
            return None


class GpuMemoryReader:
    """Reads shared GPU memory usage from Windows performance counters."""

    def __init__(self):
        self.ok = False
        self.pdh = None
        self.q = None
        self.h_shared = None
        self.h_ded = None
        try:
            import win32pdh
            self.pdh = win32pdh
            q = win32pdh.OpenQuery()
            self.h_shared = win32pdh.AddCounter(q, r"\GPU Adapter Memory(*)\Shared Usage")
            self.h_ded = win32pdh.AddCounter(q, r"\GPU Adapter Memory(*)\Dedicated Usage")
            win32pdh.CollectQueryData(q)
            self.q = q
            self.ok = True
        except Exception:
            self.ok = False

    @staticmethod
    def _as_dict(res):
        if isinstance(res, dict):
            return res
        if isinstance(res, tuple) and len(res) == 2:
            out = {}
            try:
                for item in res[1]:
                    out[item[0]] = item[1]
            except Exception:
                pass
            return out
        return {}

    def read_shared(self):
        if not self.ok:
            return None
        try:
            self.pdh.CollectQueryData(self.q)
            fmt = self.pdh.PDH_FMT_LARGE
            shared = self._as_dict(self.pdh.GetFormattedCounterArray(self.h_shared, fmt))
            ded = self._as_dict(self.pdh.GetFormattedCounterArray(self.h_ded, fmt))
            if not shared:
                return None
            # The main GPU is the adapter with the largest dedicated memory.
            key = max(shared.keys(), key=lambda k: ded.get(k, 0))
            return float(shared[key])
        except Exception:
            return None


class LhmReader:
    """Reads CPU temperature through LibreHardwareMonitorLib (needs admin)."""

    PRIMARY = ("Core (Tctl/Tdie)", "CPU Package", "Core (Tctl)", "Package",
               "CPU Die (average)")

    def __init__(self):
        self.ok = False
        self.computer = None
        self._hw_type = None
        self._sensor_type = None
        self.name = None
        try:
            root_dir = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
            base = os.path.join(root_dir, "lib", "lhm")
            if not os.path.isdir(base):
                return
            if base not in sys.path:
                sys.path.insert(0, base)
            import clr
            clr.AddReference("LibreHardwareMonitorLib")
            from LibreHardwareMonitor.Hardware import Computer, HardwareType, SensorType
            self._hw_type = HardwareType
            self._sensor_type = SensorType
            comp = Computer()
            comp.IsCpuEnabled = True
            comp.Open()
            self.computer = comp
            self.ok = True
            for h in comp.Hardware:
                if h.HardwareType == HardwareType.Cpu:
                    h.Update()
                    self.name = h.Name
        except Exception:
            self.ok = False

    def read_cpu_temp(self):
        if not self.ok:
            return None
        try:
            found = {}
            for h in self.computer.Hardware:
                if h.HardwareType != self._hw_type.Cpu:
                    continue
                h.Update()
                for s in h.Sensors:
                    if s.SensorType == self._sensor_type.Temperature and s.Value is not None:
                        found[s.Name] = float(s.Value)
            for key in self.PRIMARY:
                v = found.get(key)
                if v and v > 0:
                    return v
        except Exception:
            return None
        return None


def registry_cpu_name():
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                           r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        return "CPU"


def read_drives():
    drives = []
    try:
        parts = psutil.disk_partitions(all=False)
    except Exception:
        return drives
    for p in parts:
        if "cdrom" in p.opts or not p.fstype:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except Exception:
            continue
        letter = p.device.rstrip("\\/")
        if len(letter) == 2 and letter[1] == ":":
            letter = letter[0] + ":"
        drives.append({
            "letter": letter,
            "used": u.used,
            "total": u.total,
            "free": u.free,
            "percent": u.percent,
        })
    drives.sort(key=lambda d: d["letter"])
    return drives


# -------------------------------------------------------------- collector ---
class Collector(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self._snap = None
        self._stop = threading.Event()
        self.version = 0
        self.admin = is_admin()
        self.hist = {
            "cpu": deque([0.0] * HIST_N, maxlen=HIST_N),
            "gpu": deque([0.0] * HIST_N, maxlen=HIST_N),
            "ram": deque([0.0] * HIST_N, maxlen=HIST_N),
            "net": deque([0.0] * HIST_N, maxlen=HIST_N),
            "vram": deque([0.0] * HIST_N, maxlen=HIST_N),
            "gsh": deque([0.0] * HIST_N, maxlen=HIST_N),
        }

    def stop(self):
        self._stop.set()

    def snapshot(self):
        with self.lock:
            return self._snap

    def _publish(self, snap):
        with self.lock:
            self._snap = snap
            self.version += 1

    def run(self):
        psutil.cpu_percent(interval=None)
        lhm = LhmReader()
        gpu_reader = GpuReader()
        gpu_mem = GpuMemoryReader()
        cpu_name = lhm.name or registry_cpu_name()
        cores = psutil.cpu_count(logical=False) or 0
        threads = psutil.cpu_count(logical=True) or 0

        try:
            last_net = psutil.net_io_counters()
        except Exception:
            last_net = None
        try:
            last_io = psutil.disk_io_counters()
        except Exception:
            last_io = None
        last_t = time.perf_counter()
        self._stop.wait(0.25)

        while not self._stop.is_set():
            t_start = time.perf_counter()

            cpu_pct = psutil.cpu_percent(interval=None)
            try:
                fr = psutil.cpu_freq()
                freq = fr.current / 1000.0 if fr and fr.current else None
            except Exception:
                freq = None
            cpu_temp = lhm.read_cpu_temp()
            gpu = gpu_reader.read()
            shared = gpu_mem.read_shared()
            vm = psutil.virtual_memory()
            shared_total = vm.total * 0.75
            if gpu is not None:
                gpu["shared"] = shared
                gpu["shared_total"] = shared_total

            now = time.perf_counter()
            dt = max(1e-3, now - last_t)
            last_t = now

            down = up = 0.0
            try:
                net = psutil.net_io_counters()
                if last_net is not None:
                    down = max(0.0, (net.bytes_recv - last_net.bytes_recv) / dt)
                    up = max(0.0, (net.bytes_sent - last_net.bytes_sent) / dt)
                last_net = net
            except Exception:
                pass

            rd = wr = 0.0
            try:
                io = psutil.disk_io_counters()
                if io is not None and last_io is not None:
                    rd = max(0.0, (io.read_bytes - last_io.read_bytes) / dt)
                    wr = max(0.0, (io.write_bytes - last_io.write_bytes) / dt)
                last_io = io
            except Exception:
                pass

            drives = read_drives()

            self.hist["cpu"].append(max(0.0, min(1.0, cpu_pct / 100.0)))
            self.hist["gpu"].append(max(0.0, min(1.0, (gpu["util"] if gpu else 0.0) / 100.0)))
            self.hist["ram"].append(max(0.0, min(1.0, vm.percent / 100.0)))
            self.hist["net"].append(down + up)
            vram_frac = 0.0
            gsh_frac = 0.0
            if gpu is not None:
                if gpu["mem_total"]:
                    vram_frac = gpu["mem_used"] / gpu["mem_total"]
                if shared is not None and shared_total > 0:
                    gsh_frac = shared / shared_total
            self.hist["vram"].append(max(0.0, min(1.0, vram_frac)))
            self.hist["gsh"].append(max(0.0, min(1.0, gsh_frac)))

            snap = {
                "time": time.strftime("%H:%M:%S"),
                "admin": self.admin,
                "cpu": {
                    "percent": cpu_pct,
                    "freq": freq,
                    "temp": cpu_temp,
                    "name": cpu_name,
                    "cores": cores,
                    "threads": threads,
                },
                "gpu": gpu,
                "ram": {"percent": vm.percent, "used": vm.used, "total": vm.total},
                "net": {"down": down, "up": up},
                "disk": {"drives": drives, "read": rd, "write": wr},
                "hist": {k: list(v) for k, v in self.hist.items()},
            }
            self._publish(snap)

            elapsed = time.perf_counter() - t_start
            self._stop.wait(max(0.05, SAMPLE_PERIOD - elapsed))


# -------------------------------------------------------------------- app ---
def load_config():
    try:
        path = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                            "OpenPerf", "config.json")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "OpenPerf")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "config.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)
    except Exception:
        pass


def quit_flag_path():
    """File written by the installer to ask a running copy to close silently."""
    return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                        "OpenPerf", "quit.flag")


def autostart_command():
    if getattr(sys, "frozen", False):
        return '"%s"' % os.path.abspath(sys.executable)
    return '"%s" "%s"' % (sys.executable, os.path.abspath(__file__))


def _schtasks(args):
    try:
        r = subprocess.run(["schtasks"] + args, capture_output=True,
                           creationflags=0x08000000, timeout=15)
        return r.returncode == 0
    except Exception:
        return False


def is_autostart_enabled():
    """True when the logon task OpenPerf exists."""
    return _schtasks(["/query", "/tn", AUTO_TASK])


def set_autostart(enabled):
    """Add or remove a Windows logon task.

    A task with highest privileges starts OpenPerf silently at logon, without
    the administrator prompt that a Run key entry would show. The app itself
    runs as administrator, so it can create the task.
    """
    if enabled:
        return _schtasks(["/create", "/tn", AUTO_TASK, "/tr", autostart_command(),
                          "/sc", "onlogon", "/rl", "HIGHEST", "/f"])
    return _schtasks(["/delete", "/tn", AUTO_TASK, "/f"])


def clear_stale_quit_flag():
    try:
        p = quit_flag_path()
        if os.path.exists(p) and time.time() - os.path.getmtime(p) > 5:
            os.remove(p)
    except Exception:
        pass


def apply_dark_titlebar(root):
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def make_icon(root):
    try:
        img = tk.PhotoImage(width=32, height=32)
        img.put(BG, to=(0, 0, 32, 32))
        for y in range(32):
            for x in range(32):
                cx = min(max(x, 4), 27)
                cy = min(max(y, 4), 27)
                if (x - cx) ** 2 + (y - cy) ** 2 > 16:
                    img.transparency_set(x, y, True)
        bars = ((8, 18, 22, ACCENT_CPU), (14, 10, 22, ACCENT_GPU), (20, 14, 22, ACCENT_RAM))
        for bx, top, bottom, col in bars:
            img.put(col, to=(bx, top, bx + 4, bottom))
        root.iconphoto(True, img)
        return img
    except Exception:
        return None


def tray_image(size=64):
    """Tray / window icon as a PIL image."""
    from PIL import Image, ImageDraw
    s = size
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.22), fill=BG)
    bars = ((0.22, 0.42, 0.78, (88, 166, 255)),
            (0.44, 0.24, 0.78, (188, 140, 255)),
            (0.66, 0.34, 0.78, (61, 220, 151)))
    bw = int(s * 0.13)
    for xf, tf, bf, col in bars:
        x = int(s * xf)
        d.rounded_rectangle((x, int(s * tf), x + bw, int(s * bf)),
                            radius=int(bw * 0.3), fill=col)
    return im


def version_tuple(v):
    parts = []
    for p in v.strip().lstrip("vV").split("."):
        try:
            parts.append(int("".join(ch for ch in p if ch.isdigit()) or "0"))
        except Exception:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


# font name -> ((normal size, weight), (compact size, weight))
FONT_SIZES = {
    "title": ((8, "bold"), (7, "bold")),
    "big": ((25, "bold"), (18, "bold")),
    "med": ((19, "bold"), (14, "bold")),
    "sub": ((9, "normal"), (8, "normal")),
    "small": ((8, "normal"), (7, "normal")),
    "chip": ((9, "bold"), (8, "bold")),
    "logo": ((12, "bold"), (10, "bold")),
    "drive": ((9, "bold"), (8, "bold")),
}


class App:
    def __init__(self, root, collector, topmost=False, disk_frac=1.0):
        self.root = root
        self.collector = collector
        self.topmost = bool(topmost)
        try:
            self.disk_frac = max(0.0, min(1.0, float(disk_frac)))
        except Exception:
            self.disk_frac = 1.0
        self.s = 1.0
        self.k = 1.0
        self._min_size = None
        self._font_state = None
        self.compact = None
        self._last_ver = -1
        self._resize_anchor = None
        self._draw_job = None
        self._link_rect = None
        self._link_hover = False
        self._pin_rect = None
        self._pin_hover = False
        self._lang_rect = None
        self._lang_hover = False
        self._lang_menu = None
        self._auto_rect = None
        self._auto_hover = False
        self.autostart = is_autostart_enabled()
        self._split_rect = None
        self._split_ctx = None
        self._split_hover = False
        self._split_drag = False
        self.tray = None
        self.tray_queue = queue.Queue()
        self._update_status = None

        self.fonts = {}
        family = resolve_font_family()
        for name, ((sz, wt), _) in FONT_SIZES.items():
            self.fonts[name] = tkfont.Font(family=family, size=sz, weight=wt)
        self.f_title = self.fonts["title"]
        self.f_big = self.fonts["big"]
        self.f_med = self.fonts["med"]
        self.f_sub = self.fonts["sub"]
        self.f_small = self.fonts["small"]
        self.f_chip = self.fonts["chip"]
        self.f_logo = self.fonts["logo"]
        self.f_drive = self.fonts["drive"]
        self.icon = make_icon(root)
        self._update_metrics()

        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self._start_tray()
        self.root.after(120, self._tick)

    # -- tray icon and status queue
    def _start_tray(self):
        try:
            import pystray
            menu = pystray.Menu(
                pystray.MenuItem(T["tray_toggle"], lambda: self.tray_queue.put("toggle"),
                                 default=True),
                pystray.MenuItem(T["tray_quit"], lambda: self.tray_queue.put("quit")),
            )
            self.tray = pystray.Icon("OpenPerf", tray_image(64),
                                     T["tray_tip"] % APP_VERSION, menu)
            threading.Thread(target=self.tray.run, daemon=True).start()
        except Exception as e:
            self.tray = None
            try:
                d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "OpenPerf")
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, "error.log"), "a", encoding="utf-8") as f:
                    f.write("%s tray error: %r\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), e))
            except Exception:
                pass

    def _show_window(self):
        try:
            self.root.deiconify()
            self.root.lift()
        except Exception:
            pass

    def _toggle_window(self):
        try:
            if self.root.state() in ("withdrawn", "iconic"):
                self._show_window()
            else:
                self.root.withdraw()
        except Exception:
            pass

    # -- scheduling
    def _on_resize(self, _e=None):
        if self._draw_job is None:
            self._draw_job = self.root.after(30, self._do_draw)

    def _do_draw(self):
        self._draw_job = None
        self.draw()

    def _tick(self):
        try:
            if os.path.exists(quit_flag_path()):
                # Installer asks us to close quietly before replacing the exe.
                self.on_close()
                return
        except Exception:
            pass
        while True:
            try:
                act = self.tray_queue.get_nowait()
            except queue.Empty:
                break
            if act == "toggle":
                self._toggle_window()
            elif act == "quit":
                self.on_close()
                return
            elif isinstance(act, tuple) and act[0] == "status":
                self._update_status = act[1]
                self.draw()
            elif isinstance(act, tuple) and act[0] == "restart":
                self._update_status = act[1]
                self.draw()
                self._launch_updater(act[2])
                self.root.after(400, self.on_close)
                return
        snap = self.collector.snapshot()
        ver = self.collector.version
        if snap is not None and ver != self._last_ver:
            self._last_ver = ver
            self.draw()
        self.root.after(120, self._tick)

    # -- automatic updates
    def _start_update_check(self):
        if not getattr(sys, "frozen", False):
            return
        try:
            threading.Thread(target=self._update_worker, daemon=True).start()
        except Exception:
            pass

    def _update_worker(self):
        try:
            time.sleep(3)
            import requests
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "OpenPerf"}
            r = requests.get(UPDATE_API, timeout=7, headers=headers)
            if r.status_code != 200:
                return
            data = r.json()
            tag = (data.get("tag_name") or "").lstrip("vV")
            if not tag or version_tuple(tag) <= version_tuple(APP_VERSION):
                return
            assets = data.get("assets") or []
            url = None
            for a in assets:
                n = (a.get("name") or "").lower()
                if n.endswith(".exe") and "portable" in n:
                    url = a.get("browser_download_url")
                    break
            if not url:
                for a in assets:
                    if (a.get("name") or "").lower().endswith(".exe"):
                        url = a.get("browser_download_url")
                        break
            if not url:
                return
            self.tray_queue.put(("status", T["upd_download"] % tag))
            new_path = os.path.join(tempfile.gettempdir(), "OpenPerf-update-%s.exe" % tag)
            with requests.get(url, stream=True, timeout=60, headers=headers) as rr:
                rr.raise_for_status()
                with open(new_path, "wb") as f:
                    for chunk in rr.iter_content(65536):
                        if chunk:
                            f.write(chunk)
            if os.path.getsize(new_path) < 1024 * 1024:
                return
            cur = os.path.abspath(sys.executable)
            bat = os.path.join(tempfile.gettempdir(), "openperf_update.bat")
            lines = [
                "@echo off",
                "ping -n 3 127.0.0.1 >nul",
                ":wait",
                'move /Y "%s" "%s.old" >nul 2>&1' % (cur, cur),
                "if errorlevel 1 (",
                "  ping -n 2 127.0.0.1 >nul",
                "  goto wait",
                ")",
                'move /Y "%s" "%s" >nul 2>&1' % (new_path, cur),
                'start "" "%s"' % cur,
                'del "%s.old" >nul 2>&1' % cur,
                'del "%~f0" >nul 2>&1',
            ]
            with open(bat, "w", encoding="mbcs", errors="replace") as f:
                f.write("\r\n".join(lines) + "\r\n")
            self.tray_queue.put(("restart", (bat, T["upd_ready"] % tag)))
        except Exception:
            pass

    def _launch_updater(self, bat):
        try:
            subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def on_window_close(self):
        # Closing the window hides it to the tray; OpenPerf keeps running.
        if self.tray is not None:
            try:
                self.root.withdraw()
                return
            except Exception:
                pass
        self.on_close()

    def on_close(self):
        try:
            self.root.withdraw()
        except Exception:
            pass
        cfg = load_config()
        try:
            geo = self.root.geometry()
            cfg["size"] = geo.split("+")[0]
        except Exception:
            pass
        cfg["topmost"] = self.topmost
        cfg["disk_frac"] = round(self.disk_frac, 4)
        save_config(cfg)
        self.collector.stop()
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # -- clickable areas
    def _in_rect(self, rect, x, y):
        return bool(rect) and rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]

    def _grip_size(self):
        return max(18, self.S(26))

    def _grip_hit(self, x, y):
        g = self._grip_size()
        return (x >= self.canvas.winfo_width() - g and
                y >= self.canvas.winfo_height() - g)

    def _on_motion(self, e):
        over_grip = self._grip_hit(e.x, e.y)
        over_split = self._in_rect(self._split_rect, e.x, e.y) and not self._split_drag
        over_link = self._in_rect(self._link_rect, e.x, e.y)
        over_pin = self._in_rect(self._pin_rect, e.x, e.y)
        over_lang = self._in_rect(self._lang_rect, e.x, e.y)
        over_auto = self._in_rect(self._auto_rect, e.x, e.y)
        if over_grip:
            cur = "size_nw_se"
        elif over_split or self._split_drag:
            cur = "sb_v_double_arrow"
        elif over_link or over_pin or over_lang or over_auto:
            cur = "hand2"
        else:
            cur = ""
        if self.canvas.cget("cursor") != cur:
            self.canvas.configure(cursor=cur)
        if (over_link != self._link_hover or over_pin != self._pin_hover or
                over_lang != self._lang_hover or over_auto != self._auto_hover or
                (over_split and not self._split_hover)):
            self._link_hover = over_link
            self._pin_hover = over_pin
            self._lang_hover = over_lang
            self._auto_hover = over_auto
            self._split_hover = over_split
            self.draw()

    def _on_press(self, e):
        if self._grip_hit(e.x, e.y):
            self._resize_anchor = (e.x_root, e.y_root,
                                   self.root.winfo_width(), self.root.winfo_height())
        elif self._in_rect(self._split_rect, e.x, e.y):
            self._split_drag = True
            self._split_hover = True
            self.draw()
        elif self._in_rect(self._link_rect, e.x, e.y):
            try:
                webbrowser.open(DONATE_URL)
            except Exception:
                pass
        elif self._in_rect(self._pin_rect, e.x, e.y):
            self.toggle_pin()
        elif self._in_rect(self._lang_rect, e.x, e.y):
            self.open_lang_menu()
        elif self._in_rect(self._auto_rect, e.x, e.y):
            self.toggle_autostart()

    def toggle_autostart(self):
        want = not self.autostart
        if set_autostart(want):
            self.autostart = want
            self.draw()

    def open_lang_menu(self):
        if not self._lang_rect:
            return
        try:
            menu = tk.Menu(self.root, tearoff=0)
            for code in LANG_NAMES:
                mark = "\u2713  " if code == LANG else "\u2003"
                menu.add_command(label=mark + LANG_NAMES[code],
                                 command=lambda c=code: self.change_lang(c))
            rx1, _ry1, _rx2, ry2 = self._lang_rect
            # Canvas coordinates -> screen coordinates, so the menu opens
            # just under the language button.
            sx = self.canvas.winfo_rootx() + int(rx1)
            sy = self.canvas.winfo_rooty() + int(ry2) + 2
            self._lang_menu = menu
            menu.tk_popup(sx, sy)
        except Exception:
            pass

    def change_lang(self, lang):
        if lang == LANG or lang not in STRINGS:
            return
        set_lang(lang)
        family = resolve_font_family()
        for f in self.fonts.values():
            try:
                f.configure(family=family)
            except Exception:
                pass
        self._update_metrics()
        cfg = load_config()
        cfg["lang"] = lang
        save_config(cfg)
        self._restart_tray()
        self.draw()

    def _restart_tray(self):
        old = self.tray
        self.tray = None
        if old is not None:
            try:
                old.stop()
            except Exception:
                pass
        self._start_tray()

    def toggle_pin(self):
        self.topmost = not self.topmost
        try:
            self.root.attributes("-topmost", self.topmost)
            if self.topmost:
                self.root.lift()
        except Exception:
            pass
        cfg = load_config()
        cfg["topmost"] = self.topmost
        save_config(cfg)
        self.draw()

    def _on_drag(self, e):
        if self._split_drag and self._split_ctx:
            top, available, disk_full_eff, gap, _min_cols = self._split_ctx
            avail = e.y - gap / 2.0 - top
            disk_h = available - avail
            self.disk_frac = max(0.0, min(1.0, disk_h / disk_full_eff))
            self.draw()
            return
        if self._resize_anchor is None:
            return
        x0, y0, w0, h0 = self._resize_anchor
        mw, mh = self.root.minsize()
        w = max(mw, w0 + (e.x_root - x0))
        h = max(mh, h0 + (e.y_root - y0))
        self.root.geometry("%dx%d" % (w, h))

    def _on_release(self, _e):
        self._resize_anchor = None
        if self._split_drag:
            self._split_drag = False
            self._split_hover = False
            cfg = load_config()
            cfg["disk_frac"] = round(self.disk_frac, 4)
            save_config(cfg)
            self.draw()

    # -- drawing helpers
    def S(self, v):
        if v <= 0:
            return 0
        return max(1, int(round(v * self.s * self.k)))

    def _rr(self, x1, y1, x2, y2, r, **kw):
        r = max(0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _card(self, x, y, w, h):
        self._rr(x, y, x + w, y + h, self.S(14), fill=CARD, outline=CARD_BORDER, width=1)

    def _fit(self, font, text, maxw):
        if font.measure(text) <= maxw:
            return text
        t = text
        while len(t) > 1 and font.measure(t + "…") > maxw:
            t = t[:-1]
        return t + "…"

    def _spark(self, hist, x, y, w, h, color, fill):
        c = self.canvas
        if w < 8 or h < 6:
            return
        for f in (0.25, 0.5, 0.75):
            gy = y + h * f
            c.create_line(x, gy, x + w, gy, fill=GRID)
        c.create_line(x, y + h, x + w, y + h, fill=AXIS)
        n = len(hist)
        if n < 2:
            return
        pts = []
        for i, v in enumerate(hist):
            v = max(0.0, min(1.0, v))
            px = x + w * i / (n - 1)
            py = y + h - v * h
            pts.extend((px, py))
        c.create_polygon([x, y + h] + pts + [x + w, y + h], fill=fill, outline="")
        c.create_line(pts, fill=color, width=2, joinstyle="round")

    def _chip(self, xr, ytop, text, color):
        c = self.canvas
        S = self.S
        tw = self.f_chip.measure(text)
        pad = S(14) if self.compact else S(18)
        w = tw + pad
        h = S(19) if self.compact else S(22)
        x1 = xr - w
        self._rr(x1, ytop, xr, ytop + h, h / 2.0,
                 fill=blend(CARD, color, 0.15), outline=blend(CARD, color, 0.55))
        c.create_text((x1 + xr) / 2.0, ytop + h / 2.0, text=text, fill=color,
                      font=self.f_chip, anchor="center")

    def _apply_tier(self, compact, k):
        sizes = {}
        for name, (normal, small) in FONT_SIZES.items():
            pt, wt = (small if compact else normal)
            if compact:
                # pixel sized fonts so that text keeps shrinking proportionally
                sz = -max(3, int(round(pt * (96.0 / 72.0) * self.s * k)))
            else:
                sz = pt
            sizes[name] = (sz, wt)
        self.compact = compact
        if sizes != self._font_state:
            self._font_state = sizes
            for name, (sz, wt) in sizes.items():
                self.fonts[name].configure(size=sz, weight=wt)
            self._update_metrics()

    def _update_metrics(self):
        self.m_title = self.f_title.metrics("linespace")
        self.m_big = self.f_big.metrics("linespace")
        self.m_med = self.f_med.metrics("linespace")
        self.m_sub = self.f_sub.metrics("linespace")

    # Minimum heights for the compact tier, based on real text heights.
    def _card_min_compact(self):
        S = self.S
        return S(9) + self.m_title + S(3) + self.m_big + S(2) + self.m_sub + S(6)

    def _net_min_compact(self):
        S = self.S
        return S(9) + self.m_title + S(3) + self.m_med + S(3) + S(8) + S(5)

    def _disk_min_compact(self):
        S = self.S
        return S(9) + self.m_title + S(3) + S(20) + S(6)

    # -- cards
    def _metric_card(self, x, y, w, h, title, accent, big, hist, chip, sub):
        c = self.canvas
        S = self.S
        compact = self.compact
        self._card(x, y, w, h)
        tx = x + S(15 if compact else 16)
        if compact:
            title_px = S(9)
            big_px = title_px + self.m_title + S(3)
            chip_px = S(7)
            bottom_pad = S(6)
            spark_px = big_px
        else:
            title_px = S(12)
            big_px = max(S(32), title_px + self.m_title + S(6))
            chip_px = S(9)
            bottom_pad = S(11)
            spark_px = big_px + S(12)
        c.create_text(tx, y + title_px, text=title, anchor="nw", fill=MUTED,
                      font=self.f_title)
        if chip:
            self._chip(x + w - S(10 if compact else 12), y + chip_px, chip[0], chip[1])
        c.create_text(tx, y + big_px, text=big, anchor="nw", fill=TEXT, font=self.f_big)
        vw = self.f_big.measure(big)
        sx = tx + vw + S(12 if compact else 16)
        ex = x + w - S(12 if compact else 16)
        sy = y + spark_px
        sub_top = y + h - bottom_pad - self.m_sub
        sh = sub_top - sy - S(4)
        if ex - sx >= S(36) and sh >= S(6):
            self._spark(hist, sx, sy, ex - sx, sh, accent, blend(CARD, accent, 0.20))
        if sub:
            c.create_text(tx, y + h - bottom_pad,
                          text=self._fit(self.f_sub, sub, w - S(30)),
                          anchor="sw", fill=MUTED, font=self.f_sub)

    def _net_card(self, x, y, w, h, down, up, hist):
        c = self.canvas
        S = self.S
        compact = self.compact
        self._card(x, y, w, h)
        tx = x + S(15 if compact else 16)
        title_px = S(9)
        c.create_text(tx, y + title_px, text=T["net"], anchor="nw", fill=MUTED,
                      font=self.f_title)
        c.create_text(x + w - S(12 if compact else 16), y + title_px + S(1),
                      text="↑ " + fmt_rate(up), anchor="ne", fill=MUTED,
                      font=self.f_small)
        big_px = title_px + self.m_title + S(3)
        c.create_text(tx, y + big_px, text="↓ " + fmt_rate(down),
                      anchor="nw", fill=TEXT, font=self.f_med)
        sy_px = big_px + self.m_med + S(3)
        sh = max(S(4), h - S(5) - sy_px)
        vmax = max(max(hist) if hist else 0.0, 32 * 1024.0)
        norm = [v / vmax for v in hist]
        self._spark(norm, tx, y + sy_px, w - (tx - x) * 2, sh, ACCENT_NET,
                    blend(CARD, ACCENT_NET, 0.20))

    def _gpu_card(self, x, y, w, h, snap):
        c = self.canvas
        S = self.S
        compact = self.compact
        self._card(x, y, w, h)
        tx = x + S(15 if compact else 16)
        rx = x + w - S(12 if compact else 16)
        c.create_text(tx, y + S(10 if compact else 12),
                      text=T["gpu_short"] if compact else T["gpu"], anchor="nw",
                      fill=MUTED, font=self.f_title)
        gpu = snap["gpu"]
        if gpu:
            t = gpu["temp"]
            self._chip(rx, y + S(7 if compact else 9),
                       "%.0f °C" % t, temp_color(t, 70, 83))
        else:
            self._chip(rx, y + S(7 if compact else 9), "— °C", DIM)
            c.create_text(tx, y + S(44), text=T["no_gpu"],
                          anchor="nw", fill=DIM, font=self.f_sub)
            return

        if not compact:
            c.create_text(tx, y + S(12) + self.m_title + S(3), text=gpu["name"],
                          anchor="nw", fill=DIM, font=self.f_small)

        sh = gpu.get("shared")
        vram_txt = num("%.1f / %.1f %s" % (gpu["mem_used"] / 1024.0,
                                          gpu["mem_total"] / 1024.0, U_GO))
        if compact:
            vram_txt = vram_txt.replace(" / ", "/")
        if sh is not None:
            sh_txt = num("%.1f %s" % (sh / 1024 ** 3, U_GO))
        else:
            sh_txt = "—"
        blocks = [
            ("3D", "%.0f %%" % gpu["util"], snap["hist"]["gpu"]),
            (T["gpu_ded"], vram_txt, snap["hist"]["vram"]),
            (T["gpu_shared"], sh_txt, snap["hist"]["gsh"]),
        ]

        top = S(9) + self.m_title + S(3) if compact else S(44)
        label_h = self.m_sub + S(2 if compact else 3)
        gap_b = S(6 if compact else 10)
        bottom = S(8 if compact else 10)
        graph_h = max(S(8), (h - top - bottom - 3 * label_h - 2 * gap_b) // 3)
        gw = rx - tx
        by = y + top
        for label, value, hist in blocks:
            c.create_text(tx, by + label_h / 2.0, text=label, anchor="w",
                          fill=MUTED, font=self.f_sub)
            c.create_text(rx, by + label_h / 2.0, text=value, anchor="e",
                          fill=TEXT, font=self.f_sub)
            gy = by + label_h
            self._spark(hist, tx, gy, gw, graph_h, ACCENT_GPU,
                        blend(CARD, ACCENT_GPU, 0.20))
            by = gy + graph_h + gap_b

    def _disk_card(self, x, y, w, h, drives, rd, wr):
        c = self.canvas
        S = self.S
        compact = self.compact
        self._card(x, y, w, h)
        tx = x + S(15 if compact else 16)
        ty = y + S(10 if compact else 12)
        c.create_text(tx, ty, text=T["disks"], anchor="nw", fill=MUTED, font=self.f_title)
        c.create_text(x + w - S(12 if compact else 16), ty,
                      text=T["read"] + " " + fmt_rate(rd) + "  ·  " +
                           T["write"] + " " + fmt_rate(wr),
                      anchor="ne", fill=MUTED, font=self.f_small)

        if not drives:
            c.create_text(tx, y + S(30), text=T["no_disk"],
                          anchor="nw", fill=DIM, font=self.f_sub)
            return

        row_h = S(20 if compact else 26)
        top_off = (S(9) + self.m_title + S(3)) if compact else S(38)
        top = y + top_off
        max_rows = max(1, (h - top_off - S(6)) // row_h)
        shown = drives[:max_rows]

        infos = [T["disk_info"].format(pct=round(d["percent"]), free=fmt_size(d["free"]))
                 for d in shown]
        info_w = max(self.f_sub.measure(t) for t in infos)
        letter_w = max(self.f_drive.measure(d["letter"]) for d in shown)
        bx1 = tx + letter_w + S(10)
        bx2 = x + w - S(12 if compact else 16) - info_w - S(12)

        bh = S(5 if compact else 6)
        for i, d in enumerate(shown):
            cy = top + i * row_h + row_h / 2.0
            c.create_text(tx, cy, text=d["letter"], anchor="w",
                          fill=TEXT, font=self.f_drive)
            if bx2 - bx1 >= S(30):
                self._rr(bx1, cy - bh / 2.0, bx2, cy + bh / 2.0, bh / 2.0,
                         fill=TRACK, outline="")
                pct = max(0.0, min(100.0, d["percent"]))
                if pct > 0:
                    fw = max(bh, (bx2 - bx1) * pct / 100.0)
                    self._rr(bx1, cy - bh / 2.0, bx1 + fw, cy + bh / 2.0, bh / 2.0,
                             fill=ACCENT_DISK, outline="")
            c.create_text(x + w - S(12 if compact else 16), cy, text=infos[i],
                          anchor="e", fill=MUTED, font=self.f_sub)

    def _header(self, W, snap):
        c = self.canvas
        S = self.S
        compact = self.compact
        cy = S(17 if compact else 23)
        x = S(12 if compact else 16)
        bars = ((6, ACCENT_CPU), (13, ACCENT_GPU), (9, ACCENT_RAM))
        if compact:
            bars = ((5, ACCENT_CPU), (10, ACCENT_GPU), (7, ACCENT_RAM))
        for i, (bh, col) in enumerate(bars):
            bx = x + i * S(6)
            self._rr(bx, cy + S(7) - S(bh), bx + S(4), cy + S(7), S(2),
                     fill=col, outline="")
        c.create_text(x + S(26), cy, text="OpenPerf", anchor="w",
                      fill=TEXT, font=self.f_logo)

        # "always on top" toggle on the right
        label = T["pin"]
        tw = self.f_small.measure(label)
        pw = tw + S(16)
        ph = S(19)
        px2 = W - x
        px1 = px2 - pw
        py1 = cy - ph / 2.0
        if self.topmost:
            fill = blend(CARD, ACCENT_CPU, 0.24)
            outline = blend(CARD, ACCENT_CPU, 0.7)
            fg = ACCENT_CPU
        elif self._pin_hover:
            fill = CARD
            outline = blend(CARD, ACCENT_CPU, 0.6)
            fg = ACCENT_CPU
        else:
            fill = CARD
            outline = CARD_BORDER
            fg = MUTED
        self._rr(px1, py1, px2, py1 + ph, ph / 2.0, fill=fill, outline=outline)
        c.create_text((px1 + px2) / 2.0, cy, text=label, anchor="center",
                      fill=fg, font=self.f_small)
        self._pin_rect = (px1, py1, px2, py1 + ph)

        # discreet language selector, right of the logo (hidden if no room)
        clock = snap["time"]
        clock_w = self.f_sub.measure(clock)
        clock_x1 = px1 - S(10) - clock_w
        left_limit = x + S(26) + self.f_logo.measure("OpenPerf") + S(10)
        lg_x = left_limit
        lg_txt = LANG.upper()
        lg_tw = self.f_small.measure(lg_txt)
        lw = lg_tw + S(10)
        lh = S(19)
        self._lang_rect = None
        if lg_x + lw <= clock_x1 - S(8):
            ly1 = cy - lh / 2.0
            if self._lang_hover:
                self._rr(lg_x, ly1, lg_x + lw, ly1 + lh, lh / 2.0,
                         fill=CARD, outline=blend(CARD, ACCENT_CPU, 0.6))
                fg = ACCENT_CPU
            else:
                fg = DIM
            c.create_text(lg_x + lw / 2.0, cy, text=lg_txt, anchor="center",
                          fill=fg, font=self.f_small)
            self._lang_rect = (lg_x, ly1, lg_x + lw, ly1 + lh)
            left_limit = lg_x + lw + S(8)

        # tiny startup toggle right of the language selector
        self._auto_rect = None
        a_label = T["autostart"]
        aw = self.f_small.measure(a_label) + S(12)
        ax = left_limit
        if ax + aw <= clock_x1 - S(8):
            ay1 = cy - lh / 2.0
            if self.autostart:
                fill = blend(CARD, ACCENT_CPU, 0.24)
                outline = blend(CARD, ACCENT_CPU, 0.7)
                fg = ACCENT_CPU
            elif self._auto_hover:
                fill = CARD
                outline = blend(CARD, ACCENT_CPU, 0.6)
                fg = ACCENT_CPU
            else:
                fill = CARD
                outline = CARD_BORDER
                fg = DIM
            self._rr(ax, ay1, ax + aw, ay1 + lh, lh / 2.0, fill=fill, outline=outline)
            c.create_text(ax + aw / 2.0, cy, text=a_label, anchor="center",
                          fill=fg, font=self.f_small)
            self._auto_rect = (ax, ay1, ax + aw, ay1 + lh)
            left_limit = ax + aw + S(8)

        # update status or admin hint, left of the clock
        rx = px1 - S(10)
        c.create_text(rx, cy, text=clock, anchor="e", fill=MUTED, font=self.f_sub)
        rx -= clock_w + S(10)
        if self._update_status:
            sw = self.f_small.measure(self._update_status)
            if rx - sw >= left_limit:
                c.create_text(rx, cy, text=self._update_status, anchor="e",
                              fill=ACCENT_CPU, font=self.f_small)
        elif snap["cpu"]["temp"] is None and not snap["admin"]:
            hint = T["hint_short"] if compact else T["hint"]
            hw = self.f_small.measure(hint)
            if rx - hw >= left_limit:
                c.create_text(rx, cy, text=hint, anchor="e", fill=WARN,
                              font=self.f_small)

    def _footer(self, W, H):
        c = self.canvas
        S = self.S
        compact = self.compact
        f = self.f_small
        label = "♥  " + DONATE_LABEL
        tw = f.measure(label)
        tx = W / 2.0
        cy = H - S(12 if not compact else 10)
        col = ACCENT_CPU if self._link_hover else MUTED
        c.create_text(tx, cy, text=label, anchor="center", fill=col, font=f)
        if self._link_hover:
            c.create_line(tx - tw / 2.0, cy + S(7), tx + tw / 2.0, cy + S(7),
                          fill=blend(BG, ACCENT_CPU, 0.8))
        self._link_rect = (tx - tw / 2.0 - S(4), cy - S(10),
                           tx + tw / 2.0 + S(4), cy + S(10))

    def _splitter(self, W, pad, y):
        c = self.canvas
        S = self.S
        w = S(44)
        h = max(S(4), 4)
        x1 = W / 2.0 - w / 2.0
        active = self._split_hover or self._split_drag
        col = ACCENT_CPU if active else "#2b394d"
        self._rr(x1, y - h / 2.0, x1 + w, y + h / 2.0, h / 2.0, fill=col, outline="")
        self._split_rect = (pad, y - S(10), W - pad, y + S(10))

    def _grip(self, W, H):
        c = self.canvas
        S = self.S
        for i in range(3):
            d = S(6) + i * S(5)
            c.create_line(W - S(4), H - S(4) - d, W - S(4) - d, H - S(4),
                          fill=GRIP, width=2, capstyle="round")

    # -- main draw
    def draw(self):
        snap = self.collector.snapshot()
        c = self.canvas
        W = c.winfo_width()
        H = c.winfo_height()
        if W < 60 or H < 60:
            return
        try:
            self.s = max(0.75, round(self.root.winfo_fpixels("1i") / 96.0, 2))
        except Exception:
            self.s = 1.0

        drives = snap["disk"]["drives"] if snap else []
        n_drv = max(1, len(drives))
        if getattr(self, "_min_n", None) != n_drv:
            self._min_n = n_drv
            save_k = self.k
            self.k = K_MIN
            self._apply_tier(True, K_MIN)
            Sk = self.S
            gapk = Sk(8)
            disk_need = self._disk_min_compact() + (n_drv - 1) * Sk(20)
            min_cols = 2 * self._card_min_compact() + self._net_min_compact() + 2 * gapk
            mh = Sk(34) + Sk(8) + gapk + Sk(16) + disk_need + min_cols + max(2, Sk(2))
            mw = max(96, int(round(BASE_W * self.s * K_MIN)))
            self.k = save_k
            try:
                self._min_size = (mw, mh)
                self.root.minsize(mw, mh)
            except Exception:
                pass

        normal = (W >= 520 * self.s - 1) and (H >= (464 + 26 * n_drv) * self.s - 1)
        compact = not normal
        if compact:
            base_h = BASE_H + 20 * (n_drv - 1)
            k = min(W / (BASE_W * self.s), H / (base_h * self.s), 1.0)
            k = max(K_MIN, k)
        else:
            k = 1.0
        self.k = k
        self._apply_tier(compact, k)
        S = self.S

        c.delete("all")
        if snap is None:
            c.create_text(W / 2.0, H / 2.0, text="OpenPerf", fill=TEXT, font=self.f_logo)
            return

        self._header(W, snap)

        if compact:
            pad, gap, top = S(8), S(8), S(34)
            footer_h = S(16)
            card_min = self._card_min_compact()
            net_min = self._net_min_compact()
            min_cols = 2 * card_min + net_min + 2 * gap
            min_disk = self._disk_min_compact()
            disk_full = min_disk + (n_drv - 1) * S(20)
        else:
            pad, gap, top = S(14), S(12), S(42)
            footer_h = S(20)
            card_min = S(114)
            net_min = S(78)
            min_cols = S(300)
            min_disk = S(38) + S(26) + S(6)
            disk_full = min_disk + (n_drv - 1) * S(26)
        disk_full_eff = max(min_disk, disk_full)
        available = max(min_cols, H - top - pad - gap - footer_h)
        disk_h = int(round(disk_full * max(0.0, min(1.0, self.disk_frac))))
        disk_h = min(disk_h, max(0, available - min_cols))
        if disk_h < min_disk:
            disk_h = 0
        avail = max(min_cols, available - disk_h)
        if compact:
            net_h = max(net_min, int(avail * 0.20))
            card_h = max(card_min, (avail - net_h - 2 * gap) // 2)
        else:
            net_h = net_min
            card_h = max(card_min, (avail - net_h - 2 * gap) // 2)
        split_y = top + avail + gap / 2.0
        self._split_ctx = (top, available, disk_full_eff, gap, min_cols)
        col_w = (W - 2 * pad - gap) // 2
        xl = pad
        xr = pad + col_w + gap

        # left column: tall GPU card with 3 stacked graphs
        self._gpu_card(xl, top, col_w, avail, snap)

        # right column: CPU, RAM, network
        cpu = snap["cpu"]
        t = cpu["temp"]
        chip = (("%.0f °C" % t) if t is not None else "— °C", temp_color(t, 75, 88))
        parts = []
        if cpu["freq"]:
            parts.append(num("%.2f GHz" % cpu["freq"]))
        if cpu["cores"]:
            parts.append("%dC/%dT" % (cpu["cores"], cpu["threads"]))
        parts.append(cpu["name"])
        self._metric_card(xr, top, col_w, card_h, T["cpu"], ACCENT_CPU,
                          "%.0f %%" % cpu["percent"], snap["hist"]["cpu"], chip,
                          "  ·  ".join(parts))
        y2 = top + card_h + gap
        ram = snap["ram"]
        sub = T["ram_sub"].format(num("%.1f" % (ram["used"] / 1024 ** 3)),
                                  num("%.1f" % (ram["total"] / 1024 ** 3)))
        self._metric_card(xr, y2, col_w, card_h, T["ram"], ACCENT_RAM,
                          "%.0f %%" % ram["percent"], snap["hist"]["ram"], None, sub)
        y3 = y2 + card_h + gap
        self._net_card(xr, y3, col_w, net_h, snap["net"]["down"], snap["net"]["up"],
                       snap["hist"]["net"])

        yd = top + avail + gap
        if disk_h > 0:
            self._disk_card(pad, yd, W - 2 * pad, disk_h,
                            snap["disk"]["drives"], snap["disk"]["read"], snap["disk"]["write"])
        self._splitter(W, pad, split_y)
        self._footer(W, H)
        self._grip(W, H)


def set_lang(lang):
    global LANG, T, DEC_SEP, UNITS, U_GO
    LANG = lang
    T = STRINGS[lang]
    DEC_SEP = "," if lang in DEC_COMMA else "."
    UNITS = T["units"]
    U_GO = T["go"]


def main():
    hide_own_console()
    clear_stale_quit_flag()
    cli_lang = False
    for i, a in enumerate(sys.argv):
        if a == "--lang" and i + 1 < len(sys.argv) and sys.argv[i + 1] in STRINGS:
            set_lang(sys.argv[i + 1])
            cli_lang = True
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    cfg = load_config()
    if not cli_lang and cfg.get("lang") in STRINGS:
        set_lang(cfg["lang"])
    size = cfg.get("size")
    for i, a in enumerate(sys.argv):
        if a == "--geometry" and i + 1 < len(sys.argv):
            size = sys.argv[i + 1]

    root = tk.Tk()
    root.title("OpenPerf")
    root.configure(bg=BG)
    try:
        dpi = max(0.75, round(root.winfo_fpixels("1i") / 96.0, 2))
    except Exception:
        dpi = 1.0
    if not size:
        size = "%dx%d" % (int(round(780 * dpi)), int(round(620 * dpi)))
        cfg["size"] = size
    try:
        root.geometry(size)
    except Exception:
        root.geometry("780x620")

    collector = Collector()
    app = App(root, collector, topmost=bool(cfg.get("topmost", False)),
              disk_frac=cfg.get("disk_frac", 1.0))
    try:
        root.update_idletasks()
        root.minsize(max(96, int(round(K_MIN * BASE_W * dpi))),
                     max(90, int(round(K_MIN * BASE_H * dpi))))
    except Exception:
        root.minsize(200, 180)
    root.protocol("WM_DELETE_WINDOW", app.on_window_close)
    apply_dark_titlebar(root)
    try:
        root.attributes("-topmost", app.topmost)
    except Exception:
        pass
    collector.start()
    try:
        app._start_update_check()
        root.deiconify()
    except Exception:
        pass
    root.mainloop()


if __name__ == "__main__":
    main()
