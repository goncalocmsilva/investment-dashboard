"""fundamentals.py — historico anual dos fundamentos de uma empresa.

O painel de detalhe mostrava so uma fotografia do presente (margem hoje, ROE
hoje). Isto acrescenta a dimensao que faltava: a TENDENCIA ao longo dos anos.

E o que a Mindset Rule 1 precisa — "vende so por deterioracao do negocio" exige
ver se o negocio esta a melhorar ou a piorar, nao so como esta hoje.

Fonte: demonstracoes financeiras anuais do yfinance (~4 anos).
"""
import yfinance as yf


def _linha(df, *nomes):
    """Procura uma linha nas demonstracoes financeiras, por varios nomes possiveis."""
    if df is None or getattr(df, "empty", True):
        return None
    idx = {str(i).strip().lower(): i for i in df.index}
    for n in nomes:
        k = n.strip().lower()
        if k in idx:
            return df.loc[idx[k]]
    return None


def _serie(linha):
    """[(ano, valor)] em ordem cronologica, sem NaN."""
    if linha is None:
        return []
    out = []
    for ts, v in linha.items():
        try:
            if v != v:          # NaN
                continue
            ano = ts.year if hasattr(ts, "year") else int(str(ts)[:4])
            out.append((ano, float(v)))
        except (TypeError, ValueError, AttributeError):
            continue
    return sorted(out)


def historico(ticker):
    """Devolve dicionario de series anuais prontas a desenhar."""
    t = yf.Ticker(ticker)
    try:
        inc = t.income_stmt
    except Exception:
        inc = None
    try:
        cf = t.cashflow
    except Exception:
        cf = None

    receita = _serie(_linha(inc, "Total Revenue", "Operating Revenue"))
    lucro = _serie(_linha(inc, "Net Income", "Net Income Common Stockholders"))
    bruto = _serie(_linha(inc, "Gross Profit"))
    ebit = _serie(_linha(inc, "EBIT", "Operating Income"))

    fcf = _serie(_linha(cf, "Free Cash Flow"))
    if not fcf:
        ocf = _serie(_linha(cf, "Operating Cash Flow", "Total Cash From Operating Activities"))
        capex = _serie(_linha(cf, "Capital Expenditure", "Capital Expenditures"))
        if ocf and capex:
            d = dict(capex)
            fcf = [(a, v + d.get(a, 0)) for a, v in ocf]   # capex vem negativo

    # margens em % (so quando ha receita para o mesmo ano)
    rec = dict(receita)

    def margem(serie):
        return [(a, v / rec[a]) for a, v in serie if rec.get(a)]

    # dividendo por acao, por ano civil.
    # EXCLUI O ANO CORRENTE: so tem parte dos pagamentos, e apareceria como uma
    # queda que nao existe (a Microsoft parecia ter cortado o dividendo em 2026
    # quando so faltavam trimestres por pagar).
    div_ano = []
    try:
        import datetime as _dt
        ano_atual = _dt.date.today().year
        s = t.dividends
        if s is not None and len(s):
            agg = {}
            for ts, v in s.items():
                ano = ts.year if hasattr(ts, "year") else int(str(ts)[:4])
                if ano < ano_atual:
                    agg[ano] = agg.get(ano, 0) + float(v)
            # ate 10 anos: os dividendos tem historico completo no yfinance,
            # ao contrario das demonstracoes financeiras (limitadas a 4 anos)
            div_ano = sorted(agg.items())[-10:]
    except Exception:
        pass

    return {
        "receita": receita,
        "lucro": lucro,
        "fcf": fcf,
        "margem_bruta": margem(bruto),
        "margem_ebit": margem(ebit),
        "margem_liquida": margem(lucro),
        "dividendo": div_ano,
    }


def tendencia(serie):
    """(variacao total, 'subiu'/'desceu'/'estavel') para a legenda."""
    if not serie or len(serie) < 2:
        return None, "sem dados"
    primeiro, ultimo = serie[0][1], serie[-1][1]
    if primeiro == 0:
        return None, "sem dados"
    var = (ultimo - primeiro) / abs(primeiro)
    if var > 0.05:
        return var, "subiu"
    if var < -0.05:
        return var, "desceu"
    return var, "estavel"
