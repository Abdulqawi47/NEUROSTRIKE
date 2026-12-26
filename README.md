# NEUROSTRIKE
## Adaptive air hockey • Desktop edition v1.0

A two-player-style air hockey game where the computer opponent, NOVA, uses
trajectory prediction, opponent modelling, and a reward-based shot selector.

### Play without installing anything (Windows 10/11, x64)

1. Extract the **entire ZIP archive** into a normal folder on your computer.
2. Open the extracted NEUROSTRIKE folder and double-click **NEUROSTRIKE.exe**.
   Keep the `runtime`, `assets`, and source files alongside the executable.
3. Click **Start adaptive match**. The first player to seven goals wins.

No ChatGPT account, internet access, graphics card, Python installation or API key
is required. The bundled runtime and launcher are Windows x64 (not 32-bit or
native ARM). This launcher is unsigned and was cross-compiled on Linux, so
Windows may display a security warning. The game and launcher should be tested
on your own Windows PC before your demonstration. **PLAY.bat** is an alternative
launcher that displays Python error output if the game cannot start.

### Controls

| Input | Action |
|---|---|
| Mouse | Move the cyan striker in the lower half of the rink |
| Esc | Pause / resume (or return from a menu) |
| Enter | Start an adaptive match, resume or rematch |
| Tab | Show/hide the AI's predicted intercept marker |
| F11 | Fullscreen |
| Sound button | Toggle audio during play |

Keep your mouse over the rink for control. The mouse cursor is hidden in the
player's half during gameplay; the cyan striker follows it at a finite speed.

### AI modes

- **Adaptive match:** NOVA observes your shots, learns reward values for five
  shot strategies, and adjusts its reaction delay, speed and positioning.
- **Fixed-skill practice:** Same game physics and trajectory prediction, but
  no learning updates and a stable intermediate skill level.
- **View learning data:** Inspect accumulated attempts, average rewards,
  recorded matches and observed shot speed.
- **Reset AI memory:** Clear learned data and match history after confirmation.

The learning profile is saved locally to
`%LOCALAPPDATA%\NeuroStrike\agent.json` on Windows. It is retained between matches
and restarts. It stores aggregate gameplay data only. If saved data is corrupt,
the app starts with a default profile. No internet service is used.

### Project source

| File | Purpose |
|---|---|
| engine.py | Physics engine, player/AI movement, score, persistence and agent |
| main.py | Pygame desktop renderer, controls, HUD, animation and generated sound |
| launcher.c | Windows native launcher source |
| launch.pyw | GUI launch and startup diagnostic wrapper |
| test_engine.py | Deterministic physics, memory and learning checks |
| test_ui.py | Menu/controls/result screen smoke test with dummy SDL |
| TECHNICAL_GUIDE.md | Algorithms, project viva preparation and limitations |

### Run from source or modify it in VS Code

Use Python 3.12 and a terminal in this folder. Either run the supplied Windows
runtime, or install the dependency into your own virtual environment.

```powershell
.\runtime\python.exe main.py
```

Alternative developer setup:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Run automated tests:

```powershell
.\runtime\python.exe -m unittest -v test_engine test_ui
```

To build a separate single-file Windows executable, install Python 3.12 and
run **BUILD_EXE.bat** with internet access for dependency installation. It
builds `dist\NEUROSTRIKE.exe` using PyInstaller; that resulting executable does
not require the portable runtime folder. This build script is provided for
Windows, but has not been executed on a Windows machine here.

### Demonstration suggestion

Start a fresh adaptive match, play several rallies, point out the live shot
distribution and intercept marker, then open the learning data screen. Compare
against practice mode, which freezes learning. Restart the game to show
persistence. See the technical guide for the math and how to explain it.

This project was developed with AI assistance; understand the implementation,
customize it, and follow your institution's rules for disclosure and ownership.

### Third-party components

Portable Windows build: CPython 3.12.10 and Pygame Community Edition 2.5.8
(unmodified upstream Windows binaries), including their bundled libraries.
Licenses, upstream Pygame CE source archive, and font license are supplied
in `runtime/LICENSE.txt`, `third_party/`, and `assets/FONT-LICENSE.txt`.
The original game artwork is drawn procedurally at runtime.
