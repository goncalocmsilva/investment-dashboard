"""telegram_alert.py - Envio opcional para o Telegram.

Nao e preciso para o dashboard funcionar. So se um dia quiseres o brief no
telemovel. Deixa TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID vazios ate la.
"""
import os
import requests


def send_telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False, "Telegram nao configurado (TELEGRAM_BOT_TOKEN/CHAT_ID vazios)."
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": text[:4000]},
            timeout=15,
        )
        if r.status_code == 200:
            return True, "Enviado."
        return False, f"Erro {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, str(e)
