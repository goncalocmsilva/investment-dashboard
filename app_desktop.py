"""app_desktop.py — abre o dashboard numa JANELA PROPRIA, nao no browser.

O Streamlit e sempre um servidor web, mas nao precisa de aparecer num separador
do browser. Este arranque faz tres coisas:

  1. Liga o servidor em segundo plano, sem consola preta.
  2. Abre uma janela nativa do Windows (WebView2) apontada a ele.
  3. Quando fechas a janela, desliga o servidor.

Resultado: comporta-se como uma aplicacao normal do computador.

Se a biblioteca pywebview nao estiver instalada, recorre ao modo "app" do Edge
ou do Chrome — que tambem abre uma janela limpa, sem separadores nem endereco.
"""
import os
import socket
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
PORTA = 8501
URL = f"http://localhost:{PORTA}"
LOG = os.path.join(BASE, "app_desktop.log")

CREATE_NO_WINDOW = 0x08000000      # esconde a consola no Windows


def registar(msg):
    """pythonw.exe nao tem consola — os erros vao para um ficheiro."""
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}\n")
    except Exception:
        pass


def porta_ativa(porta, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, porta)) == 0


def executavel_streamlit():
    candidatos = [
        os.path.join(BASE, ".venv", "Scripts", "streamlit.exe"),
        os.path.join(BASE, ".venv", "bin", "streamlit"),
    ]
    for c in candidatos:
        if os.path.exists(c):
            return c
    return None


def arrancar_servidor():
    exe = executavel_streamlit()
    if not exe:
        registar("ERRO: nao encontrei o streamlit em .venv")
        return None
    cmd = [exe, "run", "app.py",
           "--server.port", str(PORTA),
           "--server.headless", "true",
           "--browser.gatherUsageStats", "false"]
    kwargs = {"cwd": BASE, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
    registar("a arrancar o servidor")
    return subprocess.Popen(cmd, **kwargs)


def esperar_servidor(segundos=90):
    fim = time.time() + segundos
    while time.time() < fim:
        if porta_ativa(PORTA):
            return True
        time.sleep(0.4)
    return False


def browser_modo_app():
    """Recurso: janela limpa do Edge/Chrome, sem separadores nem endereco."""
    caminhos = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in caminhos:
        if os.path.exists(c):
            perfil = os.path.join(BASE, ".appwindow")
            return subprocess.Popen([c, f"--app={URL}",
                                     f"--user-data-dir={perfil}",
                                     "--window-size=1500,950"])
    return None


def main():
    servidor = None
    try:
        if porta_ativa(PORTA):
            registar("ja estava a correr — reaproveita")
        else:
            servidor = arrancar_servidor()
            if servidor is None:
                return
            if not esperar_servidor():
                registar("ERRO: o servidor nao respondeu a tempo")
                if servidor:
                    servidor.terminate()
                return

        try:
            import webview                      # janela nativa (WebView2)
            registar("a abrir janela nativa")
            webview.create_window("Advisor — Gonçalo", URL,
                                  width=1500, height=950, min_size=(1100, 700))
            webview.start()                     # bloqueia ate fechares a janela
        except ImportError:
            registar("pywebview nao instalado — recurso: modo app do browser")
            proc = browser_modo_app()
            if proc is None:
                registar("sem Edge/Chrome — abre manualmente " + URL)
                import webbrowser
                webbrowser.open(URL)
                input()                         # mantem vivo
            else:
                proc.wait()                     # espera que feches a janela
    except Exception as e:
        registar(f"ERRO inesperado: {e}")
    finally:
        if servidor is not None:
            registar("a desligar o servidor")
            try:
                servidor.terminate()
                servidor.wait(timeout=10)
            except Exception:
                try:
                    servidor.kill()
                except Exception:
                    pass


if __name__ == "__main__":
    main()
