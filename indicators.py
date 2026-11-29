"""indicators.py — indicadores por empresa, avaliados segundo a filosofia do Goncalo.

Para cada indicador devolve: valor formatado, cor (verde/amarelo/vermelho),
o que significa, e porque esta bom ou mau PARA ESTA estrategia (dividend growth).

Usa a mesma recolha de dados do dividend_screener (yfinance).
"""
from dividend_screener import fetch    # reutiliza a recolha ja testada

VERDE, AMAR, VERM, CINZ = "#22c55e", "#eab308", "#ef4444", "#64748b"


def _pct(v, casas=1):
    return "—" if v is None else f"{v*100:.{casas}f}%"


def _num(v, suf="", casas=2):
    return "—" if v is None else f"{v:,.{casas}f}{suf}"


def _band(v, verde, amarelo, maior_melhor=True):
    """Classifica um valor em tres bandas."""
    if v is None:
        return CINZ
    if maior_melhor:
        if v >= verde:
            return VERDE
        return AMAR if v >= amarelo else VERM
    else:
        if v <= verde:
            return VERDE
        return AMAR if v <= amarelo else VERM


def evaluate(m):
    """m = dicionario devolvido por dividend_screener.fetch(). Devolve blocos."""
    out = []

    def add(bloco, nome, valor, cor, significa, porque):
        out.append({"bloco": bloco, "nome": nome, "valor": valor, "cor": cor,
                    "significa": significa, "porque": porque})

    # REITs e financeiras jogam por outras regras — a avaliacao tem de saber isso
    setor = (m.get("setor") or "").lower()
    is_reit = "real estate" in setor
    is_fin = "financial" in setor or "bank" in setor

    # ---------------------------------------------------------- DIVIDENDO
    y = m.get("yield")
    if y is None or y == 0:
        cor, porque = VERM, ("Não paga dividendo. Não alimenta a máquina de rendimento "
                             "que queres construir — só encaixa como aposta de crescimento "
                             "assumida à parte.")
    elif is_reit:
        if 0.04 <= y <= 0.07:
            cor, porque = VERDE, ("É um REIT: yields de 5-7% são normais e saudáveis "
                                  "(o teu próprio framework diz isso). Não confundas com yield trap.")
        elif y > 0.07:
            cor, porque = VERM, "Alto até para um REIT. Costuma sinalizar risco no negócio ou nos inquilinos."
        else:
            cor, porque = AMAR, "Baixo para um REIT — normalmente é sinal de que a ação subiu."
    elif y < 0.005:
        cor, porque = AMAR, "Dividendo simbólico. Só compensa se crescer muito ao longo de décadas."
    elif y <= 0.03:
        cor, porque = VERDE, ("Zona ideal para a tua estratégia: rendimento baixo hoje mas "
                              "com espaço para crescer durante anos.")
    elif y <= 0.05:
        cor, porque = AMAR, "Yield alto. Costuma significar crescimento mais lento."
    else:
        cor, porque = VERM, ("Yield muito alto — a tua regra diz para desconfiar: "
                             "'dividend growth, não dividend yield'.")
    add("Dividendo", "Dividend Yield", _pct(y, 2), cor,
        "Quanto recebes por ano em dividendos, face ao preço da ação.", porque)

    po = m.get("payout")
    if is_reit:
        cor = CINZ
        porque = ("ATENÇÃO: este número não serve para REITs. Um REIT tem amortizações "
                  "contabilísticas enormes que esmagam o lucro, por isso o payout sobre o "
                  "lucro passa dos 100% sem que o dividendo esteja em risco. O que interessa "
                  "é o payout sobre o FFO/AFFO (tipicamente 70-80% num REIT saudável) — "
                  "vais ter de o ver no site da empresa.")
    elif po is None or po <= 0:
        cor, porque = VERM, "Sem dividendo para distribuir."
    elif po <= 0.40:
        cor, porque = VERDE, ("Muita margem para aumentar o dividendo nos próximos anos — "
                              "é exatamente isto que procuras.")
    elif po <= 0.70:
        cor, porque = AMAR, "Sustentável, mas com menos espaço para crescer depressa."
    elif po <= 1.0:
        cor, porque = AMAR, "Distribui quase todo o lucro. Pouca margem para reinvestir ou aumentar."
    else:
        cor, porque = VERM, ("Paga mais do que ganha. Dividendo em risco — é o sinal "
                             "de armadilha que a tua filosofia manda evitar.")
    add("Dividendo", "Payout Ratio", _pct(po), cor,
        "Percentagem do lucro que é entregue aos acionistas em dividendos.", porque)

    st = m.get("streak") or 0
    cor = _band(st, 10, 3)
    porque = ("Historial longo de subidas — prova que o negócio aguenta e que a gestão "
              "leva o dividendo a sério." if st >= 10 else
              "Historial curto. Ainda não sabes se sobem o dividendo com disciplina." if st >= 3 else
              "Sem historial de subidas consecutivas. A tese de dividend growth não está provada.")
    add("Dividendo", "Anos consecutivos de subidas", f"{st}", cor,
        "Há quantos anos seguidos a empresa aumenta o dividendo por ação.", porque)

    cg = m.get("cagr5")
    cor = _band(cg, 0.08, 0.03)
    porque = ("Cresce depressa. É isto que faz um yield pequeno hoje tornar-se rendimento "
              "grande daqui a 20 anos." if cg and cg >= 0.08 else
              "Crescimento moderado — o efeito composto demora mais." if cg and cg >= 0.03 else
              "O dividendo cresce pouco ou nada. Contraria o motor da tua estratégia.")
    add("Dividendo", "CAGR do dividendo (5 anos)", _pct(cg), cor,
        "Ritmo médio anual a que o dividendo tem crescido.", porque)

    # ------------------------------------------------------ RENTABILIDADE
    for chave, nome, verde, amarelo, significa in [
        ("gm", "Margem Bruta", 0.40, 0.20,
         "Quanto sobra das vendas depois do custo de produzir."),
        ("nm", "Margem Líquida", 0.15, 0.05,
         "Quanto sobra no fim, depois de tudo pago."),
        ("roe", "ROE", 0.15, 0.08,
         "Lucro gerado por cada euro de capital dos acionistas."),
        ("roic", "ROIC (aprox.)", 0.15, 0.08,
         "Lucro gerado por todo o capital que a empresa põe a trabalhar (acionistas + dívida)."),
    ]:
        v = m.get(chave)
        cor = _band(v, verde, amarelo)
        if cor == VERDE:
            porque = ("Sinal de vantagem competitiva (moat) — e é o moat que sustenta "
                      "dividendos a crescer durante décadas.")
        elif cor == AMAR:
            porque = "Aceitável, mas não é sinal de negócio dominante."
        elif cor == VERM:
            porque = "Fraco. Negócios pouco rentáveis têm dificuldade em aumentar dividendos."
        else:
            porque = "Sem dados para avaliar."
        if is_reit and chave in ("roe", "roic"):
            cor = CINZ
            porque = ("Num REIT este número é naturalmente baixo: o lucro contabilístico "
                      "está reduzido pelas amortizações dos imóveis. Não compares com "
                      "empresas de software.")
        add("Rentabilidade", nome, _pct(v), cor, significa, porque)

    # -------------------------------------------------------- CRESCIMENTO
    rv = m.get("rev")
    cor = _band(rv, 0.10, 0.03)
    porque = ("A crescer bem — é da receita que virá o dividendo maior de amanhã."
              if rv and rv >= 0.10 else
              "Crescimento modesto." if rv and rv >= 0.03 else
              "Receita parada ou a cair. A tua regra recusa crescimento nulo.")
    add("Crescimento", "Crescimento da Receita", _pct(rv), cor,
        "Quanto as vendas cresceram no último ano.", porque)

    ft = m.get("fcftrend")
    cor = _band(ft, 0.05, 0.0)
    porque = ("O dinheiro que sobra está a aumentar — é daqui que saem os dividendos "
              "e as recompras." if ft and ft >= 0.05 else
              "Praticamente estável." if ft is not None and ft >= 0 else
              "O dinheiro livre está a encolher. Mau sinal para dividendos futuros.")
    add("Crescimento", "Tendência do Free Cash Flow", _pct(ft), cor,
        "Se o dinheiro livre (depois de tudo pago) está a crescer ao longo dos anos.", porque)

    eps = m.get("eps")
    add("Crescimento", "EPS (lucro por ação)", _num(eps), CINZ if eps is None else VERDE,
        "Quanto lucro corresponde a cada ação.",
        "Deve subir ao longo dos anos — é o que sustenta preço e dividendo.")

    # -------------------------------------------------------------- DÍVIDA
    nde = m.get("nde")
    cor = _band(nde, 2.0, 3.0, maior_melhor=False)
    porque = ("Dívida confortável — a empresa pode reinvestir e pagar dividendos sem stress."
              if nde is not None and nde <= 2 else
              "Dívida a exigir atenção." if nde is not None and nde <= 3 else
              "Dívida alta. O lucro vai para os credores em vez de ir para ti.")
    if is_reit and nde is not None and nde > 3:
        cor = AMAR
        porque = ("Num REIT, 5-6x é o normal do setor — o negócio é comprar imóveis com "
                  "dívida e viver das rendas. Compara com outros REITs, não com a Microsoft. "
                  "Acima de 7x já é sinal de alerta.")
    if is_fin:
        cor = CINZ
        porque = ("Em bancos e financeiras este rácio não diz nada — a dívida é a "
                  "matéria-prima do negócio.")
    add("Dívida", "Dívida Líquida / EBITDA", _num(nde, "x"), cor,
        "Quantos anos de lucro operacional seriam precisos para pagar a dívida.", porque)

    de = m.get("de")
    cor = _band(de, 0.5, 1.0, maior_melhor=False)
    porque = ("Balanço sólido." if de is not None and de <= 0.5 else
              "Alavancagem moderada — vigiar." if de is not None and de <= 1 else
              "Muito dependente de dívida. Atenção: pode ser normal em bancos e REITs.")
    add("Dívida", "Dívida / Capital Próprio", _num(de, "x"), cor,
        "Quanto do património da empresa é financiado por dívida.", porque)

    cr = m.get("cr")
    cor = _band(cr, 1.5, 1.0)
    porque = ("Paga folgadamente as contas de curto prazo." if cr and cr >= 1.5 else
              "Aperto de curto prazo — vigiar." if cr and cr >= 1 else
              "Pode ter dificuldade em cumprir compromissos imediatos.")
    add("Dívida", "Liquidez Corrente", _num(cr, "x"), cor,
        "Capacidade de pagar as dívidas do próximo ano com o que tem à mão.", porque)

    # -------------------------------------------------------- VALORIZAÇÃO
    pe = m.get("pe")
    cor = _band(pe, 20, 35, maior_melhor=False) if (pe or 0) > 0 else CINZ
    porque = ("Preço razoável para a qualidade." if pe and pe <= 20 else
              "Caro, mas comum em empresas de qualidade — o risco é o múltiplo comprimir."
              if pe and pe <= 35 else
              "Muito caro. Podes ter razão na empresa e na mesma perder anos de retorno.")
    add("Valorização", "PER (Preço / Lucro)", _num(pe, "x", 1), cor,
        "Quantos anos de lucro atual pagas pelo preço da ação.", porque)

    pf = m.get("pfcf")
    cor = _band(pf, 20, 35, maior_melhor=False) if (pf or 0) > 0 else CINZ
    porque = ("Barato face ao dinheiro que gera." if pf and pf <= 20 else
              "Aceitável." if pf and pf <= 35 else
              "Caro face ao dinheiro que gera. Pode estar distorcido por investimento pesado.")
    add("Valorização", "P/FCF", _num(pf, "x", 1), cor,
        "Quantos anos de dinheiro livre pagas pelo preço da ação. Mais baixo = mais barato.",
        porque)

    pb = m.get("pb")
    if pb is not None and pb < 0:
        cor, porque = CINZ, ("Capital próprio negativo, quase sempre por recompras agressivas "
                             "de ações. Não é doença — mas ignora este rácio nesta empresa.")
    else:
        cor = _band(pb, 3, 8, maior_melhor=False) if pb else CINZ
        porque = ("Barato face ao património." if pb and pb <= 3 else
                  "Normal em empresas de qualidade, que valem pela marca e não pelos ativos."
                  if pb and pb <= 8 else
                  "Muito acima do património — só faz sentido se o negócio for excecional.")
    add("Valorização", "P/VPA (Preço / Valor Contabilístico)", _num(pb, "x", 1), cor,
        "Quanto pagas por cada euro de património da empresa.", porque)

    # ---------------------------------------------------------- ACIONISTA
    bb = m.get("buyback")
    if bb is None:
        cor, porque = CINZ, "Sem dados."
    elif bb <= -0.01:
        cor, porque = VERDE, ("Está a recomprar ações: menos ações em circulação significa "
                              "que a tua fatia da empresa e do dividendo aumenta sozinha.")
    elif bb <= 0.002:
        cor, porque = AMAR, "Número de ações praticamente estável."
    else:
        cor, porque = VERM, ("Está a emitir ações: a tua fatia da empresa dilui-se e o "
                             "dividendo por ação fica mais difícil de aumentar.")
    add("Acionista", "Variação do nº de ações (1 ano)", _pct(bb), cor,
        "Se a empresa recomprou (negativo) ou emitiu (positivo) ações.", porque)

    ins = m.get("ins")
    cor = VERDE if (ins or 0) >= 0.02 else (AMAR if (ins or 0) >= 0.001 else CINZ)
    add("Acionista", "% detida por insiders", _pct(ins, 2), cor,
        "Percentagem da empresa nas mãos de administradores e gestores.",
        "Gestores com dinheiro próprio investido tendem a decidir com mais cuidado — "
        "é o proxy possível para a 'integridade da gestão' do teu framework.")

    return out


def get(ticker):
    """Indicadores + avaliacao para um ticker."""
    m = fetch(ticker)
    return m, evaluate(m)
