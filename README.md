# OpenPerf

[![Buy me a coffee](https://img.shields.io/badge/%E2%99%A5%20Buy%20me%20a%20coffee-PayPal-58a6ff?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/NicolasDEROUSSEAUX)

**A small, good-looking performance monitor for Windows.** CPU, GPU (3D, dedicated and shared memory), RAM, network, disks and temperatures, all in one compact window you can resize down to a tiny overlay.

![OpenPerf screenshot](docs/screenshot.png)

### Demo

![OpenPerf demo](docs/demo.gif)

[Watch the full demo video (31 s, MP4)](docs/demo.mp4)

> **Windows 10 / 11 (64-bit) only.**

## Download

Go to the [**Releases**](../../releases/latest) page and pick one file:

| File | What it is |
| --- | --- |
| `OpenPerf-x.y.z-portable.exe` | Portable version. No installation. Double-click to run. |
| `OpenPerf-x.y.z-setup.exe` | Installer. Copies OpenPerf to your user folder and creates Start Menu and Desktop shortcuts. No administrator rights needed for setup. |

Both versions ask for administrator rights on start. This is needed to read the **CPU temperature** sensor. Without it, the CPU temperature shows `—` and the GPU temperature still works.

The first time, Windows SmartScreen may warn that the app is not signed. Click **More info** → **Run anyway**.

## Features

- **CPU**: usage, frequency, cores, model and temperature (reads the real sensor, not the load).
- **GPU**: three stacked graphs like Task Manager — **3D** usage, **dedicated GPU memory** and **shared GPU memory** — plus GPU temperature and model name. Works with NVIDIA cards (reads `nvidia-smi` and Windows performance counters).
- **Memory**: usage with its own history graph.
- **Network**: download and upload speed, compact graph.
- **Disks**: every drive with a fill bar, free space and global read/write speed. The disk section has its own **handle**: drag it down to shrink it, or hide it completely. The graphs above grow when you do.
- **Always on top**: small toggle in the top bar. The choice is saved.
- **Start with Windows**: a tiny *Start with Windows* button next to the language button adds or removes a Windows logon task, so OpenPerf starts silently when you sign in (no administrator prompt at logon).
- **Tray icon**: OpenPerf stays in the Windows notification area (bottom right, next to the clock). Closing the window with the **X** button hides it to the tray; the app keeps running and measuring. Click the tray icon to show or hide the window. Right-click for *Show / hide* and *Quit* (the only way to really exit).
- **Fully resizable**: the whole interface — text, graphs and margins — scales proportionally down to a tiny window. The layout never lets text overlap.
- **Resizable disk section** via its own splitter.
- **Automatic updates**: on start, OpenPerf checks the [latest GitHub release](../../releases/latest). If a newer version exists, it downloads the new portable exe, replaces the old one and restarts itself.
- **Silent upgrade**: if OpenPerf is running when you run a newer installer, the installer closes it silently, installs the new version and starts it again. Only a running version older than 1.0.4 needs one Windows administrator prompt to close, because old versions run as administrator and do not listen to the installer.
- **Language**: 11 languages (French, English, German, Spanish, Italian, Polish, Russian, Chinese, Portuguese, Dutch, Japanese). The interface follows the Windows display language, and a small language selector next to the logo changes it at any time. Numbers and units follow too.
- **Low footprint**: pure Python + Tk, one process, 1 second refresh.

## Usage tips

- Drag the window borders, or the **bottom-right handle** (three diagonal lines) to resize. The splitter between the cards and the disks can be dragged too.
- The window size, the *Always on top* choice, the language and the disk section height are saved in `%APPDATA%\OpenPerf\config.json`.
- On Windows 11, new tray icons may be placed in the `^` overflow area. Drag the icon next to the clock to keep it visible.

## Build from source

Requirements: Python 3.11+ on Windows, then:

```bat
pip install psutil pillow pythonnet pywin32 pystray requests pyinstaller
python openperf.py                 :: run from source
python make_icon.py                :: regenerate openperf.ico
python release.py build            :: build release_files\OpenPerf-x.y.z-portable.exe and -setup.exe
python release.py publish          :: commit, push, replace all GitHub releases with the new version
```

Project layout:

- `openperf.py` — the application (UI, sensors, tray icon, auto-update).
- `setup.py` — the installer (`OpenPerf-x.y.z-setup.exe`).
- `release.py` — build and GitHub release script.
- `lib/lhm/` — LibreHardwareMonitor library used to read the CPU temperature.
- `make_icon.py` — generates `openperf.ico`.

The version number lives in `openperf.py` (`APP_VERSION`). `release.py` uses it for file names, the git tag and the release.

## License

OpenPerf is **free**. It uses the [PolyForm Noncommercial License 1.0.0](LICENSE).

- Use it for free for any personal or non-commercial purpose.
- Share it and change it for non-commercial purposes.
- You **cannot sell it** or use it in a commercial product or service.

See the [LICENSE](LICENSE) file for the full terms.

---

*If you like OpenPerf, you can support it: use the **Buy me a coffee** badge at the top of this page, or the coffee link at the bottom of the app window.*
