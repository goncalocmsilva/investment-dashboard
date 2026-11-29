"""enrich.py - metadados por ticker (setor, pais, nome, dividendo).

Usa yfinance (.info). Como e lento e as vezes falha, guarda em cache num
ficheiro metadata_cache.json para nao repetir a chamada a cada refresh.
Tudo defensivo: se a busca falhar, devolve valores neutros e o dashboard
continua a funcionar na mesma.
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.path.join(BASE, "metadata_cache.json")

DEFAULT = {
    "name": None,
    "sector": None,
    "country": None,
    "div_rate_native": 0.0,  # dividendo anual por acao, na moeda nativa
    "domain": None,          # dominio para ir buscar o logo
}

# Dominios fixos das posicoes conhecidas (garante logo mesmo que o Yahoo falhe)
DOMAIN_MAP = {
    "SOFI": "sofi.com",
    "FB2A.DE": "meta.com",
    "O": "realtyincome.com",
    "PEP": "pepsico.com",
    "MCD": "mcdonalds.com",
    "IXUA.DE": "ishares.com",
    "MSFT": "microsoft.com",
    "LOW": "lowes.com",
}


def _domain_from_url(url):
    if not url:
        return None
    d = url.replace("https://", "").replace("http://", "").replace("www.", "")
    d = d.split("/")[0].strip()
    return d or None


def _load_cache():
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def _save_cache(cache):
    try:
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _fetch(ticker):
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info or {}
        div = (
            info.get("dividendRate")
            or info.get("trailingAnnualDividendRate")
            or 0.0
        )
        sector = info.get("sector") or info.get("category")
        return {
            "name": info.get("longName") or info.get("shortName") or ticker,
            "sector": sector,
            "country": info.get("country"),
            "div_rate_native": float(div) if div else 0.0,
            "domain": _domain_from_url(info.get("website")),
        }
    except Exception:
        return dict(DEFAULT, name=ticker)


def get_metas(tickers, refresh=False):
    """Devolve {ticker: meta}. Usa cache; so vai a rede para tickers em falta."""
    cache = {} if refresh else _load_cache()
    changed = False
    out = {}
    for t in tickers:
        if t in cache and not refresh:
            out[t] = cache[t]
        else:
            meta = _fetch(t)
            cache[t] = meta
            out[t] = meta
            changed = True
        # dominio fixo tem prioridade (garante logo, mesmo com cache antiga)
        if t in DOMAIN_MAP:
            out[t]["domain"] = DOMAIN_MAP[t]
    if changed:
        _save_cache(cache)
    return out
