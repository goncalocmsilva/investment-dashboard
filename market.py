"""market.py — o que aconteceu ontem: variacao do dia, indices e noticias.

A pergunta que o Goncalo faz quando abre o dashboard e "quanto tenho e quanto
variou". A segunda parte nao estava respondida em lado nenhum — havia P&L total
desde a compra, que e outra coisa.

Este modulo trata de tres coisas:
  * variacao do dia de cada posicao e da carteira
  * estado dos grandes indices (para contexto: a minha queda foi minha ou do mercado?)
  * noticias recentes das empresas detidas
"""
import datetime as dt

import yfinance as yf

INDICES = [
    ("^GSPC", "S&P 500", "EUA"),
    ("^IXIC", "Nasdaq", "EUA tecnologia"),
    ("^STOXX50E", "Euro Stoxx 50", "Europa"),
]


def _fechos(ticker, dias=7):
    """Lista de (data, fecho) dos ultimos dias de negociacao."""
    try:
        h = yf.Ticker(ticker).history(period=f"{dias}d")
        if h is None or h.empty:
            return []
        out = []
        for ts, v in h["Close"].items():
            if v == v:
                d = ts.date() if hasattr(ts, "date") else ts
                out.append((d, float(v)))
        return sorted(out)
    except Exception:
        return []


def variacao_dia(ticker):
    """(variacao em fracao, fecho anterior, ultimo fecho). None se nao der."""
    f = _fechos(ticker)
    if len(f) < 2:
        return None, None, None
    anterior, ultimo = f[-2][1], f[-1][1]
    if not anterior:
        return None, anterior, ultimo
    return (ultimo / anterior) - 1, anterior, ultimo


def movers(rows, eur_tickers=()):
    """Variacao do dia por posicao, ja em euros, ordenada por impacto."""
    out = []
    for r in rows:
        var, ant, ult = variacao_dia(r["ticker"])
        if var is None:
            continue
        impacto = r["value"] * var          # quanto mexeu na carteira, em EUR
        out.append({
            "ticker": r["ticker"], "nome": r.get("name") or r["ticker"],
            "var": var, "impacto": impacto, "valor": r["value"],
            "dominio": r.get("domain"),
        })
    return sorted(out, key=lambda x: x["impacto"], reverse=True)


def variacao_carteira(movs, total_posicoes):
    """Variacao do dia da carteira inteira (so posicoes, cash nao varia)."""
    if not movs or not total_posicoes:
        return None, 0.0
    impacto = sum(m["impacto"] for m in movs)
    base = total_posicoes - impacto
    return (impacto / base if base else None), impacto


def _agora(fuso):
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(fuso))


# (fuso, abertura, fecho) de cada praca onde tenho posicoes
PRACAS = {
    "US": ("America/New_York", (9, 30), (16, 0)),    # NYSE / Nasdaq
    "EU": ("Europe/Berlin", (9, 0), (17, 30)),       # Xetra / Euronext
}


def _dentro_do_horario(praca):
    fuso, (ha, hm), (fa, fm) = PRACAS[praca]
    agora = _agora(fuso)
    if agora.weekday() >= 5:                        # fim de semana
        return False
    minutos = agora.hour * 60 + agora.minute
    return ha * 60 + hm <= minutos < fa * 60 + fm


def estado_mercado(ticker_referencia="^GSPC"):
    """As bolsas estao abertas agora? E a data a que os numeros se referem.

    O horario sozinho mentia nos feriados, por isso e cruzado com os dados:
    se a bolsa devia estar aberta mas nao ha barra de hoje, e feriado.

    Importa porque a etiqueta do ecra estava errada — dizia "último dia de
    negociação" quando na verdade estava a mostrar a sessao a decorrer.
    """
    f = _fechos(ticker_referencia)
    ultima = f[-1][0] if f else None
    hoje_ny = _agora("America/New_York").date()
    barra_de_hoje = ultima == hoje_ny

    us = _dentro_do_horario("US") and barra_de_hoje
    eu = _dentro_do_horario("EU")
    return {
        "abertoUS": us,
        "abertoEU": eu,
        "aberto": us or eu,
        "data": ultima.isoformat() if ultima else None,
        "emCurso": barra_de_hoje and (us or eu),
    }


def estado_indices():
    out = []
    for tkr, nome, regiao in INDICES:
        var, _, _ = variacao_dia(tkr)
        out.append({"ticker": tkr, "nome": nome, "regiao": regiao, "var": var})
    return out


def _buscar_noticias(ticker):
    """O yfinance mudou varias vezes a forma de dar noticias. Tenta por ordem.

    Tickers europeus (FB2A.DE, IXUA.DE) raramente tem noticias proprias, por
    isso tentamos tambem o equivalente americano.
    """
    equivalente = {"FB2A.DE": "META", "IXUA.DE": None}
    tentativas = [ticker]
    eq = equivalente.get(ticker, "nao-mapeado")
    if eq != "nao-mapeado":
        if eq:
            tentativas.append(eq)
    elif "." in ticker:
        tentativas.append(ticker.split(".")[0])

    for t in tentativas:
        try:
            itens = yf.Ticker(t).news or []
            if itens:
                return itens
        except Exception:
            pass
        try:                                   # API de pesquisa (versoes recentes)
            itens = yf.Search(t, news_count=5).news or []
            if itens:
                return itens
        except Exception:
            pass
    return []


# Formas juridicas e palavras demasiado comuns para identificarem a empresa.
# "income" esta aqui por causa da Realty Income: sem isso, qualquer artigo
# sobre "passive income" entrava como noticia da O.
_RUIDO = {
    "inc", "inc.", "corp", "corp.", "corporation", "companies", "company",
    "technologies", "platforms", "plc", "ltd", "the", "group", "holdings",
    "co", "co.", "&", "income", "world", "global", "international", "general",
    "usd", "eur", "etf", "ucits", "acc", "dist", "trust", "fund", "index",
    "american", "stock", "shares", "class", "ordinary",
}


def _palavras_chave(ticker, nome):
    """Como reconheco uma noticia desta empresa so pelo titulo.

    O Yahoo associa muita coisa generica ao ticker ("How Much XRP Do You
    Need" vinha na SoFi). Devolve dois conjuntos:
      * exactas  — o ticker, que no titulo aparece em MAIUSCULAS. Sem isto,
                   a LOW apanhava qualquer frase com a palavra "low".
      * soltas   — palavras do nome, comparadas sem distinguir maiusculas.
    """
    exactas, soltas = set(), set()
    base = (ticker or "").split(".")[0]
    if len(base) >= 2:
        exactas.add(base.upper())
    for p in str(nome or "").replace(",", " ").replace("(", " ").split():
        p = p.strip(".'\"()").lower()
        if p.endswith("'s"):
            p = p[:-2]
        if len(p) >= 4 and p not in _RUIDO:
            soltas.add(p)
    return exactas, soltas


def _relevante(titulo, chaves):
    exactas, soltas = chaves
    if not exactas and not soltas:
        return True                        # sem forma de julgar: deixa passar
    if any(c in titulo for c in exactas):  # case-sensitive, de proposito
        return True
    t = titulo.lower()
    return any(c in t for c in soltas)


def noticias(linhas, max_por_empresa=2, horas=72):
    """Noticias recentes das empresas detidas, mais recentes primeiro.

    `linhas` pode ser uma lista de tickers ou de dicts {ticker, name} — com o
    nome, filtramos as noticias que nao falam da empresa.
    """
    limite = dt.datetime.now() - dt.timedelta(hours=horas)
    out = []
    vistos = set()
    for item in linhas:
        if isinstance(item, dict):
            t = item.get("ticker")
            chaves = _palavras_chave(t, item.get("name") or item.get("nome"))
        else:
            t = item
            chaves = _palavras_chave(t, None)
        itens = _buscar_noticias(t)
        if not itens:
            continue
        contados = 0
        for n in itens:
            # o yfinance mudou de formato: pode vir plano ou dentro de 'content'
            c = n.get("content") if isinstance(n.get("content"), dict) else n
            titulo = c.get("title") or n.get("title")
            if not titulo:
                continue
            if not _relevante(titulo, chaves):
                continue
            if titulo.lower() in vistos:       # a mesma peca em duas empresas
                continue
            ts = n.get("providerPublishTime")
            quando = None
            if ts:
                try:
                    quando = dt.datetime.fromtimestamp(float(ts))
                except Exception:
                    quando = None
            if quando is None:
                pub = c.get("pubDate") or c.get("displayTime")
                if pub:
                    try:
                        quando = dt.datetime.fromisoformat(str(pub).replace("Z", "+00:00"))
                        quando = quando.replace(tzinfo=None)
                    except Exception:
                        quando = None
            if quando and quando < limite:
                continue
            fonte = (c.get("provider") or {}).get("displayName") if isinstance(
                c.get("provider"), dict) else (n.get("publisher") or "")
            link = c.get("canonicalUrl", {}).get("url") if isinstance(
                c.get("canonicalUrl"), dict) else n.get("link")
            out.append({"ticker": t, "titulo": titulo, "fonte": fonte or "",
                        "quando": quando, "link": link})
            vistos.add(titulo.lower())
            contados += 1
            if contados >= max_por_empresa:
                break
    out.sort(key=lambda x: x["quando"] or dt.datetime.min, reverse=True)
    return out


def resumo_texto(var_carteira, impacto, movs, indices, em_curso=False):
    """Uma frase que responde a pergunta principal, sem ter de ler graficos."""
    if var_carteira is None:
        return "Sem dados de variação hoje."
    direcao = "subiu" if impacto >= 0 else "desceu"
    quando = ("hoje, com a sessão a decorrer" if em_curso
              else "no último dia de negociação")
    partes = [f"A carteira {direcao} {abs(var_carteira)*100:.2f}% "
              f"({impacto:+.2f} €) {quando}."]
    if movs:
        melhor, pior = movs[0], movs[-1]
        if melhor["impacto"] > 0:
            partes.append(f"Quem mais puxou: {melhor['ticker']} "
                          f"({melhor['var']*100:+.1f}%, {melhor['impacto']:+.2f} €).")
        if pior["impacto"] < 0:
            partes.append(f"Quem mais travou: {pior['ticker']} "
                          f"({pior['var']*100:+.1f}%, {pior['impacto']:+.2f} €).")
    comvar = [i for i in indices if i["var"] is not None]
    if comvar:
        txt = " · ".join(f"{i['nome']} {i['var']*100:+.2f}%" for i in comvar)
        partes.append(f"Mercado: {txt}.")
    return " ".join(partes)
