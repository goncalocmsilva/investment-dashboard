"""analyzer.py - Wrapper do modelo (Gemini, free tier).

Duas funcoes:
  analyze_portfolio() -> dict estruturado (summary + insights + morning_brief_markdown)
  chat_stream(question) -> gerador que devolve texto ao vivo

O "cerebro" e o Gemini. Chave gratuita: https://aistudio.google.com/apikey
Model por defeito: gemini-2.5-flash (dentro do free tier, ~250 pedidos/dia).
"""
import os
import json
from datetime import date

import google.generativeai as genai

import memory
import prompts

# Os modelos mais recentes tem quotas gratuitas MUITO baixas (o gemini-3.8-flash
# permite apenas ~20 pedidos/dia). Os "lite" sao bastante mais generosos, por isso
# sao o padrao. Podes forcar outro pondo GEMINI_MODEL=... no ficheiro .env
MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest")

# se o primeiro falhar por quota (429), tenta os seguintes pela ordem
FALLBACKS = [
    "gemini-flash-lite-latest",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
    "gemini-flash-latest",
]


def _cadeia():
    """Ordem de modelos a tentar, sem repetidos."""
    vistos, fora = set(), []
    for m in [MODEL_NAME] + FALLBACKS:
        if m not in vistos:
            vistos.add(m)
            fora.append(m)
    return fora


def _sem_quota(e):
    t = str(e).lower()
    return "429" in t or "quota" in t or "resource_exhausted" in t or "rate limit" in t


class QuotaEsgotada(RuntimeError):
    """Todos os modelos gratuitos atingiram o limite diario."""


def _configure():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "Falta a GEMINI_API_KEY. Poe-a no ficheiro .env "
            "(chave gratis em https://aistudio.google.com/apikey)."
        )
    genai.configure(api_key=key)


def _load_portfolio():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "portfolio.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _history_to_gemini(history):
    """Converte [{role, content}] -> formato Gemini (roles: user/model)."""
    out = []
    for m in history:
        role = "model" if m["role"] == "assistant" else "user"
        out.append({"role": role, "parts": [m["content"]]})
    return out


def analyze_portfolio(portfolio=None):
    _configure()
    portfolio = portfolio or _load_portfolio()
    system = prompts.FIDUCIARY_SYSTEM_PROMPT.format(
        philosophy=memory.load_philosophy(),
        portfolio_json=json.dumps(portfolio, ensure_ascii=False, indent=2),
        today=date.today().isoformat(),
    )
    erro = None
    for nome in _cadeia():
        try:
            model = genai.GenerativeModel(
                nome,
                system_instruction=system,
                generation_config={"response_mime_type": "application/json"},
            )
            resp = model.generate_content("Gera a analise da carteira em JSON.")
            try:
                return json.loads(resp.text)
            except Exception:
                return {"summary": resp.text[:500], "insights": [],
                        "morning_brief_markdown": resp.text}
        except Exception as e:
            erro = e
            if _sem_quota(e) or "not found" in str(e).lower():
                continue          # tenta o modelo seguinte
            raise
    raise QuotaEsgotada(
        "Todos os modelos gratuitos do Gemini atingiram o limite diario. "
        "A quota renova-se a meia-noite (hora do Pacifico). Detalhe: " + str(erro)[:200]
    )


def chat_stream(question, portfolio=None, conversation_id="default"):
    _configure()
    portfolio = portfolio or _load_portfolio()
    system = prompts.CHAT_SYSTEM_PROMPT.format(
        philosophy=memory.load_philosophy(),
        memoria=memory.load_investor_memory(),
        checklist=memory.load_checklist(),
        portfolio_json=json.dumps(portfolio, ensure_ascii=False, indent=2),
        today=date.today().isoformat(),
    )
    history = memory.get_recent_messages(n=30, conversation_id=conversation_id)
    contents = _history_to_gemini(history) + [{"role": "user", "parts": [question]}]

    erro = None
    for nome in _cadeia():
        try:
            model = genai.GenerativeModel(nome, system_instruction=system)
            stream = model.generate_content(contents, stream=True)
            saiu = False
            for chunk in stream:
                if getattr(chunk, "text", None):
                    saiu = True
                    yield chunk.text
            if saiu:
                return
        except Exception as e:
            erro = e
            if _sem_quota(e) or "not found" in str(e).lower():
                continue
            raise
    raise QuotaEsgotada(
        "Todos os modelos gratuitos do Gemini atingiram o limite diario. "
        "A quota renova-se a meia-noite (hora do Pacifico). Detalhe: " + str(erro)[:200]
    )


def morning_brief_text(portfolio=None):
    """Versao curta em texto puro para enviar ao Telegram."""
    data = analyze_portfolio(portfolio)
    return data.get("morning_brief_markdown") or data.get("summary", "")
