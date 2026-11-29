"""dividends.py — calendario de dividendos a receber.

Projeta os proximos 12 meses a partir do historico REAL de cada empresa:
pega nos pagamentos dos ultimos 12 meses e repete-os no ano seguinte, com a
quantidade de acoes que tens hoje. Nao e uma garantia — as empresas podem
mudar o valor ou a data — mas e a melhor estimativa possivel com dados publicos.

Retencao na fonte: a XTB retem 15% nos dividendos de acoes americanas.
"""
import datetime as dt

WHT_DEFAULT = 0.15          # retencao na fonte (EUA), como aparece nos teus extratos


def _add_year(d):
    try:
        return d.replace(year=d.year + 1)
    except ValueError:            # 29 de fevereiro
        return d.replace(year=d.year + 1, day=28)


def historico_12m(tkr_obj):
    """Lista de (data, valor_por_acao) dos ultimos 12 meses."""
    try:
        s = tkr_obj.dividends
        if s is None or len(s) == 0:
            return []
        hoje = dt.date.today()
        limite = hoje - dt.timedelta(days=365)
        out = []
        for ts, v in s.items():
            d = ts.date() if hasattr(ts, "date") else ts
            if limite <= d <= hoje:
                out.append((d, float(v)))
        return sorted(out)
    except Exception:
        return []


def frequencia(n_pagamentos):
    return {0: "não paga", 1: "anual", 2: "semestral",
            4: "trimestral", 12: "mensal"}.get(n_pagamentos, f"{n_pagamentos}x/ano")


def dias_de_pagamento(por_ticker):
    """{ticker: dia_do_mes} a partir dos dividendos REAIS do extrato.

    O yfinance da a data EX-DIVIDENDO, nao a data em que o dinheiro entra na
    conta. Sao coisas diferentes e a diferenca e de semanas: a Realty Income
    tem ex-date no inicio do mes e paga sempre a meio. O calendario mostrava a
    ex-date e dizia "quando entra o dinheiro" — estava a mentir por ~15 dias.

    Como o extrato tem as datas de pagamento verdadeiras, usa-se o dia do mes
    que se repete nelas. Com 13 pagamentos da O a cairem todos entre o 13 e o
    15, a mediana e o dia 15, que e exactamente quando ela paga.
    """
    out = {}
    for t, i in (por_ticker or {}).items():
        dias = []
        for d in i.get("dividendos", []):
            try:
                dias.append(dt.date.fromisoformat(d["data"]).day)
            except (ValueError, TypeError, KeyError):
                continue
        if len(dias) >= 2:                 # um pagamento so nao e padrao
            dias.sort()
            out[t] = dias[len(dias) // 2]
    return out


def _com_dia(data, dia):
    """A mesma data, no dia do mes indicado (sem rebentar em meses curtos)."""
    if not dia:
        return data
    ultimo = [31, 29 if data.year % 4 == 0 and (data.year % 100 != 0 or
              data.year % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31,
              30, 31][data.month - 1]
    return data.replace(day=min(dia, ultimo))


def projetar(hist, shares, fx=1.0, wht=WHT_DEFAULT, desde=None, dia_pagamento=None):
    """Projeta os pagamentos do proximo ano a partir do historico.

    hist: [(data, valor_por_acao)] na moeda nativa
    fx:   fator de conversao para EUR (1.0 se ja for EUR)
    desde: inicio da janela. Por defeito o PRIMEIRO DIA DO MES CORRENTE, para
           que o mes atual apareca completo no calendario (senao perdiam-se os
           pagamentos ja ocorridos este mes - ex.: a Realty paga dia 1).
    """
    hoje = dt.date.today()
    if desde is None:
        desde = dt.date(hoje.year, hoje.month, 1)
    fim = _add_year(hoje)
    out = []
    for d, vps in hist:
        # ex-date do ano passado -> ex-date deste ano -> dia em que paga mesmo
        prev = _com_dia(_add_year(d), dia_pagamento)
        if desde <= prev <= fim:
            bruto = vps * shares * fx
            out.append({
                "data": prev,
                "vps": vps,
                "bruto": bruto,
                "imposto": bruto * wht,
                "liquido": bruto * (1 - wht),
                "passado": prev < hoje,
            })
    return sorted(out, key=lambda x: x["data"])


# ---------------------------------------------------------- retencao na fonte
# ATENCAO: a retencao segue o pais da EMPRESA, nao o da bolsa onde esta cotada.
# A tabela vive aqui (modulo leve, sem yfinance) e o dividend_screener importa
# daqui. Antes estava so la, e este modulo aplicava 15% a tudo: funcionava por
# acaso, porque todas as pagadoras da carteira sao americanas, mas bastava uma
# alema (26,375%) ou uma inglesa (0%) para o calendario mentir.
WHT_POR_SUFIXO = {
    ".L": ("Reino Unido", 0.00),
    ".PA": ("Franca", 0.128),
    ".DE": ("Alemanha", 0.26375),
    ".AS": ("Paises Baixos", 0.15),
    ".SW": ("Suica", 0.35),
    ".CO": ("Dinamarca", 0.27),
    ".ST": ("Suecia", 0.30),
    ".MC": ("Espanha", 0.19),
    ".MI": ("Italia", 0.26),
    ".BR": ("Belgica", 0.30),
}

# Empresas americanas cotadas em bolsas europeias: a retencao segue o pais da
# EMPRESA (15%), nao o da bolsa. Acrescenta aqui outras que venhas a ter.
EMPRESAS_US_EM_BOLSA_EUROPEIA = {"FB2A.DE", "MSF.DE", "APC.DE", "AMZ.DE", "NVD.DE"}

# ETFs de acumulacao: reinvestem os dividendos em vez de os distribuir, por
# isso nunca entra dinheiro na conta. Nao e "nao paga" — e outra coisa.
ETFS_ACUMULACAO = {"IXUA.DE"}


def jurisdicao(ticker):
    """(pais, retencao na fonte) a partir do domicilio da empresa."""
    if ticker in EMPRESAS_US_EM_BOLSA_EUROPEIA:
        return "EUA", 0.15
    for suf, (pais, wht) in WHT_POR_SUFIXO.items():
        if ticker.endswith(suf):
            return pais, wht
    return "EUA", WHT_DEFAULT       # tratado Portugal-EUA


_jurisdicao = jurisdicao            # nome antigo, usado internamente


def _fundir_com_reais(projetados, recebidos, extrato_ate):
    """Substitui a projeccao pelo pagamento real, onde ele existe.

    Era esta a queixa: a Realty ja tinha pago e o calendario continuava a
    dizer "vais receber". O que ja aconteceu nao se projecta — le-se.

    Regras:
      * um recebido substitui o projectado do mesmo mes (o valor e a data
        reais ganham sempre);
      * um projectado anterior a data do extrato que nao tem recebido a
        condizer e descartado: se o extrato ja cobria aquele dia e nao ha
        pagamento, e porque nao houve;
      * depois da data do extrato nao se sabe nada, por isso fica a projeccao.
    """
    hoje = dt.date.today()
    por_mes = {(r["data"].year, r["data"].month): r for r in recebidos}
    usados = set()
    out = []

    for p in projetados:
        chave = (p["data"].year, p["data"].month)
        real = por_mes.get(chave)
        if real:
            usados.add(chave)
            out.append({**p, "data": real["data"], "liquido": real["liquido"],
                        "bruto": real["liquido"], "imposto": 0.0,
                        "passado": True, "recebido": True})
        elif extrato_ate and p["data"] <= extrato_ate:
            continue                       # o extrato cobria e nao houve nada
        else:
            out.append({**p, "recebido": False,
                        "passado": p["data"] < hoje})

    # recebidos em meses que a projeccao nao previa (dividendo extra, inicio
    # de posicao) — entram na mesma, senao desapareciam do calendario
    for chave, r in por_mes.items():
        if chave in usados:
            continue
        out.append({"data": r["data"], "vps": None, "bruto": r["liquido"],
                    "imposto": 0.0, "liquido": r["liquido"],
                    "passado": True, "recebido": True})

    return sorted(out, key=lambda x: x["data"])


def recebidos_por_ticker(por_ticker):
    """{ticker: [{data, valor_eur}]} — o que entrou mesmo na conta.

    O extrato agrega varias linhas no mesmo dia (dividendo + ajuste), por isso
    somam-se por data: senao o calendario mostrava dois pagamentos da O no
    mesmo dia, um de 0,46 e outro de 0,01.
    """
    out = {}
    for t, i in (por_ticker or {}).items():
        por_dia = {}
        for d in i.get("dividendos", []):
            try:
                data = dt.date.fromisoformat(d["data"])
                valor = float(d["valor_eur"])
            except (ValueError, TypeError, KeyError):
                continue
            por_dia[data] = por_dia.get(data, 0.0) + valor
        if por_dia:
            out[t] = [{"data": d, "liquido": v} for d, v in sorted(por_dia.items())]
    return out


def calendario(holdings, metas, fetch_ticker, usd_eur=0.873, eur_tickers=(),
               por_ticker=None, extrato_ate=None):
    """Constroi o calendario para todas as posicoes.

    holdings: lista de dicts com 'ticker' e 'shares'
    fetch_ticker: funcao ticker -> objeto yfinance.Ticker
    por_ticker: seccao 'por_ticker' do transactions.json. Com ela, o passado
                deixa de ser projeccao e passa a ser o que foi mesmo recebido.
    extrato_ate: data da ultima importacao. Depois dela nao ha dados reais,
                 por isso volta a valer a projeccao.
    """
    dias = dias_de_pagamento(por_ticker)
    reais = recebidos_por_ticker(por_ticker)
    linhas = []
    for h in holdings:
        t = h.get("ticker")
        shares = h.get("shares") or 0
        fx = 1.0 if t in eur_tickers else usd_eur
        pais, wht = _jurisdicao(t)
        try:
            hist = historico_12m(fetch_ticker(t))
        except Exception:
            hist = []
        pagamentos = projetar(hist, shares, fx, wht=wht,
                              dia_pagamento=dias.get(t))
        pagamentos = _fundir_com_reais(pagamentos, reais.get(t, []), extrato_ate)
        anual_bruto = sum(p["bruto"] for p in pagamentos)
        linhas.append({
            "ticker": t,
            "nome": (metas.get(t) or {}).get("name") or t,
            "shares": shares,
            "n_pagamentos": len(hist),
            "frequencia": frequencia(len(hist)),
            "vps_ano": sum(v for _, v in hist),
            "pais_fiscal": pais,
            "wht": wht,
            "acumulacao": t in ETFS_ACUMULACAO,
            "anual_bruto": anual_bruto,
            "anual_liquido": anual_bruto * (1 - wht),
            "pagamentos": pagamentos,
        })
    return linhas


def por_mes(linhas):
    """Agrega o total liquido esperado por mes (proximos 12 meses)."""
    hoje = dt.date.today()
    meses = []
    d = dt.date(hoje.year, hoje.month, 1)
    for _ in range(12):
        meses.append(d)
        d = dt.date(d.year + (d.month == 12), (d.month % 12) + 1, 1)
    agg = {m: {"liquido": 0.0, "bruto": 0.0, "detalhe": []} for m in meses}
    for l in linhas:
        for p in l["pagamentos"]:
            chave = dt.date(p["data"].year, p["data"].month, 1)
            if chave in agg:
                agg[chave]["liquido"] += p["liquido"]
                agg[chave]["bruto"] += p["bruto"]
                agg[chave]["detalhe"].append({
                    "ticker": l["ticker"], "nome": l["nome"],
                    "data": p["data"], "liquido": p["liquido"], "bruto": p["bruto"],
                    # vps e passado sao precisos no calendario: um para mostrar
                    # quanto rende cada accao, o outro para apagar o que ja caiu
                    "vps": p.get("vps"), "passado": p.get("passado", False),
                    "recebido": p.get("recebido", False),
                })
    for m in agg:
        agg[m]["detalhe"].sort(key=lambda x: x["data"])
    return agg


MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun",
            "jul", "ago", "set", "out", "nov", "dez"]


def rotulo_mes(d):
    return f"{MESES_PT[d.month - 1]}/{str(d.year)[2:]}"
