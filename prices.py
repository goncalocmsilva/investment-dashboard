"""prices.py - Camada 2: precos ao vivo.

Acoes/ETFs -> yfinance (gratis, sem chave).
Cripto -> CoinGecko (API publica gratis).

NOTA DE CAMBIO: o yfinance devolve o preco na moeda nativa do ticker
(USD para acoes americanas). A tua carteira e reportada em EUR. Para nomes
americanos ha uma conversao USD->EUR aplicada abaixo. O ETF IXUA.DE cota
em EUR (Xetra), por isso esta na lista EUR_TICKERS (sem conversao).
"""
import requests

CRYPTO_IDS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
}

# Tickers que estao cotados em EUR (nao precisam de conversao)
# FB2A.DE = Meta em Frankfurt (EUR); IXUA.DE = iShares MSCI World ex-USA (EUR)
EUR_TICKERS = {"IXUA.DE", "FB2A.DE"}


def _eur_usd_rate():
    """Taxa USD->EUR. Tenta history (fiavel) e depois fast_info. Fallback 0.873."""
    try:
        import yfinance as yf
        t = yf.Ticker("EURUSD=X")
        h = t.history(period="5d")
        if h is not None and not h.empty:
            fx = float(h["Close"].dropna().iloc[-1])  # 1 EUR = fx USD
            if fx:
                return 1.0 / fx
        fi = t.fast_info
        fx = fi.get("last_price") if hasattr(fi, "get") else getattr(fi, "last_price", None)
        if fx:
            return 1.0 / float(fx)
    except Exception:
        pass
    return 0.873


def get_stock_price(ticker):
    """Preco na moeda nativa. history() como metodo principal (mais fiavel
    entre versoes do yfinance), fast_info como recurso."""
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        h = t.history(period="5d")
        if h is not None and not h.empty:
            s = h["Close"].dropna()
            if len(s):
                return float(s.iloc[-1])
        fi = t.fast_info
        p = fi.get("last_price") if hasattr(fi, "get") else getattr(fi, "last_price", None)
        return float(p) if p else None
    except Exception:
        return None


def get_crypto_price(ticker):
    cid = CRYPTO_IDS.get(ticker.upper())
    if not cid:
        return None
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": cid, "vs_currencies": "eur"},
            timeout=10,
        )
        return float(r.json()[cid]["eur"])
    except Exception:
        return None


def update_prices(portfolio):
    """Atualiza current_price de cada holding com preco ao vivo, em EUR.
    Se a busca falhar, mantem o current_price estatico do portfolio.json."""
    usd_eur = _eur_usd_rate()
    for h in portfolio.get("holdings", []):
        tkr = h.get("ticker", "")
        live = None
        if h.get("asset_class") == "crypto":
            live = get_crypto_price(tkr)  # ja em EUR
        else:
            raw = get_stock_price(tkr)  # moeda nativa
            if raw is not None:
                live = raw if tkr in EUR_TICKERS else raw * usd_eur
        if live is not None:
            h["current_price_eur"] = round(live, 4)
            h["price_live"] = True
        else:
            # fallback: assume que o current_price estatico ja esta na moeda nativa
            h["price_live"] = False
            raw = h.get("current_price", 0)
            h["current_price_eur"] = round(
                raw if tkr in EUR_TICKERS else raw * usd_eur, 4
            )
    return portfolio


def compute_totals(portfolio):
    """Devolve (valor_total, custo_total, pl_absoluto, pl_pct, cash) em EUR."""
    usd_eur = _eur_usd_rate()
    total_val = 0.0
    total_cost = 0.0
    for h in portfolio.get("holdings", []):
        tkr = h.get("ticker", "")
        shares = h.get("shares", 0) or 0
        cur = h.get("current_price_eur")
        if cur is None:
            raw = h.get("current_price", 0)
            cur = raw if tkr in EUR_TICKERS else raw * usd_eur
        cost_native = h.get("avg_cost", 0) or 0
        cost = cost_native if tkr in EUR_TICKERS else cost_native * usd_eur
        total_val += shares * cur
        total_cost += shares * cost
    cash = portfolio.get("cash_usd", 0) or 0  # nome do template; valor em EUR
    total_val_with_cash = total_val + cash
    pl_abs = total_val - total_cost
    pl_pct = (pl_abs / total_cost * 100) if total_cost else 0.0
    return total_val_with_cash, total_cost, pl_abs, pl_pct, cash


def rows_from(portfolio, metas, usd_eur=None, custos_reais=None):
    """Constroi linhas enriquecidas (valor, P&L, dividendos, setor, pais) em EUR.

    metas: {ticker: {name, sector, country, div_rate_native}}.
    custos_reais: {ticker: euros realmente investidos}, vindo do extrato.
        Quando existe, e usado em vez de converter o preco medio em USD a taxa
        de HOJE - que estaria errado, porque as compras foram feitas a cambios
        diferentes ao longo de meses. E a diferenca entre "quanto isto custaria
        hoje" e "quanto eu realmente paguei".
    Funcao pura (nao vai a rede) - facil de testar.
    """
    if usd_eur is None:
        usd_eur = _eur_usd_rate()
    custos_reais = custos_reais or {}
    rows = []
    for h in portfolio.get("holdings", []):
        tkr = h.get("ticker", "")
        shares = h.get("shares", 0) or 0
        is_eur = tkr in EUR_TICKERS
        fx = 1.0 if is_eur else usd_eur

        cur = h.get("current_price_eur")
        if cur is None:
            cur = (h.get("current_price", 0) or 0) * fx
        cost_eur = (h.get("avg_cost", 0) or 0) * fx

        value = shares * cur
        cost = custos_reais.get(tkr)          # euros realmente pagos (extrato)
        if not cost:
            cost = shares * cost_eur          # recurso: converte a taxa de hoje
        pl_abs = value - cost
        pl_pct = (pl_abs / cost * 100) if cost else 0.0

        meta = metas.get(tkr, {})
        div_native = meta.get("div_rate_native", 0) or 0
        div_eur = div_native * fx
        income = shares * div_eur
        yld = (income / value * 100) if value else 0.0
        yoc = (income / cost * 100) if cost else 0.0

        rows.append({
            "ticker": tkr,
            "name": meta.get("name") or tkr,
            "asset_class": h.get("asset_class", "stock"),
            "sector": meta.get("sector") or "Outro",
            "country": meta.get("country") or "Outro",
            "domain": meta.get("domain"),
            "shares": shares,
            "price_eur": cur,
            "value": value,
            "cost": cost,
            "pl_abs": pl_abs,
            "pl_pct": pl_pct,
            "income": income,
            "yield_pct": yld,
            "yoc_pct": yoc,
        })

    total_val = sum(r["value"] for r in rows)
    for r in rows:
        r["weight"] = (r["value"] / total_val * 100) if total_val else 0.0
    return rows


def aggregate(rows, key):
    """Soma o valor por chave (ex.: 'sector', 'country', 'asset_class')."""
    out = {}
    for r in rows:
        out[r.get(key) or "Outro"] = out.get(r.get(key) or "Outro", 0) + r["value"]
    return out
