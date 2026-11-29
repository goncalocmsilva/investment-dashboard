"""benchmark.py — a tua carteira contra um indice comprado as cegas.

A pergunta que responde: se cada euro que depositaste na XTB tivesse ido
simplesmente para um ETF mundial, em vez de teres escolhido acoes, onde
estarias hoje?

Metodo: usa os DEPOSITOS e LEVANTAMENTOS reais (transactions.json) como
fluxos de caixa e simula compra/venda do ETF nas mesmas datas. E a comparacao
honesta, porque respeita o timing do teu dinheiro (nao e so 'retorno desde X').
"""
import datetime as dt
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))

# ETFs em EUR, acumulacao — escolhas comuns para um investidor europeu
BENCHMARKS = {
    "VWCE.DE": "Vanguard FTSE All-World (mundo inteiro, EUR)",
    "IWDA.AS": "iShares Core MSCI World (paises desenvolvidos, EUR)",
    "SXR8.DE": "iShares Core S&P 500 (EUA, EUR)",
}


def fluxos():
    """[(data, valor)] — positivo = deposito, negativo = levantamento."""
    p = os.path.join(BASE, "transactions.json")
    if not os.path.exists(p):
        return []
    with open(p, "r", encoding="utf-8") as f:
        d = json.load(f)
    out = []
    for m in d.get("depositos", []):
        try:
            data = dt.date.fromisoformat(m["data"])
            v = float(m["valor"])
        except (ValueError, TypeError, KeyError):
            continue
        out.append((data, v))
    return sorted(out)


def serie_precos(ticker, desde):
    """Serie de fechos do ETF desde uma data. {date: preco}."""
    import yfinance as yf
    h = yf.Ticker(ticker).history(start=desde.isoformat())
    if h is None or h.empty:
        return {}
    out = {}
    for ts, v in h["Close"].items():
        d = ts.date() if hasattr(ts, "date") else ts
        if v == v:
            out[d] = float(v)
    return out


def preco_em(precos, data):
    """Ultimo preco conhecido ate a data (mercado fechado, fins de semana...)."""
    if not precos:
        return None
    candidatas = [d for d in precos if d <= data]
    if not candidatas:
        d0 = min(precos)
        return precos[d0]
    return precos[max(candidatas)]


def simular(flx, precos):
    """Compra/vende unidades do ETF conforme os fluxos. Devolve (unidades, curva)."""
    if not flx or not precos:
        return 0.0, []
    unidades = 0.0
    eventos = []
    for data, valor in flx:
        p = preco_em(precos, data)
        if not p:
            continue
        u = valor / p
        if valor < 0:                      # levantamento: nao pode ficar negativo
            u = -min(abs(u), unidades)
        unidades += u
        eventos.append({"data": data, "valor": valor, "preco": p,
                        "unidades": u, "acum": unidades})

    # curva de valor ao longo do tempo
    curva = []
    for d in sorted(precos):
        acum = 0.0
        for e in eventos:
            if e["data"] <= d:
                acum += e["unidades"]
        curva.append((d, acum * precos[d]))
    return unidades, curva, eventos


def _movimentos(entradas, campos):
    out = []
    for c in entradas:
        valor = next((c.get(k) for k in campos if c.get(k)), None)
        try:
            data = dt.date.fromisoformat(c["data"])
            valor = float(valor)
        except (ValueError, TypeError, KeyError):
            continue
        if valor > 0:
            out.append((data, valor))
    return sorted(out)


def compras_por_ticker():
    """{ticker: {compras, vendas}} — o que paguei e recebi, e quando.

    Vem do extrato, nao do portfolio.json: sao os euros que sairam mesmo da
    conta, nao o preco medio convertido a taxa de hoje. Foi essa distincao
    que acertou o P&L com a XTB em setembro.

    As posicoes ja vendidas entram aqui de proposito. Vender tambem e uma
    decisao, e deixa-la de fora fazia a comparacao so com o que correu bem
    o suficiente para ainda estar na carteira.
    """
    p = os.path.join(BASE, "transactions.json")
    if not os.path.exists(p):
        return {}
    with open(p, "r", encoding="utf-8") as f:
        d = json.load(f)
    out = {}
    for t, i in (d.get("por_ticker") or {}).items():
        compras = _movimentos(i.get("compras", []), ("custo_eur",))
        vendas = _movimentos(i.get("vendas", []), ("valor_eur", "custo_eur"))
        if compras:
            out[t] = {"compras": compras, "vendas": vendas}
    return out


def decompor(precos, valores_hoje):
    """Posicao a posicao: o que rendeu contra o que o indice teria rendido.

    Para cada compra, simula ter posto esse mesmo dinheiro no indice NO MESMO
    DIA. A diferenca e a contribuicao daquela escolha.

    Isto responde a pergunta a seguir ao agregado: nao "perdi para o mercado",
    mas "perdi para o mercado por causa de QUEM". Sem isto, o numero global
    nao diz o que fazer.

    valores_hoje: {ticker: valor_actual_eur}
    """
    if not precos:
        return []
    preco_hoje = precos[max(precos)]
    saida = []
    for t, mov in compras_por_ticker().items():
        compras, vendas = mov["compras"], mov["vendas"]
        valor = valores_hoje.get(t)
        vendida = valor is None

        if vendida:
            if not vendas:
                continue                   # nem na carteira nem vendida: ignora
            # Posicao fechada: o que conta e o que recebeu na venda, e o
            # indice tambem tem de ser vendido na mesma data. Compara-lo ate
            # hoje seria comparar periodos diferentes.
            valor = sum(v for _, v in vendas)
            fim = max(d for d, _ in vendas)
            preco_fim = preco_em(precos, fim) or preco_hoje
        else:
            fim = None
            preco_fim = preco_hoje

        investido = sum(c for _, c in compras)
        unidades = 0.0
        for data, custo in compras:
            p = preco_em(precos, data)
            if p:
                unidades += custo / p
        no_indice = unidades * preco_fim

        saida.append({
            "ticker": t,
            "investido": investido,
            "valor": valor,
            "no_indice": no_indice,
            "contribuicao": valor - no_indice,
            "ret_real": (valor / investido - 1) if investido else 0,
            "ret_indice": (no_indice / investido - 1) if investido else 0,
            "n_compras": len(compras),
            "primeira": min(d for d, _ in compras),
            "vendida": vendida,
            "fechada_em": fim,
        })
    return sorted(saida, key=lambda x: x["contribuicao"], reverse=True)


def comparar(ticker, valor_carteira_hoje):
    """Compara a carteira real com o mesmo dinheiro posto no indice.

    valor_carteira_hoje tem de INCLUIR o dinheiro parado. O indice simulado
    investe todos os depositos; comparar so as posicoes contra isso fazia a
    carteira perder por construcao, pelo cash que ainda nao foi aplicado.
    """
    flx = fluxos()
    if not flx:
        return None
    desde = min(d for d, _ in flx) - dt.timedelta(days=7)
    precos = serie_precos(ticker, desde)
    if not precos:
        return None
    unidades, curva, eventos = simular(flx, precos)
    preco_hoje = precos[max(precos)]
    valor_indice = unidades * preco_hoje
    investido_liquido = sum(v for _, v in flx)
    dias = (dt.date.today() - min(d for d, _ in flx)).days
    return {
        # Quantos dias de historico ha. Com pouco mais de um ano, e com um
        # deposito unico a dominar os fluxos, a diferenca e sobretudo ruido:
        # nao mede escolhas, mede o que o mercado fez nesse intervalo.
        "dias": dias,
        "anos": dias / 365.25,
        "ticker": ticker,
        "investido_liquido": investido_liquido,
        "valor_carteira": valor_carteira_hoje,
        "valor_indice": valor_indice,
        "diferenca": valor_carteira_hoje - valor_indice,
        "ret_carteira": (valor_carteira_hoje / investido_liquido - 1) if investido_liquido else 0,
        "ret_indice": (valor_indice / investido_liquido - 1) if investido_liquido else 0,
        "unidades": unidades,
        "preco_hoje": preco_hoje,
        "curva": curva,
        "eventos": eventos,
        "desde": min(d for d, _ in flx),
    }
