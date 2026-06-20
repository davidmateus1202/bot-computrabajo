"""Enciende/apaga el bot de Telegram como proceso independiente.

Lo usa el panel web (boton ON/OFF) y tambien sirve por linea de comandos.
Guarda el PID en data/bot.pid. Funciona en Windows y Linux.

    python -m src.control estado | iniciar | detener
"""
import os
import signal
import subprocess
import sys
from pathlib import Path

from . import config

RAIZ = Path(__file__).resolve().parent.parent
PID_FILE = config.DIR_DATA / "bot.pid"
ES_WINDOWS = os.name == "nt"


def _leer_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text().strip())
    except (ValueError, OSError):
        return None


def _vivo(pid: int | None) -> bool:
    if not pid:
        return False
    if ES_WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"],
                             capture_output=True, text=True)
        return str(pid) in out.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def estado() -> dict:
    pid = _leer_pid()
    corriendo = _vivo(pid)
    return {"corriendo": corriendo, "pid": pid if corriendo else None}


def iniciar() -> dict:
    pid = _leer_pid()
    if _vivo(pid):
        return {"ok": True, "ya_corriendo": True, "pid": pid}

    cmd = [sys.executable, "-m", "src.bot"]
    if ES_WINDOWS:
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        proc = subprocess.Popen(cmd, cwd=str(RAIZ), creationflags=flags,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        proc = subprocess.Popen(cmd, cwd=str(RAIZ), start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PID_FILE.write_text(str(proc.pid))
    return {"ok": True, "pid": proc.pid}


def detener() -> dict:
    pid = _leer_pid()
    if not _vivo(pid):
        PID_FILE.unlink(missing_ok=True)
        return {"ok": True, "ya_apagado": True}

    if ES_WINDOWS:
        # /T mata tambien los procesos hijos (Chromium)
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except OSError:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
    PID_FILE.unlink(missing_ok=True)
    return {"ok": True, "detenido": pid}


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "estado"
    print({"estado": estado, "iniciar": iniciar, "detener": detener}
          .get(accion, estado)())
