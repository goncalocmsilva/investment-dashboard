"""api/main.py — API que serve o frontend React.

NAO reescreve logica nenhuma: importa os modulos Python que ja existem e estao
testados (prices, market, enrich, indicators, insights, memory). Tudo o que
custou a acertar — o yield em pence de Londres, a Meta cotada em euros em
Frankfurt, o custo real em euros em vez de convertido a taxa de hoje, a
retencao por pais da empresa — fica onde esta.

Correr:
    .\\.venv\\Scripts\\python -m uvicorn api.main:app --reload --port 8000
Documentacao automatica em http://localhost:8000/docs
"""
import datetime as dt
import json
import os
import sys
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from dotenv import load_dotenv            # noqa: E402
load_dotenv(os.path.join(BASE, ".env"))

import prices                              # noqa: E402
import enrich                              # noqa: E402
import market                              # noqa: E402
import memory                              # noqa: E402
import insights                            # noqa: E402
import briefing                            # noqa: E402
import briefing_diario                    # noqa: E402

app = FastAPI(title="Advisor API", version="1.0")

# o servidor de desenvolvimento do React corre noutra porta
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:4173", "http://localhost:8501"],
    allow_methods=["*"], allow_headers=["*"],
)

memory.init_db()

# --------------------------------------------------------------- cache simples
_cache = {}


def em_cache(chave, segundos, funcao):
    agora = datetime.now().timestamp()
    item = _cache.get(chave)
    if item and agora - item[0] < segundos:
        return item[1]
    valor = funcao()
    _cache[chave] = (agora, valor)
    return valor


def _ler_json(nome, omissao=None):
    caminho = os.path.join(BASE, nome)
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return omissao if omissao is not None else {}


def _custos_reais():
    """Euros realmente investidos por posicao, lidos do extrato."""
    d = _ler_json("transactions.json")
    out = {}
    for t, i in (d.get("por_ticker") or {}).items():
        if i.get("total_investido_eur") and not i.get("total_vendido_eur"):
            out[t] = i["total_investido_eur"]
    return out


def _carteira():
    p = _ler_json("portfolio.json")
    prices.update_prices(p)
    tickers = [h["ticker"] for h in p.get("holdings", [])]
    metas = enrich.get_metas(tickers)
    rows = prices.rows_from(p, metas, prices._eur_usd_rate(),
                            custos_reais=_custos_reais())
    return p, rows


# ------------------------------------------------------------------ endpoints
@app.get("/api/saude")
def saude():
    return {"ok": True, "quando": datetime.now().isoformat()}


def _agregar(posicoes, campo, omissao="Não classificado"):
    """Soma o valor por setor / pais / moeda, do maior para o menor."""
    baldes = {}
    for p in posicoes:
        chave = p.get(campo) or omissao
        baldes[chave] = baldes.get(chave, 0) + p["valor"]
    total = sum(baldes.values()) or 1
    return [{"nome": k, "valor": v, "peso": v / total * 100}
            for k, v in sorted(baldes.items(), key=lambda kv: -kv[1])]


def _moeda(ticker):
    """A moeda em que a posicao esta realmente cotada.

    Nao e cosmetico: a Meta esta em FB2A.DE (euros, Frankfurt) e nao em
    dolares, e e por isso que o P&L dela nao sofre com o cambio.
    """
    if ticker in prices.EUR_TICKERS or ticker.endswith((".DE", ".AS", ".PA")):
        return "EUR"
    if ticker.endswith(".L"):
        return "GBP"
    return "USD"


@app.get("/api/carteira")
def carteira():
    p, rows = em_cache("carteira", 60, _carteira)
    cash = p.get("cash_usd", 0) or 0
    valor_posicoes = sum(r["value"] for r in rows)
    custo = sum(r["cost"] for r in rows)
    pl = valor_posicoes - custo

    estado = em_cache("estado", 300, market.estado_mercado)

    def _variacoes():
        return {r["ticker"]: market.variacao_dia(r["ticker"])[0] for r in rows}

    var_dia = em_cache("variacoes", 60 if estado["aberto"] else 900, _variacoes)

    posicoes = [
        {"ticker": r["ticker"], "nome": r["name"], "setor": r["sector"],
         "pais": r.get("country"), "dominio": r.get("domain"),
         "moeda": _moeda(r["ticker"]),
         "quantidade": r["shares"], "valor": r["value"], "custo": r["cost"],
         "precoAtual": r.get("price_eur") or (
             r["value"] / r["shares"] if r["shares"] else None),
         "precoMedio": (r["cost"] / r["shares"]) if r["shares"] else None,
         "pl": r["pl_abs"], "plPct": r["pl_pct"], "peso": r["weight"],
         "variacaoDia": var_dia.get(r["ticker"]),
         "yieldPct": r["yield_pct"], "dividendoAno": r["income"]}
        for r in sorted(rows, key=lambda x: -x["value"])
    ]

    return {
        "total": valor_posicoes + cash,
        "valorPosicoes": valor_posicoes,
        "cash": cash,
        "custo": custo,
        "pl": pl,
        "plPct": (pl / custo * 100) if custo else 0,
        "nPosicoes": len(rows),
        "rendimentoAnual": sum(r.get("income", 0) for r in rows),
        "yieldCarteira": (sum(r.get("income", 0) for r in rows)
                          / valor_posicoes * 100) if valor_posicoes else 0,
        "mercado": estado,
        "posicoes": posicoes,
        "alocacao": {
            "setor": _agregar(posicoes, "setor"),
            "pais": _agregar(posicoes, "pais"),
            "moeda": _agregar(posicoes, "moeda"),
        },
        "atualizado": datetime.now().isoformat(),
    }


@app.get("/api/posicao/{ticker}")
def posicao(ticker: str):
    """Tudo sobre uma posicao: o que paguei, quando, e o que ja recebi."""
    _, rows = em_cache("carteira", 60, _carteira)
    linha = next((r for r in rows if r["ticker"].upper() == ticker.upper()), None)
    if linha is None:
        return JSONResponse(status_code=404,
                            content={"erro": f"{ticker} não está na carteira."})

    tx = _ler_json("transactions.json").get("por_ticker", {}).get(linha["ticker"], {})

    compras = []
    for c in tx.get("compras", []):
        compras.append({
            "data": c.get("data"), "quantidade": c.get("qtd"),
            "preco": c.get("preco"), "custoEur": c.get("custo_eur"),
            # algumas linhas do extrato nao trazem qtd/preco, so o valor pago
            "parcial": c.get("qtd") is None or c.get("preco") is None,
        })
    compras.sort(key=lambda c: c["data"] or "")

    dividendos = sorted(
        [{"data": d.get("data"), "valorEur": d.get("valor_eur")}
         for d in tx.get("dividendos", [])],
        key=lambda d: d["data"] or "", reverse=True)

    def _historico():
        f = market._fechos(linha["ticker"], dias=180)
        return [{"data": d.isoformat(), "valor": v} for d, v in f]

    historico = em_cache(f"hist-{linha['ticker']}", 3600, _historico)

    return {
        "ticker": linha["ticker"], "nome": linha["name"],
        "setor": linha["sector"], "pais": linha.get("country"),
        "dominio": linha.get("domain"), "moeda": _moeda(linha["ticker"]),
        "quantidade": linha["shares"], "valor": linha["value"],
        "custo": linha["cost"], "pl": linha["pl_abs"], "plPct": linha["pl_pct"],
        "peso": linha["weight"], "yieldPct": linha["yield_pct"],
        "dividendoAno": linha["income"],
        "variacaoDia": market.variacao_dia(linha["ticker"])[0],
        "compras": compras,
        "dividendos": dividendos,
        "dividendoRecebido": tx.get("div_liquido_eur"),
        "impostoPago": tx.get("imposto_eur"),
        "totalInvestido": tx.get("total_investido_eur"),
        "historico": historico,
    }


def _nome_vendida(ticker):
    """Nome de uma posicao que ja nao esta na carteira — so o extrato o tem."""
    i = _ler_json("transactions.json").get("por_ticker", {}).get(ticker, {})
    return i.get("nome")


@app.get("/api/benchmark")
def api_benchmark(etf: str = "SXR8.DE"):
    """A carteira contra o mesmo dinheiro posto num indice, nas mesmas datas."""
    import benchmark as bm

    if etf not in bm.BENCHMARKS:
        etf = "SXR8.DE"

    p, rows = em_cache("carteira", 60, _carteira)
    cash = p.get("cash_usd", 0) or 0
    # o total TEM de incluir o cash: o indice simulado aplica todos os
    # depositos, e comparar so as posicoes fazia perder pelo dinheiro parado
    total = sum(r["value"] for r in rows) + cash

    def _comparar():
        c = bm.comparar(etf, total)
        if not c:
            return None
        precos = bm.serie_precos(
            etf, min(d for d, _ in bm.fluxos()) - dt.timedelta(days=7))
        valores = {r["ticker"]: r["value"] for r in rows}
        return c, bm.decompor(precos, valores)

    resultado = em_cache(f"bench-{etf}", 1800, _comparar)
    if not resultado:
        return JSONResponse(
            status_code=503,
            content={"erro": "Sem depósitos no extrato ou sem preços do ETF."})

    c, partes = resultado

    # a curva pode ter centenas de pontos; um por semana chega para o desenho
    curva = [{"data": d.isoformat(), "indice": v} for d, v in c["curva"]]
    if len(curva) > 120:
        passo = len(curva) // 120 + 1
        curva = curva[::passo] + [curva[-1]]

    soma_partes = sum(x["contribuicao"] for x in partes)
    return {
        "etf": etf,
        "etfNome": bm.BENCHMARKS[etf],
        "opcoes": [{"ticker": k, "nome": v} for k, v in bm.BENCHMARKS.items()],
        "investido": c["investido_liquido"],
        "valorCarteira": c["valor_carteira"],
        "valorIndice": c["valor_indice"],
        "diferenca": c["diferenca"],
        "retCarteira": c["ret_carteira"],
        "retIndice": c["ret_indice"],
        "desde": c["desde"].isoformat(),
        "dias": c["dias"],
        "anos": c["anos"],
        "cash": cash,
        "curva": curva,
        "fluxos": [{"data": e["data"].isoformat(), "valor": e["valor"]}
                   for e in c["eventos"]],
        "posicoes": [
            {"ticker": x["ticker"], "investido": x["investido"],
             "valor": x["valor"], "noIndice": x["no_indice"],
             "contribuicao": x["contribuicao"],
             "retReal": x["ret_real"], "retIndice": x["ret_indice"],
             "nCompras": x["n_compras"],
             "primeira": x["primeira"].isoformat(),
             "vendida": x["vendida"],
             "fechadaEm": x["fechada_em"].isoformat() if x["fechada_em"] else None,
             "nome": next((r["name"] for r in rows
                           if r["ticker"] == x["ticker"]),
                          _nome_vendida(x["ticker"]) or x["ticker"]),
             "dominio": next((r.get("domain") for r in rows
                              if r["ticker"] == x["ticker"]), None)}
            for x in partes
        ],
        # a soma das posicoes nao bate com a diferenca total, e e normal:
        # o cash parado e os dividendos recebidos nao pertencem a posicao
        # nenhuma. Mostrar a sobra e mais honesto do que forcar a conta.
        "somaPosicoes": soma_partes,
        "naoExplicado": c["diferenca"] - soma_partes,
        "atualizado": datetime.now().isoformat(),
    }


@app.get("/api/dividendos")
def api_dividendos():
    """Calendario projetado a 12 meses + o que ja foi recebido de facto.

    A projecao repete os pagamentos dos ultimos 12 meses com a quantidade de
    accoes de hoje. Nao e garantia nenhuma; serve para saber em que meses o
    dinheiro entra e quanto.
    """
    import yfinance as yf
    import dividends as dv

    tx_ficheiro = _ler_json("transactions.json")
    por_ticker = tx_ficheiro.get("por_ticker", {})
    extrato_ate = None
    try:
        extrato_ate = dt.datetime.fromisoformat(
            tx_ficheiro["gerado_em"].replace(" ", "T")).date()
    except (KeyError, ValueError, AttributeError):
        pass

    def _construir():
        p = _ler_json("portfolio.json")
        tickers = [h["ticker"] for h in p.get("holdings", [])]
        metas = enrich.get_metas(tickers)
        linhas = dv.calendario(p.get("holdings", []), metas, yf.Ticker,
                               usd_eur=prices._eur_usd_rate(),
                               eur_tickers=prices.EUR_TICKERS,
                               por_ticker=por_ticker,
                               extrato_ate=extrato_ate)
        for l in linhas:
            l["dominio"] = (metas.get(l["ticker"]) or {}).get("domain")
        return linhas, dv.por_mes(linhas)

    linhas, agg = em_cache("dividendos", 1800, _construir)

    bruto = sum(l["anual_bruto"] for l in linhas)
    liquido = sum(l["anual_liquido"] for l in linhas)

    meses = [
        {"mes": m.isoformat(),
         "rotulo": dv.rotulo_mes(m),
         "liquido": agg[m]["liquido"],
         "bruto": agg[m]["bruto"],
         "pagamentos": [
             {"ticker": x["ticker"], "nome": x["nome"],
              "data": x["data"].isoformat(), "liquido": x["liquido"],
              "bruto": x["bruto"], "vps": x["vps"],
              "passado": x["passado"], "recebido": x.get("recebido", False),
              "dominio": next((l.get("dominio") for l in linhas
                               if l["ticker"] == x["ticker"]), None)}
             for x in agg[m]["detalhe"]
         ]}
        for m in sorted(agg.keys())
    ]

    # o que ja entrou mesmo na conta, lido do extrato — serve de confronto
    tx = _ler_json("transactions.json").get("por_ticker", {})
    recebidos = []
    for t, i in tx.items():
        for d in i.get("dividendos", []):
            recebidos.append({"ticker": t, "data": d.get("data"),
                              "valorEur": d.get("valor_eur")})
    recebidos.sort(key=lambda d: d["data"] or "", reverse=True)
    total_recebido = sum(i.get("div_liquido_eur") or 0 for i in tx.values())

    dias_extrato = (dt.date.today() - extrato_ate).days if extrato_ate else None

    return {
        "extratoAte": extrato_ate.isoformat() if extrato_ate else None,
        "diasDesdeExtrato": dias_extrato,
        "anualBruto": bruto,
        "anualLiquido": liquido,
        "impostoAno": bruto - liquido,
        "mediaMensal": liquido / 12,
        "nPagadoras": sum(1 for l in linhas if l["anual_bruto"] > 0),
        "nPosicoes": len(linhas),
        "meses": meses,
        "empresas": sorted(
            [{"ticker": l["ticker"], "nome": l["nome"],
              "dominio": l.get("dominio"),
              "frequencia": l["frequencia"],
              "nPagamentos": l["n_pagamentos"],
              "vpsAno": l["vps_ano"],
              "paisFiscal": l.get("pais_fiscal"),
              "retencao": l.get("wht"),
              "acumulacao": l.get("acumulacao", False),
              "anualBruto": l["anual_bruto"],
              "anualLiquido": l["anual_liquido"]}
             for l in linhas],
            key=lambda x: -x["anualLiquido"]),
        "recebidos": recebidos,
        "totalRecebido": total_recebido,
        "atualizado": datetime.now().isoformat(),
    }


@app.get("/api/hoje")
def hoje():
    """Tudo o que a pagina Hoje precisa, numa so chamada."""
    p, rows = em_cache("carteira", 60, _carteira)
    cash = p.get("cash_usd", 0) or 0
    valor_posicoes = sum(r["value"] for r in rows)
    custo = sum(r["cost"] for r in rows)
    pl = valor_posicoes - custo
    total = valor_posicoes + cash

    def _mercado():
        linhas = [{"ticker": r["ticker"], "value": r["value"], "name": r["name"],
                   "domain": r.get("domain")} for r in rows]
        return (market.movers(linhas), market.estado_indices(),
                market.noticias(linhas))

    # Com a bolsa aberta, os movers tem de envelhecer ao mesmo ritmo que o
    # valor total — senao a soma dos impactos nao bate com a variacao do topo.
    estado = em_cache("estado", 300, market.estado_mercado)
    segundos_mercado = 60 if estado["aberto"] else 900
    movs, indices, noticias = em_cache("mercado", segundos_mercado, _mercado)
    var_dia, impacto = market.variacao_carteira(movs, valor_posicoes)
    # so o que ja estiver escrito: escrever demora segundos e a pagina nao
    # deve esperar por isso. O frontend pede /api/briefing a seguir.
    texto_briefing = briefing.gerar(movs, indices, noticias, so_cache=True,
                                    em_curso=estado["emCurso"])

    if any(h.get("price_live") for h in p.get("holdings", [])):
        pl_pct = (pl / custo * 100) if custo else 0
        memory.snapshot_diario(p, total, pl_pct)

    por_dia = {}
    for s in memory.get_snapshots():
        por_dia[s["ts"][:10]] = s["total_value"]
    historico = [{"data": d, "valor": por_dia[d]} for d in sorted(por_dia)][-90:]

    tx = _ler_json("transactions.json")
    return {
        "total": total, "cash": cash, "custo": custo, "pl": pl,
        "plPct": (pl / custo * 100) if custo else 0,
        "nPosicoes": len(rows),
        "rendimentoAnual": sum(r.get("income", 0) for r in rows),
        "variacaoDia": var_dia,
        "impactoDia": impacto,
        "mercado": estado,
        "resumo": market.resumo_texto(var_dia, impacto, movs, indices,
                                      em_curso=estado["emCurso"]),
        "historico": historico,
        "movers": [
            {"ticker": m["ticker"], "nome": m["nome"], "variacao": m["var"],
             "impacto": m["impacto"], "valor": m["valor"],
             "dominio": m.get("dominio")} for m in movs
        ],
        "indices": [
            {"nome": i["nome"], "regiao": i["regiao"], "variacao": i["var"]}
            for i in indices
        ],
        "briefing": texto_briefing,
        "noticias": [
            {"ticker": n["ticker"], "titulo": n["titulo"], "fonte": n["fonte"],
             "quando": n["quando"].isoformat() if n["quando"] else None,
             "link": n["link"]} for n in noticias[:8]
        ],
        "aportesSeguidos": insights.contar_aportes(tx),
        "atualizado": datetime.now().isoformat(),
    }


@app.get("/api/advisor")
def api_advisor():
    """Tudo o que a pagina Advisor precisa para abrir: avisos + decisoes."""
    import decisoes as dec

    p, rows = em_cache("carteira", 60, _carteira)
    cash = p.get("cash_usd", 0) or 0
    total = sum(r["value"] for r in rows) + cash
    tx = _ler_json("transactions.json")
    aportes = insights.contar_aportes(tx)
    avisos = insights.gerar(rows, cash, total, aportes)

    historico = dec.listar(30)
    # a decisao que importa agora: aprovada, por executar, com o relogio a andar
    activa = next((d for d in historico
                   if d["veredicto"] == "sim" and not d["executada"]), None)

    return {
        "avisos": [
            {"nivel": a["nivel"], "titulo": a["titulo"], "texto": a["texto"],
             "regra": a["regra"], "cor": insights.CORES[a["nivel"]]}
            for a in avisos
        ],
        "perguntas": dec.PERGUNTAS,
        "cooldownHoras": dec.COOLDOWN_HORAS,
        "decisaoActiva": activa,
        "decisoes": historico,
        "posicoes": [{"ticker": r["ticker"], "nome": r["name"],
                      "dominio": r.get("domain"), "peso": r["weight"]}
                     for r in sorted(rows, key=lambda x: -x["value"])],
        "cash": cash,
        "mensagens": memory.get_recent_messages(n=30),
        "atualizado": datetime.now().isoformat(),
    }


@app.post("/api/decisao")
async def api_decisao(req: Request):
    """Grava uma checklist. O cooldown de 48h comeca aqui."""
    import decisoes as dec
    corpo = await req.json()
    d = dec.guardar(
        ticker=(corpo.get("ticker") or "").strip(),
        nome=corpo.get("nome"),
        valor=corpo.get("valor"),
        respostas=corpo.get("respostas") or {},
        nota=corpo.get("nota") or "",
    )
    return d


@app.post("/api/decisao/{id_}/executada")
def api_decisao_executada(id_: int, feito: bool = True):
    import decisoes as dec
    return dec.marcar_executada(id_, feito)


@app.delete("/api/decisao/{id_}")
def api_decisao_apagar(id_: int):
    import decisoes as dec
    dec.apagar(id_)
    return {"ok": True}


@app.post("/api/chat")
async def api_chat(req: Request):
    """Resposta do advisor, aos pedacos — para nao haver 20s de ecra parado."""
    import analyzer
    corpo = await req.json()
    pergunta = (corpo.get("pergunta") or "").strip()
    if not pergunta:
        return JSONResponse(status_code=400, content={"erro": "pergunta vazia"})

    p = _ler_json("portfolio.json")
    memory.save_message("user", pergunta)

    def fluxo():
        acumulado = []
        try:
            for pedaco in analyzer.chat_stream(pergunta, p):
                acumulado.append(pedaco)
                yield pedaco
        except analyzer.QuotaEsgotada:
            msg = ("\n\n**Limite diário do Gemini esgotado.** O plano gratuito "
                   "tem um número limitado de pedidos por dia; renova-se à "
                   "meia-noite do Pacífico (cerca das 8h em Portugal). "
                   "O resto do dashboard continua a funcionar.")
            acumulado.append(msg)
            yield msg
        except Exception as e:
            msg = f"\n\n(sem resposta: {str(e)[:160]})"
            acumulado.append(msg)
            yield msg
        finally:
            if acumulado:
                memory.save_message("assistant", "".join(acumulado))

    return StreamingResponse(fluxo(), media_type="text/plain; charset=utf-8")


@app.post("/api/chat/limpar")
def api_chat_limpar():
    memory.clear_conversation()
    return {"ok": True}


@app.get("/api/insights")
def api_insights():
    p, rows = em_cache("carteira", 60, _carteira)
    cash = p.get("cash_usd", 0) or 0
    total = sum(r["value"] for r in rows) + cash
    tx = _ler_json("transactions.json")
    avisos = insights.gerar(rows, cash, total, insights.contar_aportes(tx))
    return {"avisos": [
        {"nivel": a["nivel"], "titulo": a["titulo"], "texto": a["texto"],
         "regra": a["regra"], "cor": insights.CORES[a["nivel"]]} for a in avisos
    ]}


@app.get("/api/briefing")
def api_briefing():
    """Escreve o resumo do dia. Pode demorar alguns segundos na primeira vez;
    depois vem da cache em disco enquanto o conteudo nao mudar."""
    _, rows = em_cache("carteira", 60, _carteira)

    def _mercado():
        linhas = [{"ticker": r["ticker"], "value": r["value"], "name": r["name"],
                   "domain": r.get("domain")} for r in rows]
        return (market.movers(linhas), market.estado_indices(),
                market.noticias(linhas))

    estado = em_cache("estado", 300, market.estado_mercado)
    movs, indices, noticias = em_cache(
        "mercado", 60 if estado["aberto"] else 900, _mercado)
    return briefing.gerar(movs, indices, noticias,
                          em_curso=estado["emCurso"])


@app.get("/api/briefing-diario")
def api_briefing_diario():
    """O briefing de manha escrito pelo Claude — ou a razao por que nao ha.

    Duas fontes, por ordem de qualidade:

      claude  — pesquisa a serio (le as pecas e confirma na fonte), gravado
                em briefings/AAAA-MM-DD.json por uma tarefa agendada.
      gemini  — o resumo antigo, feito de precos e titulos de RSS. E o que
                sobra quando o computador esteve desligado de manha.

    A fonte e o dia vao sempre na resposta. Um briefing de sexta mostrado ao
    sabado sem dizer que e de sexta e pior do que nao mostrar nada.
    """
    d = briefing_diario.ler()
    if d:
        return {"fonte": "claude", "dia": d.get("data"), "atrasado": False,
                "briefing": d}

    dia, antigo = briefing_diario.ultimo()
    if antigo:
        return {"fonte": "claude", "dia": dia, "atrasado": True,
                "briefing": antigo}

    return {"fonte": "gemini", "dia": dt.date.today().isoformat(),
            "atrasado": False, "briefing": None,
            "porque": "Ainda nao ha briefing escrito para hoje. Em baixo "
                      "fica o resumo automatico, feito so com precos e "
                      "titulos."}


@app.post("/api/atualizar")
def atualizar():
    """Forca nova recolha de precos e mercado.

    Nao forca novo briefing: esse so e reescrito quando o conteudo muda,
    para nao queimar a quota gratuita do Gemini a carregar no botao.
    """
    _cache.clear()
    return {"ok": True}


# ----------------------------------------------- servir a app ja compilada
# Em desenvolvimento o React corre no Vite (porta 5173) e isto nao e usado.
# Depois de `npm run build`, o FastAPI serve a app na propria porta — e assim
# a janela nativa so precisa de um processo e de um endereco.
#
# A rota e registada SEMPRE e a pasta e verificada a cada pedido, de proposito:
# antes, bastava o servidor ter arrancado antes do primeiro build para nunca
# mais servir a app, mesmo depois de compilada. Dava pagina em branco sem
# explicacao nenhuma.
_DIST = os.path.join(BASE, "web", "dist")


@app.get("/{caminho:path}")
def spa(caminho: str):
    """Tudo o que nao for /api devolve a app (a navegacao e do lado do cliente)."""
    indice = os.path.join(_DIST, "index.html")
    if not os.path.isfile(indice):
        return JSONResponse(
            status_code=503,
            content={"erro": "O frontend ainda nao foi compilado.",
                     "como": "corre `npm install` e `npm run build` dentro de "
                             "web/, ou abre pelo atalho Advisor (React), que "
                             "faz isso sozinho.",
                     "procurei_em": _DIST},
        )
    alvo = os.path.normpath(os.path.join(_DIST, caminho))
    if caminho and alvo.startswith(_DIST) and os.path.isfile(alvo):
        return FileResponse(alvo)
    return FileResponse(indice)
