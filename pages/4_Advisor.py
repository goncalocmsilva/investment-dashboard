"""Advisor — o que as tuas regras dizem, e a conversa com o advisor."""
import json
import os
import sys

from dotenv import load_dotenv
load_dotenv()

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import memory
import prices
import enrich
import analyzer
import insights
import ui
from telegram_alert import send_telegram

st.set_page_config(page_title="Advisor", page_icon="\U0001F4AC", layout="wide",
                   initial_sidebar_state="collapsed")
memory.init_db()
ui.inicio("Advisor", "As tuas regras aplicadas à carteira de hoje",
          pagina_atual="pages/4_Advisor.py")


@st.cache_data(ttl=300)
def carregar():
    with open(os.path.join(BASE, "portfolio.json"), "r", encoding="utf-8") as f:
        p = json.load(f)
    prices.update_prices(p)
    tickers = [h["ticker"] for h in p["holdings"]]
    metas = enrich.get_metas(tickers)
    custos = {}
    tx_p = os.path.join(BASE, "transactions.json")
    tx = {}
    if os.path.exists(tx_p):
        try:
            with open(tx_p, "r", encoding="utf-8") as f:
                tx = json.load(f)
            for t, i in (tx.get("por_ticker") or {}).items():
                if i.get("total_investido_eur") and not i.get("total_vendido_eur"):
                    custos[t] = i["total_investido_eur"]
        except Exception:
            pass
    rows = prices.rows_from(p, metas, prices._eur_usd_rate(), custos_reais=custos)
    return p, rows, tx


portfolio, rows, tx = carregar()
cash = portfolio.get("cash_usd", 0) or 0
total = sum(r["value"] for r in rows) + cash


def erro_amigavel(e):
    t = str(e)
    if "429" in t or "quota" in t.lower() or isinstance(e, analyzer.QuotaEsgotada):
        st.warning(
            "**Limite diário do Gemini esgotado.** O plano gratuito tem um número "
            "limitado de pedidos por dia. Renova-se à meia-noite do Pacífico (~8h "
            "em Portugal). O resto do dashboard continua a funcionar.")
    else:
        st.error(t)


# ------------------------------------------------------------- insights
aportes = insights.contar_aportes(tx)
avisos = insights.gerar(rows, cash, total, aportes)
if avisos:
    icones = {"alerta": "🔴", "aviso": "🟡", "info": "🔵", "ok": "🟢"}
    cols = st.columns(2)
    for k, a in enumerate(avisos):
        cor = insights.CORES[a["nivel"]]
        regra = (f"<div class='sub' style='margin-top:8px;font-style:italic'>"
                 f"↳ {a['regra']}</div>") if a["regra"] else ""
        cols[k % 2].markdown(
            f"""<div class="card" style="margin-bottom:12px;border-left:4px solid {cor}">
              <div style="font-weight:700;font-size:1.06rem;margin-bottom:6px">
                {icones[a['nivel']]} {a['titulo']}</div>
              <div style="color:#c8cfdd;font-size:1rem;line-height:1.5">{a['texto']}</div>
              {regra}
            </div>""", unsafe_allow_html=True)
    st.caption("Verificações automáticas contra o teu one-pager. Não usam IA — "
               "são instantâneas e não gastam quota.")

st.divider()

# --------------------------------------------------------- ações rápidas
a1, a2, a3 = st.columns(3)
if a1.button("Gerar brief da carteira", use_container_width=True):
    with st.spinner("A analisar..."):
        try:
            st.session_state["brief"] = analyzer.analyze_portfolio(portfolio)
            memory.log_event("morning_brief")
        except Exception as e:
            erro_amigavel(e)
if a2.button("Enviar p/ Telegram", use_container_width=True):
    with st.spinner("A enviar..."):
        try:
            ok, msg = send_telegram(analyzer.morning_brief_text(portfolio))
            (st.success if ok else st.warning)(msg)
        except Exception as e:
            erro_amigavel(e)
if a3.button("Limpar conversa", use_container_width=True):
    memory.clear_conversation()
    st.session_state.pop("pending_q", None)
    st.rerun()

if st.session_state.get("brief"):
    b = st.session_state["brief"]
    st.markdown("<div class='sect'>Último brief</div>", unsafe_allow_html=True)
    if b.get("summary"):
        st.write(b["summary"])
    for i in b.get("insights", []):
        st.markdown(f"- {i}")

# ------------------------------------------------------------- perguntas
st.markdown("<div class='sect'>Perguntas rápidas</div>", unsafe_allow_html=True)
maior = max(rows, key=lambda r: r["weight"])
pior = min(rows, key=lambda r: r["pl_pct"])
q = st.columns(3)
atalhos = [
    (q[0], "O que está fora da estratégia?",
     "Olhando para a minha carteira e para a minha filosofia, que posições estão "
     "fora da estratégia e porquê? Sê específico e nomeia as regras."),
    (q[1], f"Devo preocupar-me com a {pior['ticker']}?",
     f"A {pior['name']} está a {pior['pl_pct']:+.1f}%. Segundo as minhas regras, "
     "isto é motivo de ação ou é ruído? O que teria de acontecer para eu vender?"),
    (q[2], "Onde pôr o próximo aporte?",
     "Tendo em conta a minha filosofia, a carteira atual e os meus padrões "
     "registados, que perguntas devo fazer antes de decidir o próximo aporte?"),
]
for col, rotulo, pergunta in atalhos:
    if col.button(rotulo, use_container_width=True):
        st.session_state["pending_q"] = pergunta
        st.rerun()

# ---------------------------------------------------------------- conversa
msgs = memory.get_recent_messages(n=30)
mostrar = msgs[-6:] if len(msgs) > 6 else msgs
if len(msgs) > 6:
    with st.expander(f"↑ {len(msgs)-6} mensagens anteriores"):
        for m in msgs[:-6]:
            quem = "Tu" if m["role"] == "user" else "Advisor"
            st.markdown(f"**{quem}:** {m['content'][:400]}"
                        + ("…" if len(m["content"]) > 400 else ""))
for m in mostrar:
    with st.chat_message("user" if m["role"] == "user" else "assistant"):
        st.markdown(m["content"])

pergunta = st.chat_input("Pergunta ao teu advisor...") or st.session_state.pop("pending_q", None)
if pergunta:
    memory.save_message("user", pergunta)
    with st.chat_message("user"):
        st.markdown(pergunta)
    with st.chat_message("assistant"):
        caixa = st.empty()
        acc = ""
        try:
            for p in analyzer.chat_stream(pergunta, portfolio):
                acc += p
                caixa.markdown(acc)
        except Exception as e:
            caixa.empty()
            erro_amigavel(e)
            acc = f"(sem resposta: {str(e)[:120]})"
    memory.save_message("assistant", acc)
