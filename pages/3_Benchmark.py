"""Benchmark — a tua carteira contra um índice comprado às cegas."""
import datetime as dt
import json
import os
import sys

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import plotly.graph_objects as go

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import prices
import enrich
import benchmark as bm
import ui

st.set_page_config(page_title="Benchmark", page_icon="\U0001F4CA", layout="wide",
                   initial_sidebar_state="collapsed")
ui.inicio("Escolher ações está a valer a pena?",
          "Compara o que fizeste com pôr o mesmo dinheiro, nas mesmas datas, "
          "num ETF mundial — sem pensar, sem escolher nada",
          pagina_atual="pages/3_Benchmark.py")

escolha = st.selectbox(
    "Índice de comparação",
    list(bm.BENCHMARKS.keys()),
    format_func=lambda t: f"{t} — {bm.BENCHMARKS[t]}",
)


@st.cache_data(ttl=1800, show_spinner="A simular o índice...")
def calcular(tkr):
    with open(os.path.join(BASE, "portfolio.json"), "r", encoding="utf-8") as f:
        p = json.load(f)
    prices.update_prices(p)
    metas = {h["ticker"]: {} for h in p["holdings"]}
    rows = prices.rows_from(p, metas, prices._eur_usd_rate())
    valor = sum(r["value"] for r in rows) + (p.get("cash_usd") or 0)
    return bm.comparar(tkr, valor), valor


try:
    res, valor_carteira = calcular(escolha)
except Exception as e:
    st.error(f"Não consegui calcular: {e}")
    st.stop()

if not res:
    st.warning("Sem dados de depósitos. Corre `python import_xtb.py <extrato.xlsx>` primeiro.")
    st.stop()

dif = res["diferenca"]
cor = "#22c55e" if dif >= 0 else "#ef4444"
c1, c2, c3, c4 = st.columns(4)
c1.metric("Depositaste (líquido)", f"€ {res['investido_liquido']:,.2f}")
c2.metric("A tua carteira vale", f"€ {res['valor_carteira']:,.2f}",
          f"{res['ret_carteira']*100:+.1f}%")
c3.metric(f"Se fosse só {escolha}", f"€ {res['valor_indice']:,.2f}",
          f"{res['ret_indice']*100:+.1f}%")
c4.metric("Diferença", f"€ {dif:,.2f}",
          f"{(res['ret_carteira']-res['ret_indice'])*100:+.1f} p.p.")

if dif >= 0:
    st.success(f"Estás **€ {dif:,.2f} à frente** do índice. Com {(dt.date.today()-res['desde']).days} "
               "dias de historial, isto ainda não prova nada — mas é melhor do que o contrário.")
else:
    st.error(f"Estás **€ {abs(dif):,.2f} atrás** do índice. Escolher ações está, até agora, "
             "a custar-te dinheiro face a não fazer nada. Não é motivo para mudar de estratégia "
             f"ao fim de {(dt.date.today()-res['desde']).days} dias — é motivo para continuares a medir.")

# ---------------------------------------------------------------- gráfico
st.markdown('<div class="sect">Evolução</div>', unsafe_allow_html=True)
curva = res["curva"]
if curva:
    xs = [d.isoformat() for d, _ in curva]
    ys = [v for _, v in curva]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=ys, name=f"{escolha} (índice)",
                             line=dict(color="#8b93a7", width=2)))
    # dinheiro colocado ao longo do tempo (a linha de base)
    flx = bm.fluxos()
    base_x, base_y, acum = [], [], 0.0
    for d, v in flx:
        acum += v
        base_x.append(d.isoformat())
        base_y.append(acum)
    base_x.append(dt.date.today().isoformat())
    base_y.append(acum)
    fig.add_trace(go.Scatter(x=base_x, y=base_y, name="Dinheiro que colocaste",
                             line=dict(color="#4f8cff", width=2, dash="dot"),
                             mode="lines+markers"))
    fig.add_trace(go.Scatter(x=[dt.date.today().isoformat()], y=[res["valor_carteira"]],
                             name="A tua carteira hoje", mode="markers+text",
                             marker=dict(size=14, color=cor),
                             text=[f"€{res['valor_carteira']:,.0f}"], textposition="top center"))
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=380,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      yaxis_title="EUR", font=dict(size=13),
                      legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- fluxos
st.markdown('<div class="sect">Os teus depósitos, se fossem para o índice</div>',
            unsafe_allow_html=True)
linhas = []
for e in res["eventos"]:
    linhas.append({
        "Data": e["data"].strftime("%d/%m/%Y"),
        "Movimento": "Depósito" if e["valor"] > 0 else "Levantamento",
        "Valor (EUR)": round(e["valor"], 2),
        f"Preço {escolha}": round(e["preco"], 2),
        "Unidades": round(e["unidades"], 4),
        "Unidades acum.": round(e["acum"], 4),
    })
st.dataframe(linhas, use_container_width=True, hide_index=True)
st.caption(f"Terias {res['unidades']:.4f} unidades de {escolha}, "
           f"a € {res['preco_hoje']:,.2f} cada = € {res['valor_indice']:,.2f}")

st.divider()
st.markdown(
    """
**Como ler isto — e o que isto não prova.**

O período é curto de mais. Com menos de um ano, a diferença entre a tua carteira e o índice é
quase toda sorte: uma posição a subir 20% numa semana muda o resultado. Só ao fim de **3 a 5 anos**
é que esta comparação começa a dizer alguma coisa sobre a tua capacidade de escolher empresas.

O que interessa é o **hábito de medir**. A maioria das pessoas que escolhe ações nunca faz esta
conta — e por isso nunca descobre que passou uma década a ficar atrás de um ETF que não exigia
trabalho nenhum. Voltar aqui uma vez por trimestre chega.

E se ficares atrás durante anos: isso não é fracasso, é informação. A resposta honesta pode ser
passar mais peso para o índice e concentrar as escolhas nas pouquíssimas empresas onde tens
convicção a sério.
""")
st.caption("Comparação com dividendos do ETF reinvestidos (são ETFs de acumulação) e sem "
           "custos de transação. Fonte dos preços: Yahoo Finance.")
