"""app.py — pagina HOJE.

Responde, sem scroll, as duas perguntas que o Goncalo faz quando abre isto:
  1. Quanto tenho e quanto variou?
  2. O que aconteceu ontem nas minhas empresas e no mercado?

Tudo o resto (alocacao, analise de posicoes, dividendos, benchmark, advisor)
vive nas outras paginas. Cada metrica a mais aqui rouba atencao a estas duas.
"""
import json
import os
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import plotly.graph_objects as go

import memory
import prices
import enrich
import market
import ui

st.set_page_config(page_title="Advisor — Gonçalo", page_icon="\U0001F4C8",
                   layout="wide", initial_sidebar_state="collapsed")
memory.init_db()
BASE = os.path.dirname(os.path.abspath(__file__))

ui.inicio("Hoje", "Quanto tenho, quanto variou e o que aconteceu no mercado",
          pagina_atual="app.py")


@st.cache_data(ttl=300)
def carregar():
    with open(os.path.join(BASE, "portfolio.json"), "r", encoding="utf-8") as f:
        p = json.load(f)
    prices.update_prices(p)
    tickers = [h["ticker"] for h in p["holdings"]]
    metas = enrich.get_metas(tickers)
    custos = {}
    tx = os.path.join(BASE, "transactions.json")
    if os.path.exists(tx):
        try:
            with open(tx, "r", encoding="utf-8") as f:
                d = json.load(f)
            for t, i in (d.get("por_ticker") or {}).items():
                if i.get("total_investido_eur") and not i.get("total_vendido_eur"):
                    custos[t] = i["total_investido_eur"]
        except Exception:
            pass
    rows = prices.rows_from(p, metas, prices._eur_usd_rate(), custos_reais=custos)
    return p, rows, datetime.now()


@st.cache_data(ttl=900, show_spinner="A ver o que aconteceu no mercado...")
def carregar_mercado(tickers, valores):
    linhas = [{"ticker": t, "value": v, "name": t} for t, v in zip(tickers, valores)]
    movs = market.movers(linhas)
    idx = market.estado_indices()
    news = market.noticias(tickers)
    return movs, idx, news


portfolio, rows, obtido = carregar()
cash = portfolio.get("cash_usd", 0) or 0
valor_posicoes = sum(r["value"] for r in rows)
total = valor_posicoes + cash
custo = sum(r["cost"] for r in rows)
pl = valor_posicoes - custo
pl_pct = (pl / custo * 100) if custo else 0

if any(h.get("price_live") for h in portfolio.get("holdings", [])):
    memory.snapshot_diario(portfolio, total, pl_pct)

movs, indices, noticias = carregar_mercado(
    [r["ticker"] for r in rows], [r["value"] for r in rows])
var_dia, impacto_dia = market.variacao_carteira(movs, valor_posicoes)

# ---------------------------------------------------------------- KPIs
# historico diario para a trajetoria dentro dos cartoes
_snaps = memory.get_snapshots()
_por_dia = {}
for s in _snaps:
    _por_dia[s["ts"][:10]] = s["total_value"]
serie_valor = [_por_dia[k] for k in sorted(_por_dia)][-60:]

k1, k2, k3, k4 = st.columns(4)

ui.kpi_com_grafico(
    k1, "VALOR TOTAL", f"€ {total:,.2f}",
    f"{len(rows)} posições · € {cash:,.2f} em cash",
    serie=serie_valor, cor_linha=ui.AZUL,
    alt=f"trajetória dos últimos {len(serie_valor)} dias registados"
    if len(serie_valor) >= 2 else "")

ui.kpi_com_grafico(
    k2, "VARIAÇÃO DO DIA",
    f"{var_dia*100:+.2f}%" if var_dia is not None else "—",
    f"{impacto_dia:+,.2f} € no último dia" if var_dia is not None
    else "sem dados de mercado",
    cor=ui.cor_variacao(var_dia))

ui.kpi_com_grafico(
    k3, "DESDE QUE COMPREI", f"{pl:+,.2f} €",
    f"{pl_pct:+.1f}% sobre € {custo:,.2f} investidos",
    cor=ui.cor_variacao(pl))

# Barra de progresso — só com números que são verdade.
# O aporte mensal é o compromisso definido na filosofia. O cash disponível mostra
# quanto já está pronto para o próximo. Nada de metas inventadas.
ui.barra_progresso(
    k4, "PRÓXIMO APORTE", cash, 100.0,
    nota="já disponível em conta",
    cor=ui.VERDE if cash >= 100 else ui.AZUL)

st.write("")

# ---------------------------------------------------- movers + briefing
esq, dir_ = st.columns([1.05, 1], gap="large")

with esq:
    st.markdown("<div class='sect'>O que mexeu hoje</div>", unsafe_allow_html=True)
    if movs:
        ordenado = sorted(movs, key=lambda m: m["impacto"])
        fig = go.Figure(go.Bar(
            y=[m["ticker"] for m in ordenado],
            x=[m["impacto"] for m in ordenado],
            orientation="h",
            marker=dict(color=[ui.VERDE if m["impacto"] >= 0 else ui.VERMELHO
                               for m in ordenado], cornerradius=6),
            customdata=[[m["var"] * 100, m["nome"]] for m in ordenado],
            hovertemplate="<b>%{customdata[1]}</b><br>%{x:+.2f} € "
                          "(%{customdata[0]:+.2f}%)<extra></extra>"))
        fig.update_layout(
            margin=dict(l=0, r=10, t=4, b=0), height=300, bargap=0.42,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False, font=dict(size=13, color=ui.APAGADO),
            hoverlabel=dict(bgcolor="#0f1319", font=dict(size=15, color="#fff")),
            xaxis=dict(title="impacto em euros", gridcolor="rgba(255,255,255,0.05)",
                       griddash="dot", zeroline=True,
                       zerolinecolor="rgba(255,255,255,0.22)"),
            yaxis=dict(showgrid=False, tickfont=dict(size=13, color=ui.TEXTO)))
        st.plotly_chart(fig, use_container_width=True,
                        config={"displayModeBar": False})
        st.caption("Barras em euros, não em percentagem: uma subida de 5% numa "
                   "posição pequena pesa pouco no total. É o impacto que conta.")
    else:
        st.info("Sem dados de variação — o mercado pode estar fechado ou a fonte indisponível.")

with dir_:
    st.markdown("<div class='sect'>Mercado</div>", unsafe_allow_html=True)
    ic = st.columns(len(indices))
    for c, i in zip(ic, indices):
        v = i["var"]
        c.markdown(
            f"""<div class="card" style="padding:14px 16px">
              <div class="sub">{i['nome']}</div>
              <div style="font-size:1.5rem;font-weight:700;color:{ui.cor_variacao(v)}">
                {f'{v*100:+.2f}%' if v is not None else '—'}</div>
            </div>""", unsafe_allow_html=True)

    st.markdown("<div class='sect'>Notícias das tuas empresas</div>",
                unsafe_allow_html=True)
    if noticias:
        for n in noticias[:6]:
            quando = n["quando"].strftime("%d/%m %H:%M") if n["quando"] else ""
            titulo = n["titulo"]
            if n.get("link"):
                titulo = f"<a href='{n['link']}' target='_blank' " \
                         f"style='color:{ui.TEXTO};text-decoration:none'>{titulo}</a>"
            st.markdown(
                f"""<div style="border-left:3px solid {ui.AZUL};padding:6px 0 6px 12px;
                     margin-bottom:10px">
                  <div style="font-size:1.02rem;line-height:1.4">{titulo}</div>
                  <div class="sub" style="font-size:0.88rem;margin-top:3px">
                    {n['ticker']} · {n['fonte']} · {quando}</div>
                </div>""", unsafe_allow_html=True)
    else:
        st.caption("Sem notícias recentes das tuas posições nas últimas 48 horas.")

# ---------------------------------------------------------------- resumo
st.write("")
st.markdown(
    f"""<div class="card" style="border-left:4px solid {ui.AZUL}">
      <div style="font-size:1.08rem;line-height:1.6;color:{ui.TEXTO}">
        {market.resumo_texto(var_dia, impacto_dia, movs, indices)}
      </div>
      <div class="sub" style="margin-top:10px">
        Um dia não é informação. A tua estratégia decide-se ao mês, no aporte —
        não aqui. Isto serve para saberes, não para agires.
      </div>
    </div>""", unsafe_allow_html=True)

st.caption(f"Preços obtidos às {obtido:%H:%M:%S} · fonte Yahoo (atraso ~15 min). "
           "Fora do horário de mercado mostra o último fecho.")
