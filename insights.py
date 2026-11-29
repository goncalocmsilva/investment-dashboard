"""insights.py — avisos gerados a partir das REGRAS do one-pager do Goncalo.

Nao usa IA: sao verificacoes deterministicas contra a filosofia escrita. Isso
tem tres vantagens sobre pedir conselhos a um modelo — e instantaneo, nao gasta
quota, e verifica as regras DELE em vez de dar conselhos genericos.

Cada aviso devolve: nivel, titulo, texto, e a regra que o origina.
"""

ALERTA, AVISO, OK, INFO = "alerta", "aviso", "ok", "info"
CORES = {ALERTA: "#ef4444", AVISO: "#eab308", OK: "#22c55e", INFO: "#4f8cff"}

# limites declarados pelo Goncalo (one-pager + decisoes registadas)
PESO_MAX_CONFORTAVEL = 0.30      # acima disto ja comentou desconforto
DRAWDOWN_TOLERADO = 0.375        # ~35-40% recalibrado em julho
CASH_MINIMO_UTIL = 20.0          # abaixo disto nao da para comprar nada


def gerar(rows, cash, total, aportes=None):
    """rows: linhas enriquecidas (prices.rows_from). Devolve lista de avisos."""
    out = []
    if not rows or not total:
        return out

    def add(nivel, titulo, texto, regra):
        out.append({"nivel": nivel, "titulo": titulo, "texto": texto, "regra": regra})

    por_ticker = {r["ticker"]: r for r in rows}

    # ---------------------------------------------------- concentracao
    maior = max(rows, key=lambda r: r["weight"])
    if maior["weight"] / 100 > PESO_MAX_CONFORTAVEL:
        add(AVISO, f"{maior['ticker']} pesa {maior['weight']:.0f}% da carteira",
            f"Acima dos {PESO_MAX_CONFORTAVEL*100:.0f}% que indicaste como limite de conforto. "
            "Não é erro — a tua filosofia permite concentração por convicção. "
            "Mas quando esta posição cair 30%, a carteira inteira sente.",
            "Checklist pergunta 5 — Concentração")

    # ---------------------------------------------------- sem dividendo
    sem_div = [r for r in rows if not r.get("income")]
    if sem_div:
        peso = sum(r["weight"] for r in sem_div)
        nomes = ", ".join(r["ticker"] for r in sem_div)
        add(AVISO if peso > 20 else INFO,
            f"{peso:.0f}% da carteira não paga dividendos",
            f"{nomes}. Não alimentam a máquina de rendimento que descreveste no North Star. "
            "Podem ser apostas de crescimento conscientes — desde que assumidas como exceção, "
            "e não confundidas com a estratégia.",
            "Core Philosophy — 'crescimento COM dividendo, sempre'")

    # ---------------------------------------------------- posicoes simbolicas
    simbolicas = [r for r in rows if r["weight"] < 4 and r["value"] > 0]
    if len(simbolicas) >= 2:
        nomes = ", ".join(f"{r['ticker']} ({r['weight']:.1f}%)" for r in simbolicas)
        add(INFO, f"{len(simbolicas)} posições abaixo de 4%",
            f"{nomes}. Com aportes pequenos, espalhar por muitos nomes cria um índice caseiro "
            "em vez de convicção concentrada. Reforçar as que já validaste costuma ser mais "
            "fiel à estratégia do que acrescentar nomes novos.",
            "Core Philosophy — 'concentração por escolha, não índice por preguiça'")

    # ---------------------------------------------------- perdas grandes
    for r in rows:
        if r["pl_pct"] <= -25:
            add(INFO, f"{r['ticker']} a {r['pl_pct']:.0f}%",
                "Pela tua regra, uma queda não é motivo para vender nem para reforçar. "
                "O que decide é o negócio: os resultados deterioraram-se ou a tese aguenta? "
                "Se não verificaste os últimos resultados, não sabes.",
                "Mindset Rule 1 — vender só por deterioração do negócio")

    # ---------------------------------------------------- cash parado
    if cash is not None:
        if cash >= CASH_MINIMO_UTIL:
            add(INFO, f"€{cash:.2f} em cash parado",
                "Dá para uma compra. Lembra-te que procurar destino para troco é como nascem "
                "as compras indisciplinadas — se não houver uma posição que passe o checklist, "
                "juntar ao aporte seguinte é decisão legítima.",
                "Padrão registado — agosto de 2026")
        elif cash > 0:
            add(OK, f"€{cash:.2f} em cash",
                "Valor residual, sem decisão a tomar. Junta-se ao próximo aporte.", "")

    # ---------------------------------------------------- yield da carteira
    income = sum(r.get("income", 0) for r in rows)
    invest = total - (cash or 0)
    if invest > 0:
        y = income / invest
        add(INFO, f"Rendimento anual estimado: €{income:,.2f}",
            f"Yield de {y*100:.2f}% sobre o investido. É pequeno de propósito — compras "
            "crescimento com dividendo a crescer, não yield alto. O número que interessa "
            "não é este: é o ritmo a que ele cresce ao longo dos anos.",
            "Core Philosophy — 'dividend growth, não dividend yield'")

    # ---------------------------------------------------- aportes
    if aportes is not None:
        if aportes >= 3:
            add(OK, f"{aportes} meses seguidos de aportes",
                "Já se pode chamar hábito. É a variável que mais determina o teu resultado "
                "a 20 anos — mais do que qualquer escolha de empresa.", "")
        elif aportes > 0:
            add(INFO, f"{aportes} mês(es) seguidos de aportes",
                "Ainda não é hábito. Três a quatro meses seguidos é o que conta.", "")

    ordem = {ALERTA: 0, AVISO: 1, INFO: 2, OK: 3}
    return sorted(out, key=lambda x: ordem[x["nivel"]])


def contar_aportes(transactions):
    """Meses consecutivos com deposito, a contar do mais recente para tras."""
    try:
        deps = [d for d in (transactions or {}).get("depositos", [])
                if d.get("tipo") == "deposit" and (d.get("valor") or 0) > 0]
        meses = sorted({d["data"][:7] for d in deps}, reverse=True)
        if not meses:
            return 0
        seguidos, ant = 1, meses[0]
        for m in meses[1:]:
            ya, ma = int(ant[:4]), int(ant[5:7])
            esperado = f"{ya if ma > 1 else ya-1:04d}-{(ma-1) if ma > 1 else 12:02d}"
            if m == esperado:
                seguidos += 1
                ant = m
            else:
                break
        return seguidos
    except Exception:
        return 0
