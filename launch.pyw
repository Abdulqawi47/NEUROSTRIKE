"""Windows launcher entry point. Reports unexpected startup errors."""
import os,sys,traceback
from pathlib import Path
try:
    from main import App
    App().run()
except Exception:
    text=traceback.format_exc()
    directory=Path(os.getenv("LOCALAPPDATA") or Path.home())/"NeuroStrike"
    try:
        directory.mkdir(parents=True,exist_ok=True)
        log=directory/"launch-error.txt";log.write_text(text,encoding="utf8")
        message=f"NEUROSTRIKE could not start. Error details saved to:\n{log}\nTry PLAY.bat for diagnostic output."
    except OSError:message=text
    import ctypes
    ctypes.windll.user32.MessageBoxW(None,message,"NEUROSTRIKE",0x10)
    sys.exit(1)
