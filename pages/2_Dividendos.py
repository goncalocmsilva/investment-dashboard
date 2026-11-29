"""Calendário de dividendos — quanto vais receber, de onde e quando."""
import datetime as dt
import json
import os
import sys

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import plotly.graph_objects as go
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import prices
import enrich
import dividends as dv
import ui

st.set_page_config(page_title="Dividendos", page_icon="\U0001F4C5", layout="wide",
                   initial_sidebar_state="collapsed")
ui.inicio("Calendário de dividendos",
          "Projeção dos próximos 12 meses a partir do histórico real de cada empresa · "
          "retenção na fonte de 15% já descontada",
          pagina_atual="pages/2_Dividendos.py")


@st.cache_data(ttl=1800, show_spinner="A construir o calendário...")
def build():
    with open(os.path.join(BASE, "portfolio.json"), "r", encoding="utf-8") as f:
        p = json.load(f)
    tickers = [h["ticker"] for h in p["holdings"]]
    metas = enrich.get_metas(tickers)
    usd_eur = prices._eur_usd_rate()
    linhas = dv.calendario(p["holdings"], metas, yf.Ticker,
                           usd_eur=usd_eur, eur_tickers=prices.EUR_TICKERS)
    return linhas, dv.por_mes(linhas)


try:
    linhas, agg = build()
except Exception as e:
    st.error(f"Não consegui construir o calendário: {e}")
    st.stop()

anual_b = sum(l["anual_bruto"] for l in linhas)
anual_l = sum(l["anual_liquido"] for l in linhas)
pagadoras = [l for l in linhas if l["anual_bruto"] > 0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Dividendos/ano (líquido)", f"€ {anual_l:,.2f}")
c2.metric("Bruto anual", f"€ {anual_b:,.2f}")
c3.metric("Imposto retido/ano", f"€ {anual_b - anual_l:,.2f}")
c4.metric("Posições que pagam", f"{len(pagadoras)} de {len(linhas)}")
st.caption(f"Média de € {anual_l/12:,.2f} por mês · o equivalente a "
           f"{anual_l/12/1:,.2f} € de rendimento passivo mensal a este ritmo")

# ------------------------------------------------ gráfico mensal
st.markdown('<div class="sect">Quanto recebes em cada mês</div>', unsafe_allow_html=True)
meses = sorted(agg.keys())
vals = [agg[m]["liquido"] for m in meses]
labels = [dv.rotulo_mes(m) for m in meses]
fig = go.Figure(go.Bar(x=labels, y=vals, marker_color="#22c55e",
                       text=[f"€{v:,.2f}" if v else "" for v in vals],
                       textposition="outside"))
fig.update_layout(margin=dict(l=0, r=0, t=20, b=0), height=320,
                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                  yaxis_title="EUR líquido", font=dict(size=13))
st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------ grelha do mês
import calendar as _cal

LOGO_DOM = dict(enrich.DOMAIN_MAP)
for _l in linhas:                       # dominio vindo do yfinance, se existir
    _m = (enrich.get_metas([_l["ticker"]]) or {}).get(_l["ticker"], {})
    if _m.get("domain"):
        LOGO_DOM.setdefault(_l["ticker"], _m["domain"])

por_dia = {}
for l in linhas:
    for p in l["pagamentos"]:
        por_dia.setdefault(p["data"], []).append({
            "ticker": l["ticker"], "nome": l["nome"], "vps": p["vps"],
            "liquido": p["liquido"], "bruto": p["bruto"],
            "passado": p.get("passado", False),
        })

hoje = dt.date.today()
if "cal_off" not in st.session_state:
    st.session_state["cal_off"] = 0
off = st.session_state["cal_off"]
ano = hoje.year + (hoje.month - 1 + off) // 12
mes = (hoje.month - 1 + off) % 12 + 1
inicio_mes = dt.date(ano, mes, 1)
total_mes = sum(x["liquido"] for d, itens in por_dia.items()
                for x in itens if d.year == ano and d.month == mes)

st.markdown("""
<style>
  div[data-testid="column"] .stButton > button {
     font-size:1.25rem !important; font-weight:700 !important; padding:8px 0 !important;
     border-radius:10px; border:1px solid #2b3242; background:#1b2130; color:#e6e9ef;}
  div[data-testid="column"] .stButton > button:hover {border-color:#4f8cff; color:#fff;}
</style>""", unsafe_allow_html=True)

n1, n2, n3, n4, n5 = st.columns([0.7, 0.7, 2.4, 1.6, 4.6])
if n1.button("◀", use_container_width=True, disabled=(off <= 0),
             help="Mês anterior"):
    st.session_state["cal_off"] = max(0, off - 1)
    st.rerun()
if n2.button("▶", use_container_width=True, disabled=(off >= 12),
             help="Mês seguinte"):
    st.session_state["cal_off"] = min(12, off + 1)
    st.rerun()
n3.markdown(f"<div style='font-size:1.6rem;font-weight:700;padding-top:2px'>"
            f"{dv.MESES_PT[mes-1].capitalize()} {ano}</div>", unsafe_allow_html=True)
n4.markdown(f"<div style='padding-top:6px'>"
            f"<span style='background:#14361f;color:#22c55e;border-radius:8px;"
            f"padding:7px 14px;font-weight:700;font-size:1.05rem'>"
            f"+ € {total_mes:,.2f}</span></div>", unsafe_allow_html=True)
if off > 0 and n5.button("Voltar a este mês", use_container_width=False):
    st.session_state["cal_off"] = 0
    st.rerun()

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
cells = []
for d in DIAS:
    cells.append(f"<div class='cal-h'>{d}</div>")
primeiro = _cal.monthrange(ano, mes)[0]          # 0 = segunda
ndias = _cal.monthrange(ano, mes)[1]
for _ in range(primeiro):
    cells.append("<div class='cal-c cal-off'></div>")
for dia in range(1, ndias + 1):
    data = dt.date(ano, mes, dia)
    eventos = por_dia.get(data, [])
    hoje_cls = " cal-today" if data == hoje else ""
    tot = sum(e["liquido"] for e in eventos)
    topo = (f"<span class='cal-n'>{dia}</span>"
            + (f"<span class='cal-t'>+€{tot:,.2f}</span>" if eventos else ""))
    chips = ""
    for e in eventos:
        dom = LOGO_DOM.get(e["ticker"]) or ""
        img = (f"<img src='https://www.google.com/s2/favicons?domain={dom}&sz=128'>"
               if dom else f"<span class='chip-i'>{e['ticker'][:1]}</span>")
        pago = " chip-pago" if e.get("passado") else ""
        chips += (f"<div class='chip{pago}'>{img}<div><div class='chip-n'>{e['ticker']}"
                  f"</div><div class='chip-v'>€{e['liquido']:,.2f} · "
                  f"{e['vps']:.4g}/ação</div></div></div>")
    cells.append(f"<div class='cal-c{hoje_cls}'><div class='cal-top'>{topo}</div>{chips}</div>")
resto = (7 - (len(cells) - 7) % 7) % 7
cells += ["<div class='cal-c cal-off'></div>"] * resto

st.markdown(f"""
<style>
  .cal {{display:grid; grid-template-columns:repeat(7,1fr); gap:6px; margin-top:8px;}}
  .cal-h {{color:#8b93a7; font-size:0.9rem; font-weight:700; text-align:center;
           padding:6px 0; letter-spacing:.5px;}}
  .cal-c {{background:#141821; border:1px solid #222836; border-radius:10px;
           min-height:104px; padding:8px;}}
  .cal-off {{background:#10131a; border-color:#181d27;}}
  .cal-today {{border-color:#4f8cff; box-shadow:0 0 0 1px #4f8cff inset;}}
  .cal-top {{display:flex; justify-content:space-between; align-items:center;
             margin-bottom:6px;}}
  .cal-n {{color:#c8cfdd; font-size:0.95rem; font-weight:600;}}
  .cal-t {{color:#22c55e; font-size:0.85rem; font-weight:700;}}
  .chip {{display:flex; align-items:center; gap:7px; background:#1b2130;
          border-left:3px solid #22c55e; border-radius:8px; padding:6px 7px;
          margin-bottom:5px;}}
  .chip img {{width:26px; height:26px; border-radius:6px; background:#fff;
              object-fit:contain; padding:2px; flex-shrink:0;}}
  .chip-i {{width:26px; height:26px; border-radius:6px; background:#fff; color:#111;
            font-weight:700; display:flex; align-items:center; justify-content:center;
            font-size:0.9rem; flex-shrink:0;}}
  .chip-pago {{border-left-color:#64748b; opacity:.72;}}
  .chip-n {{font-size:0.86rem; font-weight:700; color:#e6e9ef; line-height:1.1;}}
  .chip-v {{font-size:0.76rem; color:#8b93a7; line-height:1.2;}}
</style>
<div class="cal">{''.join(cells)}</div>
""", unsafe_allow_html=True)

st.write("")

# ------------------------------------------------ próximos pagamentos
st.markdown('<div class="sect">Todos os pagamentos previstos</div>', unsafe_allow_html=True)
todos = []
for l in linhas:
    for p in l["pagamentos"]:
        todos.append({
            "Data prevista": p["data"].strftime("%d/%m/%Y"),
            "Empresa": l["nome"],
            "Ticker": l["ticker"],
            "Por ação": round(p["vps"], 4),
            "Ações": l["shares"],
            "Bruto (EUR)": round(p["bruto"], 2),
            "Imposto (EUR)": round(-p["imposto"], 2),
            "Líquido (EUR)": round(p["liquido"], 2),
            "_ord": p["data"],
        })
todos.sort(key=lambda x: x["_ord"])
if todos:
    proximos = [{k: v for k, v in t.items() if k != "_ord"} for t in todos]
    st.dataframe(proximos, use_container_width=True, hide_index=True)
else:
    st.info("Nenhum pagamento previsto — nenhuma das tuas posições pagou dividendos "
            "nos últimos 12 meses.")

# ------------------------------------------------ por empresa
st.markdown('<div class="sect">De onde vem o dinheiro</div>', unsafe_allow_html=True)
cols = st.columns(3)
for k, l in enumerate(sorted(linhas, key=lambda x: -x["anual_liquido"])):
    dom = (enrich.DOMAIN_MAP.get(l["ticker"]) or "")
    logo = f"https://www.google.com/s2/favicons?domain={dom}&sz=128" if dom else ""
    parte = (l["anual_liquido"] / anual_l * 100) if anual_l else 0
    cor = "#22c55e" if l["anual_bruto"] > 0 else "#64748b"
    img = (f'<img src="{logo}" style="width:34px;height:34px;border-radius:8px;'
           f'background:#fff;object-fit:contain;padding:3px">' if logo else "")
    cols[k % 3].markdown(
        f"""<div class="card" style="margin-bottom:14px; border-left:4px solid {cor}">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:10px">
            {img}
            <div><div style="font-weight:600;font-size:1.05rem">{l['nome']}</div>
            <div style="color:#8b93a7;font-size:0.9rem">{l['ticker']} · {l['frequencia']}</div></div>
          </div>
          <div style="font-size:1.8rem;font-weight:700;color:{cor}">
            € {l['anual_liquido']:,.2f}<span style="font-size:0.95rem;color:#8b93a7">/ano líq.</span></div>
          <div style="color:#8b93a7;font-size:0.95rem;margin-top:6px">
            {l['shares']:g} ações · € {l['vps_ano']:,.4f} por ação/ano<br>
            {parte:.0f}% do teu rendimento de dividendos</div>
        </div>""", unsafe_allow_html=True)

st.divider()
st.caption(
    "Como isto é calculado: pego nos dividendos que cada empresa pagou nos últimos 12 meses "
    "e repito-os no próximo ano, com o número de ações que tens hoje. As empresas podem "
    "alterar o valor ou a data, e uma subida do dividendo faz o real ficar acima desta estimativa. "
    "O ETF IXUA.DE é de acumulação: reinveste os dividendos internamente, por isso não recebes "
    "nada em dinheiro. Retenção assumida de 15%, como aparece nos teus extratos da XTB."
)
