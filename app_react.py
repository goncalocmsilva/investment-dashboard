"""app_react.py — abre a versao React numa JANELA PROPRIA, como uma app.

Diferenca para o app_desktop.py (Streamlit): aqui o FastAPI serve tanto a API
como a app ja compilada, por isso ha um unico processo e um unico endereco.

  1. Se a pasta web/dist nao existir ou estiver velha, compila (npm run build).
  2. Arranca o uvicorn numa thread, sem consola.
  3. Abre a janela nativa (WebView2) apontada a ele.
  4. Ao fechar a janela, o processo acaba e o servidor com ele.

Correr com pythonw.exe para nao aparecer consola nenhuma.
"""
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(BASE, "web")
DIST = os.path.join(WEB, "dist")
PORTA_PREFERIDA = 8000
LOG = os.path.join(BASE, "app_react.log")

CREATE_NO_WINDOW = 0x08000000


def registar(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}\n")
    except Exception:
        pass


def porta_ocupada(porta, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, porta)) == 0


def responde(porta):
    """A porta estar ocupada nao chega: uma instancia anterior a desligar-se
    ainda a ocupa durante segundos. Foi isso que deixou a janela em branco
    com ERR_CONNECTION_REFUSED — o arranque era saltado e nao havia servidor.
    So conta como vivo quem responder ao /api/saude."""
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{porta}/api/saude", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def porta_livre(inicio, tentativas=12):
    """Primeira porta utilizavel a partir de `inicio`."""
    for porta in range(inicio, inicio + tentativas):
        if not porta_ocupada(porta):
            return porta
    return None


def _mais_recente(pasta, ignorar=("node_modules", "dist", ".vite")):
    ultimo = 0
    for raiz, dirs, ficheiros in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in ignorar]
        for f in ficheiros:
            try:
                ultimo = max(ultimo, os.path.getmtime(os.path.join(raiz, f)))
            except OSError:
                pass
    return ultimo


def precisa_compilar():
    indice = os.path.join(DIST, "index.html")
    if not os.path.exists(indice):
        return True
    return _mais_recente(WEB) > os.path.getmtime(indice)


def compilar():
    """npm install (se preciso) + npm run build. Devolve True se correu bem."""
    npm = "npm.cmd" if os.name == "nt" else "npm"
    kwargs = {"cwd": WEB, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.STDOUT, "shell": False}
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    try:
        if not os.path.isdir(os.path.join(WEB, "node_modules")):
            registar("a instalar dependencias do Node (primeira vez)")
            if subprocess.call([npm, "install"], **kwargs) != 0:
                registar("ERRO: npm install falhou")
                return False
        registar("a compilar o frontend")
        if subprocess.call([npm, "run", "build"], **kwargs) != 0:
            registar("ERRO: npm run build falhou")
            return False
        return True
    except FileNotFoundError:
        registar("ERRO: nao encontrei o npm. Instala o Node.js.")
        return False


def arrancar_servidor(porta):
    """uvicorn numa thread deste processo — fecha quando a janela fecha."""
    sys.path.insert(0, BASE)
    import uvicorn
    from api.main import app

    # log_config=None e OBRIGATORIO aqui: com pythonw.exe nao ha consola, o
    # sys.stdout e None e a configuracao de logging do uvicorn rebenta com
    # "Unable to configure formatter 'default'" antes sequer de abrir a porta.
    config = uvicorn.Config(app, host="127.0.0.1", port=porta,
                            log_config=None, log_level="warning",
                            access_log=False)
    servidor = uvicorn.Server(config)
    t = threading.Thread(target=servidor.run, daemon=True)
    t.start()
    fim = time.time() + 60
    while time.time() < fim:
        if responde(porta):                 # responde, nao apenas "porta aberta"
            return True
        if not t.is_alive():                # rebentou no arranque
            return False
        time.sleep(0.3)
    return False


def preparar_servidor():
    """Arranca SEMPRE o seu proprio servidor, na primeira porta livre.

    Antes reaproveitava um servidor que ja estivesse a responder na 8000. Mau:
    esse servidor e uma thread dentro do processo da janela que o criou, por
    isso quando essa janela fechava o servidor ia com ela e a janela nova
    ficava orfa — pagina em branco com ERR_CONNECTION_REFUSED, sem explicacao.

    Cada janela passa a ser independente. Se houver duas abertas, sao dois
    servidores em portas diferentes, e fechar uma nao afecta a outra.
    """
    porta = porta_livre(PORTA_PREFERIDA)
    if porta is None:
        registar("ERRO: nao encontrei nenhuma porta livre")
        return None
    if porta != PORTA_PREFERIDA:
        registar(f"a {PORTA_PREFERIDA} esta ocupada — uso a {porta}")
    if not arrancar_servidor(porta):
        registar("ERRO: o servidor nao respondeu a tempo")
        return None
    registar(f"servidor proprio a responder na porta {porta}")
    return f"http://127.0.0.1:{porta}"


def blindar_saida():
    """Com pythonw.exe o stdout e stderr sao None. Qualquer print() de uma
    biblioteca (yfinance, httpx) rebentaria. Aponta-os ao ficheiro de log."""
    if sys.stdout is None or sys.stderr is None:
        try:
            f = open(LOG, "a", encoding="utf-8", buffering=1)
        except Exception:
            f = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = f
        if sys.stderr is None:
            sys.stderr = f


def main():
    blindar_saida()
    try:
        if precisa_compilar():
            if not compilar():
                registar("sem build — a janela ia ficar em branco, desisto")
                return
        else:
            registar("build actual, nao e preciso compilar")

        url = preparar_servidor()
        if url is None:
            return                          # ja ficou registado o porque

        try:
            import webview
            registar(f"a abrir janela nativa em {url}")
            webview.create_window("Advisor — Gonçalo", url,
                                  width=1500, height=950, min_size=(1100, 700))
            webview.start()
        except ImportError:
            registar("pywebview em falta — abro no browser")
            import webbrowser
            webbrowser.open(url)
            input()
    except Exception as e:
        registar(f"ERRO inesperado: {e}")


if __name__ == "__main__":
    main()
