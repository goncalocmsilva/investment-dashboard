"""Carteira — alocação, posições e análise detalhada de cada empresa."""
import json
import os
import sys
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import plotly.graph_objects as go

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import memory
import prices
import enrich
import indicators
import fundamentals
import ui

st.set_page_config(page_title="Carteira", page_icon="\U0001F4BC", layout="wide",
                   initial_sidebar_state="collapsed")
ui.inicio("Carteira", "Onde está o teu dinheiro e o que valem as empresas",
          pagina_atual="pages/1_Carteira.py")

PALETA = ui.PALETA        # Okabe-Ito, segura para daltonismo (ver ui.py)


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
    return p, rows


@st.cache_data(ttl=3600)
def transacoes():
    p = os.path.join(BASE, "transactions.json")
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


@st.cache_data(ttl=1800, show_spinner="A ir buscar indicadores...")
def carregar_indicadores(t):
    return indicators.get(t)


@st.cache_data(ttl=86400, show_spinner="A ir buscar o histórico financeiro...")
def carregar_fundamentos(t):
    return fundamentals.historico(t)


portfolio, rows = carregar()
cash = portfolio.get("cash_usd", 0) or 0
total = sum(r["value"] for r in rows) + cash
tx = transacoes()

# ---------------------------------------------------------- evolução + alocação
e, d = st.columns([1.4, 1], gap="large")

with e:
    st.markdown("<div class='sect'>Evolução do valor</div>", unsafe_allow_html=True)
    snaps = memory.get_snapshots()
    por_dia = {}
    for s in snaps:
        por_dia[s["ts"][:10]] = s["total_value"]
    xs, ys = sorted(por_dia), [por_dia[k] for k in sorted(por_dia)]
    if len(xs) >= 2:
        fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", fill="tozeroy",
                                   line=dict(color=ui.AZUL, width=2),
                                   hovertemplate="<b>%{x}</b><br>€ %{y:,.2f}<extra></extra>"))
        fig.update_layout(margin=dict(l=0, r=0, t=4, b=0), height=300,
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font=dict(size=12, color=ui.APAGADO),
                          hoverlabel=dict(bgcolor="#0f1319", font=dict(size=15, color="#fff")),
                          yaxis=dict(title="EUR", gridcolor="rgba(255,255,255,0.05)",
                                     griddash="dot"),
                          xaxis=dict(showgrid=False))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption(f"{len(xs)} dias registados · grava-se sozinho sempre que abres")
    else:
        st.info(f"Histórico a começar — {len(xs)} dia registado. "
                "Passa a gravar um ponto por dia, automaticamente.")

with d:
    st.markdown("<div class='sect'>Alocação</div>", unsafe_allow_html=True)
    ordenado = sorted(rows, key=lambda r: -r["value"])
    labels = [r["ticker"] for r in ordenado] + (["Cash"] if cash else [])
    vals = [r["value"] for r in ordenado] + ([cash] if cash else [])
    cores = (PALETA * 3)[:len(vals)]

    # barra empilhada em vez de donut: comparar comprimentos e mais facil
    # para o olho do que comparar angulos
    st.plotly_chart(ui.barra_alocacao(vals, labels, cores),
                    use_container_width=True, config={"displayModeBar": False})

    total_pos = sum(vals) or 1
    linhas_leg = ""
    for v, e, c in zip(vals, labels, cores):
        linhas_leg += (
            f"<div style='display:flex;align-items:center;gap:9px;"
            f"padding:5px 0;border-bottom:1px solid #171c25'>"
            f"<span style='width:11px;height:11px;border-radius:3px;"
            f"background:{c};flex-shrink:0'></span>"
            f"<span style='flex:1;color:{ui.TEXTO};font-size:0.98rem'>{e}</span>"
            f"<span style='color:{ui.APAGADO};font-size:0.95rem'>€ {v:,.2f}</span>"
            f"<span style='color:{ui.TEXTO};font-weight:600;font-size:0.98rem;"
            f"width:52px;text-align:right'>{v/total_pos*100:.1f}%</span></div>")
    st.markdown(linhas_leg, unsafe_allow_html=True)

# ---------------------------------------------------------------- posições
st.markdown("<div class='sect'>Posições</div>", unsafe_allow_html=True)
cols = st.columns(3)
for i, r in enumerate(ordenado):
    dom = r.get("domain")
    logo = (f"https://www.google.com/s2/favicons?domain={dom}&sz=128" if dom else "")
    img = (f"<img src='{logo}' style='width:40px;height:40px;border-radius:10px;"
           f"background:#fff;object-fit:contain;padding:4px'>" if logo else
           f"<div style='width:40px;height:40px;border-radius:10px;background:#fff;"
           f"color:#111;display:flex;align-items:center;justify-content:center;"
           f"font-weight:700'>{r['ticker'][:1]}</div>")
    cor = ui.cor_variacao(r["pl_abs"])
    cols[i % 3].markdown(
        f"""<div class="card" style="margin-bottom:14px">
          <div style="display:flex;align-items:center;gap:13px;margin-bottom:10px">
            {img}
            <div style="flex:1;min-width:0">
              <div style="font-weight:600;font-size:1.08rem;white-space:nowrap;
                   overflow:hidden;text-overflow:ellipsis">{r['name']}</div>
              <div class="sub" style="font-size:0.9rem">{r['ticker']} · {r['sector']}</div>
            </div>
            <div style="text-align:right">
              <div style="font-weight:700;font-size:1.12rem">€ {r['value']:,.2f}</div>
              <div style="color:{cor};font-size:0.95rem">
                {r['pl_abs']:+,.2f} € · {r['pl_pct']:+.1f}%</div>
            </div>
          </div>
          <div style="height:7px;border-radius:4px;background:#232838;overflow:hidden">
            <div style="height:100%;width:{min(r['weight'],100):.0f}%;background:{ui.AZUL}"></div>
          </div>
          <div class="sub" style="margin-top:7px;font-size:0.93rem">
            peso {r['weight']:.1f}% · yield {r['yield_pct']:.2f}% ·
            dividendo/ano € {r['income']:,.2f}</div>
        </div>""", unsafe_allow_html=True)

st.divider()

# ------------------------------------------------------- análise da empresa
st.markdown("<div class='sect'>Analisar uma empresa</div>", unsafe_allow_html=True)
tickers = [r["ticker"] for r in ordenado]
if st.session_state.get("sel_ticker") not in tickers:
    st.session_state["sel_ticker"] = tickers[0]
bc = st.columns(len(ordenado))
for k, r in enumerate(ordenado):
    if bc[k].button(r["ticker"], key=f"p_{r['ticker']}", use_container_width=True,
                    type="primary" if st.session_state["sel_ticker"] == r["ticker"]
                    else "secondary"):
        st.session_state["sel_ticker"] = r["ticker"]
        st.rerun()
sel = next(r for r in ordenado if r["ticker"] == st.session_state["sel_ticker"])
st.markdown(f"#### {sel['name']}")

aba1, aba2, aba3 = st.tabs(["Os meus aportes", "Evolução do negócio", "Indicadores"])

with aba1:
    info = (tx.get("por_ticker") or {}).get(sel["ticker"], {})
    compras = info.get("compras", [])
    if compras:
        linhas, acum = [], 0.0
        for c in compras:
            acum += c.get("custo_eur") or 0
            linhas.append({"Data": c.get("data"), "Quantidade": c.get("qtd"),
                           "Preço": c.get("preco"),
                           "Custo (EUR)": round(c.get("custo_eur") or 0, 2),
                           "Investido acum.": round(acum, 2)})
        st.dataframe(linhas, use_container_width=True, hide_index=True)
        t1, t2, t3 = st.columns(3)
        t1.metric("Total investido", f"€ {info.get('total_investido_eur', 0):,.2f}")
        t2.metric("Dividendos recebidos", f"€ {info.get('div_liquido_eur', 0):,.2f}")
        t3.metric("Imposto retido", f"€ {abs(info.get('imposto_eur', 0)):,.2f}")
    else:
        st.caption("Sem histórico. Corre `python import_xtb.py <extrato.xlsx>`.")

with aba2:
    try:
        h = carregar_fundamentos(sel["ticker"])

        def barras(col, titulo, sub, serie, pct=False, moeda=False, cor=ui.AZUL):
            with col.container(border=True):
                if not serie or len(serie) < 2:
                    st.markdown(f"**{titulo}**<br><span class='sub'>sem dados</span>",
                                unsafe_allow_html=True)
                    return
                var, sentido = fundamentals.tendencia(serie)
                cb = {"subiu": ui.VERDE, "desceu": ui.VERMELHO}.get(sentido, ui.AMARELO)
                if pct:
                    ys = [v * 100 for _, v in serie]
                    hov = "<b>%{x}</b><br>%{y:.1f}%<extra></extra>"
                elif moeda:
                    ys = [v / 1e9 for _, v in serie]
                    hov = "<b>%{x}</b><br>%{y:.2f} mil milhões<extra></extra>"
                else:
                    ys = [v for _, v in serie]
                    hov = "<b>%{x}</b><br>%{y:.2f}<extra></extra>"
                badge = (f"<span style='background:{cb}1f;color:{cb};border-radius:999px;"
                         f"padding:4px 10px;font-size:0.85rem;font-weight:700'>"
                         f"{var*100:+.0f}%</span>") if var is not None else ""
                st.markdown(
                    f"<div style='display:flex;justify-content:space-between;"
                    f"align-items:flex-start;gap:8px'><div>"
                    f"<div style='font-weight:700;font-size:1.05rem'>{titulo}</div>"
                    f"<div class='sub' style='font-size:0.86rem'>{sub}</div></div>"
                    f"{badge}</div>", unsafe_allow_html=True)
                b = dict(x=[str(a) for a, _ in serie], y=ys,
                         marker=dict(color=cor, cornerradius=10),
                         hovertemplate=hov, width=0.42)
                try:
                    f = go.Figure(go.Bar(**b))
                except Exception:
                    b["marker"].pop("cornerradius", None)
                    f = go.Figure(go.Bar(**b))
                f.update_layout(margin=dict(l=0, r=0, t=6, b=0), height=170,
                                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                showlegend=False, bargap=0.55,
                                font=dict(size=11, color="#5b6472"),
                                hoverlabel=dict(bgcolor="#0f1319", bordercolor=cor,
                                                font=dict(size=15, color="#fff")),
                                yaxis=dict(gridcolor="rgba(255,255,255,0.05)",
                                           griddash="dot", zeroline=False, nticks=4,
                                           range=[min(0, min(ys)), max(ys) * 1.15]),
                                xaxis=dict(type="category", showgrid=False,
                                           tickfont=dict(size=12, color=ui.APAGADO)))
                st.plotly_chart(f, use_container_width=True,
                                config={"displayModeBar": False})

        c1, c2, c3 = st.columns(3, gap="medium")
        barras(c1, "Receita", "vendas por ano", h["receita"], moeda=True)
        barras(c2, "Lucro líquido", "o que sobra no fim", h["lucro"], moeda=True)
        barras(c3, "Free Cash Flow", "dinheiro livre", h["fcf"], moeda=True)
        st.write("")
        c4, c5, c6 = st.columns(3, gap="medium")
        barras(c4, "Margem bruta", "sobra do custo de produzir",
               h["margem_bruta"], pct=True, cor="#8b5cf6")
        barras(c5, "Margem líquida", "sobra depois de tudo",
               h["margem_liquida"], pct=True, cor="#8b5cf6")
        barras(c6, "Dividendo por ação", "só anos completos",
               h["dividendo"], cor="#14b8a6")
        st.caption("Receita, lucro, cash flow e margens limitados a 4 anos (máximo da "
                   "fonte gratuita). Dividendo até 10 anos. A tua regra 1 precisa da "
                   "tendência, não de um número isolado.")
    except Exception as ex:
        st.caption(f"Sem histórico financeiro para esta posição: {ex}")

with aba3:
    try:
        met, blocos = carregar_indicadores(sel["ticker"])
        por_bloco = {}
        for b in blocos:
            por_bloco.setdefault(b["bloco"], []).append(b)
        for bloco, itens in por_bloco.items():
            st.caption(bloco.upper())
            cc = st.columns(3)
            for k, it in enumerate(itens):
                cc[k % 3].markdown(
                    f"""<div class="card" style="padding:15px 17px;margin-bottom:11px;
                         border-left:4px solid {it['cor']}">
                      <div class="sub" style="font-size:0.97rem">{it['nome']}</div>
                      <div style="font-size:1.85rem;font-weight:700;color:{it['cor']};
                           margin:3px 0 8px 0">{it['valor']}</div>
                      <div class="sub" style="font-size:0.92rem;font-style:italic;
                           margin-bottom:6px">{it['significa']}</div>
                      <div style="color:#d5dbe6;font-size:0.98rem;line-height:1.5">
                        {it['porque']}</div>
                    </div>""", unsafe_allow_html=True)
    except Exception as ex:
        st.caption(f"Não consegui obter os indicadores: {ex}")
