"""dividend_screener.py — Screener de acoes para o Goncalo (v2).

Puxa dados ao vivo (yfinance) de 50 empresas, calcula os indicadores do teu
framework de analise e pontua cada empresa por DUAS lentes em paralelo:

  * PONT. GROWTH          -> a tua filosofia declarada (dividend growth):
                             payout baixo e bom, tolera multiplos altos.
  * PONT. VALUE/RENDIMENTO -> o teu documento escrito (rendimento/value):
                             payout 30-70%, P/L baixo, P/VPA<1, yield 2-4%.

A mesma empresa vista pelas duas lentes. Verde = melhor, vermelho = pior.

Correr:  .\\.venv\\Scripts\\python dividend_screener.py
Saida:   dividend-screener.xlsx  (3 folhas: Screener / Notas / Criterios)

Os limiares e pesos estao na folha "Criterios" e sao editaveis - muda-os e o
Excel recalcula tudo sozinho.
"""
import datetime as dt
import json
import sys

import yfinance as yf
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------- universo
#
# CRITERIOS DE ENTRADA (para a lista nao depender de quem se lembrou do nome):
#   1. Paga dividendo hoje.
#   2. Tem historial de subidas do dividendo (varios anos consecutivos).
#   3. Empresa grande e estabelecida (large cap).
#   4. Nao cai nas anti-preferencias do Goncalo: moda/retalho de tendencia,
#      meme stocks, pre-receita, crescimento nulo.
#   5. Negociavel na XTB.
#
# NENHUMA empresa e removida por pontuar mal. As "mas" sao necessarias como
# referencia - sem elas nao se sabe o que e uma boa. Remover perdedores de um
# screener e vies de sobrevivencia em miniatura.

TICKERS_US = [
    # Tecnologia / Comunicacoes
    "MSFT", "AAPL", "AVGO", "TXN", "ADP", "ACN", "CSCO", "QCOM", "ADI", "INTU",
    # Pagamentos / Financeiras
    "MA", "V", "JPM", "BLK", "AXP", "SPGI", "MCO", "AON",
    # Saude
    "JNJ", "ABBV", "LLY", "UNH", "ABT", "MRK", "SYK", "BDX",
    # Consumo
    "PG", "KO", "PEP", "COST", "MCD", "WMT", "HD", "LOW", "NKE", "CL", "KMB", "MDLZ",
    # Industriais
    "HON", "UNP", "CAT", "ITW", "EMR", "ROP", "GD", "LMT", "WM", "CTAS",
    # Materiais / Utilities
    "LIN", "NEE",
]

# Reino Unido: SEM retencao na fonte sobre dividendos - vantagem estrutural
# para um investidor portugues a construir rendimento.
TICKERS_UK = [
    "SHEL.L", "AZN.L", "DGE.L", "ULVR.L", "REL.L", "BATS.L", "NG.L",
    "BNZL.L", "CPG.L", "HLMA.L", "SGE.L", "EXPN.L", "LSEG.L",
]

TICKERS_EU = [
    # Franca (12,8%)
    "AI.PA", "SU.PA", "SAN.PA", "TTE.PA",
    # Alemanha (26,375%)
    "SAP.DE", "SIE.DE", "ALV.DE", "DTE.DE",
    # Paises Baixos (15%)
    "ASML.AS", "WKL.AS",
    # Suica (35% - a pior)
    "NESN.SW", "NOVN.SW",
    # Dinamarca / Suecia
    "NOVO-B.CO", "INVE-B.ST",
    # Espanha (19%)
    "IBE.MC",
]

TICKERS = TICKERS_US + TICKERS_UK + TICKERS_EU

# Retencao na fonte sobre dividendos, por sufixo da bolsa.
# A tabela de retencao vive no dividends.py (modulo leve, sem yfinance) para
# haver uma unica fonte de verdade: o calendario e o screener tinham numeros
# diferentes, e o calendario aplicava 15% a tudo.
from dividends import (                                       # noqa: E402
    WHT_POR_SUFIXO, EMPRESAS_US_EM_BOLSA_EUROPEIA, jurisdicao,
)

# ------------------------------------------------- colunas da folha Screener
# (cabecalho, chave, formato, largura)
COLS = [
    ("Ticker", "ticker", None, 10),
    ("Empresa", "nome", None, 26),
    ("Setor", "setor", None, 18),
    ("Tipo", "tipo", None, 11),
    ("Pais", "pais", None, 13),
    ("Retencao", "wht", '0.0%', 10),
    ("Moeda", "moeda", None, 8),
    ("Preco", "preco", '#,##0.00', 10),
    # --- Dividendo
    ("Div Yield", "yield", '0.00%', 10),
    ("Payout", "payout", '0.0%', 9),
    ("Anos sub.", "streak", '0', 9),
    ("CAGR Div 5a", "cagr5", '0.0%', 12),
    # --- Rentabilidade
    ("Marg. Bruta", "gm", '0.0%', 11),
    ("Marg. EBITDA", "em", '0.0%', 12),
    ("Marg. Liq.", "nm", '0.0%', 10),
    ("ROE", "roe", '0.0%', 9),
    ("ROA", "roa", '0.0%', 9),
    ("ROIC aprox.", "roic", '0.0%', 11),
    # --- Crescimento
    ("Cresc. Receita", "rev", '0.0%', 13),
    ("Cresc. Lucros", "earn", '0.0%', 13),
    ("EPS", "eps", '#,##0.00', 9),
    ("FCF (M)", "fcf", '#,##0', 11),
    ("FCF tend.", "fcftrend", '0.0%', 10),
    # --- Divida
    ("DivLiq/EBITDA", "nde", '0.00', 13),
    ("Divida/CP", "de", '0.00', 10),
    ("Liquidez Corr.", "cr", '0.00', 13),
    # --- Valorizacao
    ("PE", "pe", '0.0"x"', 8),
    ("P/FCF", "pfcf", '0.0"x"', 9),
    ("P/VPA", "pb", '0.0"x"', 9),
    # --- Acionista
    ("Buyback 1a", "buyback", '0.0%', 11),
    ("% Insiders", "ins", '0.0%', 10),
]
KEY_COL = {k: i + 1 for i, (_, k, _, _) in enumerate(COLS)}   # chave -> indice
NDATA = len(COLS)
C_GROWTH = NDATA + 1        # PONT. GROWTH
C_GAVAL = NDATA + 2
C_VALUE = NDATA + 3         # PONT. VALUE
C_VAVAL = NDATA + 4

GROWTH_FACTORS = [
    "Cresc. dividendo (CAGR 5a)", "Anos consecutivos de subidas",
    "Payout (baixo = margem p/ crescer)", "Yield na zona certa",
    "Cresc. da receita", "Qualidade (ROIC)", "Divida (DivLiq/EBITDA)",
    "Valorizacao (PE)", "Buyback (recompra de acoes)",
]
VALUE_FACTORS = [
    "Yield (2-4% ideal)", "Payout (30-70% ideal)", "P/L baixo",
    "P/VPA baixo", "P/FCF baixo", "Divida (DivLiq/EBITDA)",
    "Liquidez corrente",
]

# ---------------------------------------------------------------- helpers


def _f(v):
    """Converte para float real. Rejeita complexos, NaN e infinitos."""
    try:
        if v is None or isinstance(v, complex):
            return None
        v = float(v)
        if v != v or v in (float("inf"), float("-inf")):   # NaN / inf
            return None
        return v
    except (TypeError, ValueError):
        return None


def _safe(v):
    """Ultima barreira antes de escrever no Excel: so texto, numero ou vazio."""
    if v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, float):
        return v if (v == v and v not in (float("inf"), float("-inf"))) else None
    return _f(v)


def compute_yield(info, price):
    """Yield anual como fracao (0.0113 = 1,13%).

    O campo 'dividendYield' do yfinance vem em PERCENTAGEM (1.13 = 1,13%), o que
    torna ambiguos os valores abaixo de 1 (0.79 e 0,79%, nao 79%). Por isso
    calculamos a partir do dividendo por acao / preco, que nao tem ambiguidade.
    """
    rate = _f(info.get("dividendRate")) or _f(info.get("trailingAnnualDividendRate"))
    price = _f(price) or _f(info.get("currentPrice")) or _f(info.get("regularMarketPrice"))

    # O campo dividendYield do yfinance vem SEMPRE em percentagem:
    # 0.28 = 0,28% (Meta), 1.13 = 1,13% (Honeywell), 5.20 = 5,20% (Realty).
    # Tem de ser dividido por 100 ANTES de servir de comparacao - foi por nao
    # o fazer que a Meta apareceu com 28% de yield.
    dy_raw = _f(info.get("dividendYield"))
    dy = (dy_raw / 100.0) if dy_raw is not None else None

    if rate and price and price > 0:
        y = rate / price
        # GUARDA DE UNIDADES: as acoes de Londres (.L) cotam em PENCE e o
        # dividendo as vezes vem em libras -> o calculo sairia 100x errado.
        # So desconfiamos do calculo se ele se afastar MUITO do campo ja
        # normalizado (fator 5), que e o tamanho de um erro de unidades.
        if dy and dy > 0 and (y / dy > 5 or dy / y > 5):
            return dy
        if y > 0.25:              # yield acima de 25% nao existe
            return dy
        return y
    return dy


def dividend_stats(tkr):
    """Anos consecutivos de subida e CAGR 5a, do historico real."""
    try:
        s = tkr.dividends
        if s is None or len(s) == 0:
            return 0, None
        by_year = s.groupby(s.index.year).sum()
        by_year = by_year[by_year.index < dt.date.today().year]
        if len(by_year) < 2:
            return 0, None
        vals = list(by_year.values)
        streak = 0
        for i in range(len(vals) - 1, 0, -1):
            if vals[i] > vals[i - 1] * 1.001:
                streak += 1
            else:
                break
        n = min(5, len(vals) - 1)
        cagr = None
        if n >= 2 and vals[-1 - n] > 0:
            cagr = (vals[-1] / vals[-1 - n]) ** (1 / n) - 1
        return streak, cagr
    except Exception:
        return 0, None


def _row(df, *names):
    """Procura uma linha num DataFrame de demonstracoes financeiras."""
    if df is None or df.empty:
        return None
    idx = {str(i).strip().lower(): i for i in df.index}
    for n in names:
        k = n.strip().lower()
        if k in idx:
            return df.loc[idx[k]]
    return None


def fcf_trend(tkr):
    """Crescimento do Free Cash Flow ao longo dos anos disponiveis."""
    try:
        cf = tkr.cashflow
        serie = _row(cf, "Free Cash Flow")
        if serie is None:
            ocf = _row(cf, "Operating Cash Flow", "Total Cash From Operating Activities")
            capex = _row(cf, "Capital Expenditure", "Capital Expenditures")
            if ocf is None or capex is None:
                return None
            serie = ocf + capex          # capex vem negativo
        vals = [float(v) for v in serie.values if v == v]   # remove NaN
        vals = list(reversed(vals))                          # cronologico
        if len(vals) < 2:
            return None
        # So calculamos quando AMBOS os extremos sao positivos. Se o FCF
        # atravessou o zero, qualquer percentagem seria lixo (foi assim que
        # a National Grid apareceu com -45.866%). Melhor "sem dados" do que
        # um numero absurdo que parece informacao.
        if vals[0] > 0 and vals[-1] > 0:
            n = len(vals) - 1
            cagr = (vals[-1] / vals[0]) ** (1 / n) - 1
            return cagr if abs(cagr) <= 2.0 else None     # >200%/ano = implausivel
        return None
    except Exception:
        return None


def buyback_1y(tkr):
    """Variacao do numero de acoes no ultimo ano (negativo = recompra)."""
    try:
        bs = tkr.balance_sheet
        serie = _row(bs, "Ordinary Shares Number", "Share Issued", "Common Stock Shares Outstanding")
        if serie is None:
            return None
        vals = [float(v) for v in serie.values if v == v]
        if len(vals) < 2 or vals[1] == 0:
            return None
        return vals[0] / vals[1] - 1        # [0] = mais recente
    except Exception:
        return None


def fetch(ticker):
    t = yf.Ticker(ticker)
    try:
        info = t.info or {}
    except Exception:
        info = {}

    streak, cagr = dividend_stats(t)
    mcap = _f(info.get("marketCap"))
    fcf = _f(info.get("freeCashflow"))
    ebitda = _f(info.get("ebitda"))
    debt = _f(info.get("totalDebt"))
    cash = _f(info.get("totalCash"))
    shares = _f(info.get("sharesOutstanding"))
    book_ps = _f(info.get("bookValue"))
    net_inc = _f(info.get("netIncomeToCommon"))

    # ROIC aproximado = lucro liquido / (divida total + capital proprio)
    roic = None
    if net_inc is not None and shares and book_ps:
        equity = book_ps * shares
        base = (debt or 0) + equity
        if base > 0:
            roic = net_inc / base

    nde = None
    if ebitda and ebitda > 0 and debt is not None:
        nde = (debt - (cash or 0)) / ebitda

    de = _f(info.get("debtToEquity"))
    de = de / 100.0 if de is not None else None

    pfcf = (mcap / fcf) if (mcap and fcf and fcf > 0) else None
    if pfcf is not None and pfcf > 200:
        pfcf = None        # valor pontual distorcido (ex.: Air Liquide a 442x)

    pais, wht = jurisdicao(ticker)
    moeda = info.get("currency") or "?"
    if str(moeda).upper() == "GBP" and ticker.endswith(".L"):
        moeda = "GBp"       # Londres cota em pence

    return {
        "ticker": ticker,
        "nome": info.get("longName") or info.get("shortName") or ticker,
        "setor": info.get("sector") or "-",
        "tipo": {"EQUITY": "Acao", "ETF": "ETF", "MUTUALFUND": "Fundo"}.get(
            str(info.get("quoteType") or "").upper(), info.get("quoteType") or "-"),
        "pais": pais,
        "wht": wht,
        "moeda": moeda,
        "preco": _f(info.get("currentPrice") or info.get("regularMarketPrice")),
        "yield": compute_yield(info, info.get("currentPrice") or info.get("regularMarketPrice")),
        "payout": _f(info.get("payoutRatio")),
        "streak": streak,
        "cagr5": cagr,
        "gm": _f(info.get("grossMargins")),
        "em": _f(info.get("ebitdaMargins")),
        "nm": _f(info.get("profitMargins")),
        "roe": _f(info.get("returnOnEquity")),
        "roa": _f(info.get("returnOnAssets")),
        "roic": roic,
        "rev": _f(info.get("revenueGrowth")),
        "earn": _f(info.get("earningsGrowth")),
        "eps": _f(info.get("trailingEps")),
        "fcf": (fcf / 1e6) if fcf else None,
        "fcftrend": fcf_trend(t),
        "nde": nde,
        "de": de,
        "cr": _f(info.get("currentRatio")),
        "pe": _f(info.get("trailingPE")),
        "pfcf": pfcf,
        "pb": _f(info.get("priceToBook")),
        "buyback": buyback_1y(t),
        "ins": _f(info.get("heldPercentInsiders")),
    }


# ---------------------------------------------------------------- estilos
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HDR_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=9)
BODY = Font(name="Arial", size=9)
INPUT_FONT = Font(name="Arial", size=10, color="0000FF")
YELLOW = PatternFill("solid", fgColor="FFFF00")
BLOCKS = [   # (primeira col, ultima col, titulo, cor)
    (1, 5, "IDENTIFICACAO", "44546A"),
    (6, 8, "FISCAL / MOEDA", "7F3E2A"),
    (9, 12, "DIVIDENDO", "1F6F43"),
    (13, 18, "RENTABILIDADE", "1F3864"),
    (19, 23, "CRESCIMENTO", "7B3F00"),
    (24, 26, "DIVIDA", "833C00"),
    (27, 29, "VALORIZACAO", "5B2C6F"),
    (30, 31, "ACIONISTA", "2E5D6B"),
]


def build(rows, path="dividend-screener.xlsx"):
    wb = Workbook()
    cr = wb.active
    cr.title = "Criterios"
    ws = wb.create_sheet("Screener")
    nt = wb.create_sheet("Notas")

    # =============================================== folha Criterios
    cr["A1"] = "Criterios, limiares e pesos - EDITAVEIS (amarelo). O Screener recalcula sozinho."
    cr["A1"].font = Font(name="Arial", bold=True, size=12)

    def put(row, label, value, note):
        cr.cell(row, 1, label).font = Font(name="Arial", size=10)
        c = cr.cell(row, 2, value)
        c.font = INPUT_FONT
        c.fill = YELLOW
        cr.cell(row, 3, note).font = Font(name="Arial", size=9, italic=True)

    cr["A3"] = "LENTE 1 - GROWTH (a tua filosofia: dividend growth)"
    cr["A3"].font = Font(name="Arial", bold=True, size=11, color="1F6F43")
    put(4, "CAGR dividendo alvo (5a)", 0.12, "CAGR igual/acima = nota maxima")
    put(5, "Anos de subidas alvo", 20, "Anos consecutivos para nota maxima")
    put(6, "Payout ideal max. (growth)", 0.40, "Abaixo disto = nota maxima (margem p/ crescer)")
    put(7, "Yield ideal min.", 0.005, "0,5% - abaixo disto quase nao ha dividendo")
    put(8, "Yield ideal max.", 0.030, "3% - acima disto cheira a yield trap")
    put(9, "Cresc. receita alvo", 0.10, "10% a/a = nota maxima")
    put(10, "ROIC alvo", 0.15, "15% = nota maxima (qualidade do negocio)")
    put(11, "DivLiq/EBITDA max.", 3.0, "Acima disto = nota zero")
    put(12, "PE maximo tolerado", 40, "PE igual/acima disto = nota zero")
    put(13, "Buyback alvo (reducao anual)", 0.03, "-3% de acoes por ano = nota maxima")

    cr["A15"] = "LENTE 2 - VALUE / RENDIMENTO (o teu documento escrito)"
    cr["A15"].font = Font(name="Arial", bold=True, size=11, color="833C00")
    put(16, "Yield ideal min. (rendimento)", 0.02, "2%")
    put(17, "Yield ideal max. (rendimento)", 0.04, "4% (REITs ate 7% - ajusta se quiseres)")
    put(18, "Payout ideal min.", 0.30, "30%")
    put(19, "Payout ideal max.", 0.70, "70%")
    put(20, "P/L alvo", 10, "P/L <= isto = nota maxima")
    put(21, "P/VPA alvo", 1.0, "P/VPA <= isto = nota maxima")
    put(22, "P/FCF alvo", 15, "P/FCF <= isto = nota maxima (mais baixo = mais barato)")
    put(23, "Liquidez corrente alvo", 1.5, ">= isto = nota maxima")

    cr["A25"] = "PESOS - lente GROWTH"
    cr["A25"].font = Font(name="Arial", bold=True, size=11, color="1F6F43")
    gw = [25, 15, 10, 10, 10, 10, 8, 7, 5]
    for i, (name, w) in enumerate(zip(GROWTH_FACTORS, gw)):
        cr.cell(26 + i, 1, f"G{i+1}. {name}").font = Font(name="Arial", size=10)
        c = cr.cell(26 + i, 2, w)
        c.font = INPUT_FONT
        c.fill = YELLOW
    cr.cell(35, 1, "TOTAL pesos growth").font = Font(name="Arial", bold=True, size=10)
    cr["B35"] = "=SUM(B26:B34)"
    cr["B35"].font = Font(name="Arial", bold=True, size=10)

    cr["A37"] = "PESOS - lente VALUE / RENDIMENTO"
    cr["A37"].font = Font(name="Arial", bold=True, size=11, color="833C00")
    vw = [25, 15, 20, 10, 15, 10, 5]
    for i, (name, w) in enumerate(zip(VALUE_FACTORS, vw)):
        cr.cell(38 + i, 1, f"V{i+1}. {name}").font = Font(name="Arial", size=10)
        c = cr.cell(38 + i, 2, w)
        c.font = INPUT_FONT
        c.fill = YELLOW
    cr.cell(45, 1, "TOTAL pesos value").font = Font(name="Arial", bold=True, size=10)
    cr["B45"] = "=SUM(B38:B44)"
    cr["B45"].font = Font(name="Arial", bold=True, size=10)

    # copias horizontais (o SUMPRODUCT precisa de LINHA, nao coluna)
    cr["A47"] = "Copias horizontais dos pesos - uso interno, nao editar"
    cr["A47"].font = Font(name="Arial", size=9, italic=True)
    for k in range(9):
        cr.cell(48, 2 + k, f"=B{26+k}").font = Font(name="Arial", size=9)
    for k in range(7):
        cr.cell(49, 2 + k, f"=B{38+k}").font = Font(name="Arial", size=9)

    cr["A57"] = "CRITERIOS DE ENTRADA NA LISTA (porque esta aqui cada empresa)"
    cr["A57"].font = Font(name="Arial", bold=True, size=11, color="44546A")
    criterios = [
        "1. Paga dividendo hoje.",
        "2. Tem historial de subidas do dividendo (varios anos consecutivos).",
        "3. Empresa grande e estabelecida (large cap).",
        "4. Nao cai nas anti-preferencias: moda/retalho de tendencia, meme stocks, pre-receita, crescimento nulo.",
        "5. Negociavel na XTB.",
        "",
        "NENHUMA empresa e removida por pontuar mal. As 'mas' servem de referencia -",
        "sem elas nao se sabe o que e uma boa. Remover perdedores e vies de sobrevivencia.",
    ]
    for i, t in enumerate(criterios, start=58):
        cr.cell(i, 1, t).font = Font(name="Arial", size=9,
                                     italic=t.startswith("NENHUMA") or t.startswith("sem elas"))

    cr["A86"] = "AJUSTES POR SETOR (o que a pontuacao ja tem em conta)"
    cr["A86"].font = Font(name="Arial", bold=True, size=11, color="1F3864")
    ajustes = [
        "Bancos e seguradoras (Financial Services): o racio Divida Liquida/EBITDA nao se aplica",
        "   - a divida e a materia-prima do negocio. Nota neutra (5) em vez de premio ou castigo.",
        "REITs (Real Estate): o payout sobre LUCRO nao diz nada - as amortizacoes contabilisticas",
        "   dos imoveis esmagam o lucro. Nota neutra. O que conta e o payout sobre FFO/AFFO,",
        "   que tens de ver no site da empresa (o Yahoo nao o da).",
        "REITs: yield saudavel e 4-7% (nao 2-4%) e divida 5-6x EBITDA e normal no setor.",
        "",
        "DADOS QUE SAO DESCARTADOS EM VEZ DE MOSTRADOS ERRADOS:",
        "   - Tendencia do FCF quando o free cash flow atravessa o zero (dava -45.866% na National Grid).",
        "   - Tendencia do FCF acima de 200%/ano (implausivel).",
        "   - P/FCF acima de 200x (valor pontual distorcido, como os 442x da Air Liquide).",
        "Campo vazio significa 'sem dados fiaveis', nao 'zero'.",
    ]
    for i, t in enumerate(ajustes, start=87):
        cr.cell(i, 1, t).font = Font(name="Arial", size=9,
                                     bold=t.startswith("DADOS QUE"))

    cr["A68"] = "RETENCAO NA FONTE SOBRE DIVIDENDOS (por pais da empresa)"
    cr["A68"].font = Font(name="Arial", bold=True, size=11, color="7F3E2A")
    linhas_wht = [
        ("Reino Unido", 0.00, "Nao retem nada - vantagem para quem constroi rendimento"),
        ("Franca", 0.128, ""),
        ("EUA", 0.15, "O que pagas hoje em todas as tuas posicoes"),
        ("Paises Baixos", 0.15, ""),
        ("Espanha", 0.19, ""),
        ("Alemanha", 0.26375, ""),
        ("Italia", 0.26, ""),
        ("Dinamarca", 0.27, ""),
        ("Suecia", 0.30, ""),
        ("Belgica", 0.30, ""),
        ("Suica", 0.35, "A pior - parte pode ser reclamada, mas da trabalho"),
    ]
    cr.cell(69, 1, "Pais").font = Font(name="Arial", bold=True, size=10)
    cr.cell(69, 2, "Retencao").font = Font(name="Arial", bold=True, size=10)
    for i, (p, w, nota) in enumerate(linhas_wht, start=70):
        cr.cell(i, 1, p).font = Font(name="Arial", size=9)
        c = cr.cell(i, 2, w)
        c.number_format = '0.0%'
        c.font = Font(name="Arial", size=9)
        cr.cell(i, 3, nota).font = Font(name="Arial", size=9, italic=True)
    cr.cell(82, 1, "Isto e a retencao no pais de origem. Em Portugal ha ainda imposto a pagar "
                   "(taxa liberatoria de 28% ou englobamento) e a retencao estrangeira pode dar "
                   "credito de imposto - confirma com a AT ou um contabilista.").font = \
        Font(name="Arial", size=9, italic=True, bold=True)
    cr.cell(83, 1, "ATENCAO: a retencao segue o pais da EMPRESA, nao o da bolsa. A Meta cotada "
                   "em Frankfurt (FB2A.DE) continua a ser americana -> 15%.").font = \
        Font(name="Arial", size=9, italic=True)
    cr.cell(84, 1, "ACOES DE LONDRES (.L) COTAM EM PENCE (GBp), nao em libras. A coluna "
                   "'Moeda' avisa-te. Precos e EPS estao nessa unidade.").font = \
        Font(name="Arial", size=9, italic=True)

    cr["A51"] = "Fonte: Yahoo Finance via yfinance, dados de " + dt.date.today().isoformat()
    cr["A52"] = ("Anos de subidas, CAGR do dividendo, tendencia do FCF e buyback sao calculados "
                 "do historico real (podem divergir de listas oficiais).")
    cr["A53"] = ("ROIC e APROXIMADO: lucro liquido / (divida total + capital proprio). "
                 "Nao substitui o calculo com NOPAT e capital investido.")
    cr["A54"] = ("MOAT e integridade da gestao NAO sao automatizaveis - ficam para o teu "
                 "checklist de 5 perguntas. '% Insiders' e o proxy possivel.")
    cr["A55"] = "Isto e um FILTRO, nao uma recomendacao."
    for r in range(51, 56):
        cr.cell(r, 1).font = Font(name="Arial", size=9, italic=(r < 55), bold=(r == 55))
    cr.column_dimensions["A"].width = 38
    cr.column_dimensions["B"].width = 12
    cr.column_dimensions["C"].width = 58

    # =============================================== folha Screener
    for c1, c2, titulo, cor in BLOCKS:
        ws.merge_cells(start_row=1, start_column=c1, end_row=1, end_column=c2)
        cell = ws.cell(1, c1, titulo)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=9)
        cell.fill = PatternFill("solid", fgColor=cor)
        cell.alignment = Alignment(horizontal="center")
    for c, cor, titulo in ((C_GROWTH, "1F6F43", "LENTE GROWTH"), (C_VALUE, "833C00", "LENTE VALUE")):
        ws.merge_cells(start_row=1, start_column=c, end_row=1, end_column=c + 1)
        cell = ws.cell(1, c, titulo)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=9)
        cell.fill = PatternFill("solid", fgColor=cor)
        cell.alignment = Alignment(horizontal="center")

    heads = [h for h, _, _, _ in COLS] + ["PONT. GROWTH", "Avaliacao", "PONT. VALUE", "Avaliacao"]
    for j, h in enumerate(heads, 1):
        c = ws.cell(2, j, h)
        c.font = HDR_FONT
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.freeze_panes = "D3"

    for i, r in enumerate(rows, start=3):
        for j, (_, key, fmt, _) in enumerate(COLS, start=1):
            c = ws.cell(i, j, _safe(r.get(key)))
            c.font = BODY
            c.border = BORDER
            if fmt:
                c.number_format = fmt
        gsum = "SUMPRODUCT(Notas!B{r}:J{r},Criterios!$B$48:$J$48)/Criterios!$B$35*10".format(r=i)
        vsum = "SUMPRODUCT(Notas!K{r}:Q{r},Criterios!$B$49:$H$49)/Criterios!$B$45*10".format(r=i)
        ws.cell(i, C_GROWTH, f"=IFERROR(ROUND({gsum},1),0)")
        ws.cell(i, C_VALUE, f"=IFERROR(ROUND({vsum},1),0)")
        for cc, letter in ((C_GAVAL, get_column_letter(C_GROWTH)), (C_VAVAL, get_column_letter(C_VALUE))):
            ws.cell(i, cc, (
                f'=IF({letter}{i}>=75,"Forte",IF({letter}{i}>=60,"Bom",'
                f'IF({letter}{i}>=45,"Medio",IF({letter}{i}>=30,"Fraco","Nao encaixa"))))'
            ))
        for cc in (C_GROWTH, C_GAVAL, C_VALUE, C_VAVAL):
            cell = ws.cell(i, cc)
            cell.font = Font(name="Arial", size=9, bold=(cc in (C_GROWTH, C_VALUE)))
            cell.border = BORDER
            if cc in (C_GROWTH, C_VALUE):
                cell.number_format = '0.0'

    last = len(rows) + 2
    for j, (_, _, _, w) in enumerate(COLS, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    for c in (C_GROWTH, C_VALUE):
        ws.column_dimensions[get_column_letter(c)].width = 13
    for c in (C_GAVAL, C_VAVAL):
        ws.column_dimensions[get_column_letter(c)].width = 12

    scale = lambda: ColorScaleRule(
        start_type="min", start_color="F8696B",
        mid_type="percentile", mid_value=50, mid_color="FFEB84",
        end_type="max", end_color="63BE7B")
    for c in (C_GROWTH, C_GAVAL, C_VALUE, C_VAVAL):
        L = get_column_letter(c)
        ws.conditional_formatting.add(f"{L}3:{L}{last}", scale())

    n = last + 2
    ws.cell(n, 1, "Fonte: Yahoo Finance (yfinance), " + dt.date.today().isoformat() +
            ". Sub-notas detalhadas na folha 'Notas'. Limiares e pesos na folha 'Criterios'.")
    ws.cell(n + 1, 1, "FILTRO, nao recomendacao. Passa sempre os candidatos pelo checklist de 5 perguntas "
                      "(investor-os/checklist-pre-compra.md). MOAT e gestao nao sao automatizaveis.")
    ws.cell(n, 1).font = Font(name="Arial", size=9, italic=True)
    ws.cell(n + 1, 1).font = Font(name="Arial", size=9, bold=True, italic=True)

    # =============================================== folha Notas (sub-notas 0-10)
    nt.cell(1, 1, "Sub-notas 0-10 calculadas a partir da folha Screener e dos limiares de Criterios")
    nt.cell(1, 1).font = Font(name="Arial", bold=True, size=11)
    nheads = ["Ticker"] + [f"G{i+1}" for i in range(9)] + [f"V{i+1}" for i in range(7)]
    for j, h in enumerate(nheads, 1):
        c = nt.cell(2, j, h)
        c.font = HDR_FONT
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.alignment = Alignment(horizontal="center")
        c.border = BORDER
    for j, name in enumerate(GROWTH_FACTORS, start=2):
        nt.cell(3 + len(rows) + 1, 1, "")           # placeholder
    # legenda por baixo
    for j, name in enumerate(GROWTH_FACTORS):
        nt.cell(len(rows) + 5 + j, 1, f"G{j+1} = {name}").font = Font(name="Arial", size=9, italic=True)
    for j, name in enumerate(VALUE_FACTORS):
        nt.cell(len(rows) + 5 + len(GROWTH_FACTORS) + j, 1,
                f"V{j+1} = {name}").font = Font(name="Arial", size=9, italic=True)
    nt.column_dimensions["A"].width = 34

    S = "Screener!"
    K = "Criterios!"

    def col(key, i):
        return f"{S}{get_column_letter(KEY_COL[key])}{i}"

    def setor(i):
        return f"{S}{get_column_letter(KEY_COL['setor'])}{i}"

    def e_financeira(i):
        return f'OR({setor(i)}="Financial Services",{setor(i)}="Banks")'

    def e_reit(i):
        return f'{setor(i)}="Real Estate"'

    for idx, r in enumerate(rows):
        i = idx + 3                      # linha correspondente no Screener
        nt.cell(i, 1, r["ticker"]).font = BODY
        y, po = col("yield", i), col("payout", i)
        f = {
            # --- GROWTH
            2: f"=IFERROR(MIN(10,MAX(0,{col('cagr5',i)}/{K}$B$4*10)),0)",
            3: f"=IFERROR(MIN(10,MAX(0,{col('streak',i)}/{K}$B$5*10)),0)",
            # payout: num REIT o payout sobre LUCRO nao diz nada (amortizacoes
            # contabilisticas esmagam o lucro) -> nota neutra em vez de penalizar
            4: (f"=IFERROR(IF({e_reit(i)},5,"
                f"IF({po}<=0,0,IF({po}<={K}$B$6,10,"
                f"MAX(0,10-({po}-{K}$B$6)/0.5*10)))),0)"),
            5: (f"=IFERROR(IF({y}<=0,0,IF(AND({y}>={K}$B$7,{y}<={K}$B$8),10,"
                f"IF({y}<{K}$B$7,{y}/{K}$B$7*10,MAX(0,10-({y}-{K}$B$8)/0.02*10)))),0)"),
            6: f"=IFERROR(MIN(10,MAX(0,{col('rev',i)}/{K}$B$9*10)),0)",
            7: f"=IFERROR(MIN(10,MAX(0,{col('roic',i)}/{K}$B$10*10)),0)",
            # divida: em bancos/seguradoras o racio nao significa nada (a divida
            # e a materia-prima). Em REITs, 5-6x e o normal do setor -> limiar a dobrar.
            8: (f"=IFERROR(IF({e_financeira(i)},5,"
                f"IF(NOT(ISNUMBER({col('nde',i)})),5,"
                f"IF({col('nde',i)}<=0,10,"
                f"MAX(0,10-{col('nde',i)}/(IF({e_reit(i)},{K}$B$11*2,{K}$B$11))*10)))),5)"),
            9: (f"=IFERROR(IF({col('pe',i)}<=0,0,"
                f"MIN(10,MAX(0,({K}$B$12-{col('pe',i)})/{K}$B$12*10))),0)"),
            10: (f"=IFERROR(IF({col('buyback',i)}>=0,0,"
                 f"MIN(10,-{col('buyback',i)}/{K}$B$13*10)),0)"),
            # --- VALUE / RENDIMENTO
            # yield (lente rendimento): num REIT a banda saudavel e 4-7%, nao 2-4%
            11: (f"=IFERROR(IF({y}<=0,0,"
                 f"IF(AND({y}>=IF({e_reit(i)},0.04,{K}$B$16),{y}<=IF({e_reit(i)},0.07,{K}$B$17)),10,"
                 f"IF({y}<IF({e_reit(i)},0.04,{K}$B$16),{y}/IF({e_reit(i)},0.04,{K}$B$16)*10,"
                 f"MAX(0,10-({y}-IF({e_reit(i)},0.07,{K}$B$17))/0.04*10)))),0)"),
            12: (f"=IFERROR(IF({e_reit(i)},5,"
                 f"IF({po}<=0,0,IF(AND({po}>={K}$B$18,{po}<={K}$B$19),10,"
                 f"IF({po}<{K}$B$18,{po}/{K}$B$18*10,MAX(0,10-({po}-{K}$B$19)/0.3*10))))),0)"),
            13: (f"=IFERROR(IF({col('pe',i)}<=0,0,IF({col('pe',i)}<={K}$B$20,10,"
                 f"MAX(0,10-({col('pe',i)}-{K}$B$20)/{K}$B$20*5))),0)"),
            14: (f"=IFERROR(IF({col('pb',i)}<=0,0,IF({col('pb',i)}<={K}$B$21,10,"
                 f"MAX(0,10-({col('pb',i)}-{K}$B$21)/{K}$B$21*3))),0)"),
            15: (f"=IFERROR(IF({col('pfcf',i)}<=0,0,IF({col('pfcf',i)}<={K}$B$22,10,"
                 f"MAX(0,10-({col('pfcf',i)}-{K}$B$22)/{K}$B$22*5))),0)"),
            16: (f"=IFERROR(IF({e_financeira(i)},5,"
                 f"IF(NOT(ISNUMBER({col('nde',i)})),5,"
                 f"IF({col('nde',i)}<=0,10,"
                 f"MAX(0,10-{col('nde',i)}/(IF({e_reit(i)},{K}$B$11*2,{K}$B$11))*10)))),5)"),
            17: (f"=IFERROR(IF(NOT(ISNUMBER({col('cr',i)})),0,"
                 f"MIN(10,{col('cr',i)}/{K}$B$23*10)),0)"),
        }
        for j, formula in f.items():
            c = nt.cell(i, j, formula)
            c.font = BODY
            c.number_format = '0.0'
            c.border = BORDER

    try:
        wb.save(path)
    except PermissionError:
        # ficheiro aberto no Excel -> grava com data/hora em vez de rebentar
        alt = path.replace(".xlsx", "") + dt.datetime.now().strftime("_%Y%m%d_%H%M") + ".xlsx"
        wb.save(alt)
        print(f"\n!! '{path}' esta aberto no Excel (nao deu para gravar por cima).")
        print(f"   Gravei em '{alt}'. Fecha o Excel e podes apagar o antigo.")
        return alt
    return path


CACHE = "screener_data.json"


def main():
    offline = "--offline" in sys.argv
    if offline:
        try:
            with open(CACHE, "r", encoding="utf-8") as fh:
                rows = json.load(fh)
            print(f"Modo offline: {len(rows)} empresas lidas de {CACHE}")
        except Exception as e:
            print("Nao consegui ler a cache:", e)
            sys.exit(1)
    else:
        rows = []
        for i, t in enumerate(TICKERS, 1):
            print(f"[{i:2}/{len(TICKERS)}] {t} ...", end=" ", flush=True)
            try:
                r = fetch(t)
                rows.append(r)
                yd = r["yield"]
                print(f"ok (yield {yd*100:.2f}%" if yd else "ok (sem dividendo",
                      f", anos {r['streak']})")
            except Exception as e:
                print("FALHOU:", e)
        if not rows:
            print("Nenhum dado obtido. Verifica a ligacao a internet.")
            sys.exit(1)
        try:                      # guarda para poderes reconstruir sem refazer tudo
            with open(CACHE, "w", encoding="utf-8") as fh:
                json.dump(rows, fh, ensure_ascii=False, indent=1)
            print(f"\nDados guardados em {CACHE} (usa --offline para reconstruir sem esperar)")
        except Exception:
            pass

    path = build(rows)
    print(f"\nFicheiro criado: {path}  ({len(rows)} empresas)")
    print("Ordena pela coluna PONT. GROWTH (verde = melhor encaixe na tua filosofia).")
    print("A coluna PONT. VALUE mostra a mesma empresa pela lente do teu documento escrito.")


if __name__ == "__main__":
    main()
