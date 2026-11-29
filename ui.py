"""ui.py — estilo e navegacao partilhados por todas as paginas."""
import streamlit as st

# paleta verificada para contraste AA sobre o fundo escuro
FUNDO = "#0f1319"
TEXTO = "#e6e9ef"
APAGADO = "#8b93a7"
AZUL = "#4f8cff"
VERDE = "#22c55e"
VERMELHO = "#ef4444"
AMARELO = "#eab308"
BORDA = "#1e2430"

# Paleta Okabe-Ito, desenhada para ser legivel com daltonismo.
# Verificada com check_palette.py (CVD-safe) e check_contrast.py (>=3:1 sobre
# o fundo escuro, o minimo para marcas graficas). A anterior reprovava:
# o laranja e o amarelo ficavam indistinguiveis em deuteranopia.
PALETA = ["#56B4E9", "#E69F00", "#009E73", "#F0E442", "#0072B2",
          "#D55E00", "#CC79A7", "#BBBBBB", "#8FD6FF"]

PAGINAS = [
    ("app.py", "Hoje"),
    ("pages/1_Carteira.py", "Carteira"),
    ("pages/2_Dividendos.py", "Dividendos"),
    ("pages/3_Benchmark.py", "Benchmark"),
    ("pages/4_Advisor.py", "Advisor"),
]

CSS = f"""
<style>
  [data-testid="stHeader"], [data-testid="stToolbar"] {{display:none;}}
  section[data-testid="stSidebar"] {{display:none;}}
  .block-container {{padding:1.1rem 2.6rem 2rem 2.6rem; max-width:100%; font-size:1.02rem;}}

  .stPageLink a {{background:#141821; border:1px solid {BORDA}; border-radius:10px;
    padding:9px 12px !important; font-weight:600; display:flex;
    justify-content:center; align-items:center;}}
  .stPageLink a:hover {{background:#1b2130; border-color:{AZUL};}}
  .stPageLink a p {{font-size:1rem !important; margin:0 !important;}}

  .card {{background:{FUNDO}; border:1px solid {BORDA}; border-radius:16px; padding:20px 22px;}}
  .sect {{font-size:1.35rem; font-weight:700; color:{TEXTO}; margin:16px 0 10px 0;}}
  .sub {{color:{APAGADO}; font-size:0.95rem;}}

  /* KPI principal */
  .kpi-l {{color:{APAGADO}; font-size:0.95rem; letter-spacing:.3px;}}
  .kpi-v {{font-size:2.6rem; font-weight:700; color:{TEXTO}; line-height:1.1; margin-top:4px;}}
  .kpi-s {{font-size:1.02rem; margin-top:6px;}}

  [data-testid="stMetricValue"] {{font-size:1.9rem !important;}}
  [data-testid="stMetricLabel"] p {{font-size:1rem !important; color:{APAGADO};}}
  [data-testid="stCaptionContainer"] p {{font-size:0.95rem !important;}}
  .stMarkdown p, .stMarkdown li {{font-size:1.02rem;}}

  [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {{
    font-size:1.16rem !important; line-height:1.7 !important; color:#e2e7f0;}}
  [data-testid="stChatMessage"] h2 {{font-size:1.45rem !important;}}
  [data-testid="stChatMessage"] h3 {{font-size:1.28rem !important;}}
</style>
"""


def inicio(titulo, subtitulo="", pagina_atual="app.py"):
    """CSS + menu no topo. Chamar no inicio de cada pagina."""
    st.markdown(CSS, unsafe_allow_html=True)
    # uma coluna por pagina + 3 de folga a direita para quem queira usar
    cols = st.columns(len(PAGINAS) + 3)
    for i, (ficheiro, nome) in enumerate(PAGINAS):
        cols[i].page_link(ficheiro, label=nome, use_container_width=True,
                          disabled=(ficheiro == pagina_atual))
    st.markdown(f"<div class='sect' style='margin-top:14px'>{titulo}</div>"
                + (f"<div class='sub' style='margin-top:-8px;margin-bottom:6px'>{subtitulo}</div>"
                   if subtitulo else ""),
                unsafe_allow_html=True)
    return cols[len(PAGINAS):]


def cor_variacao(v):
    if v is None:
        return APAGADO
    return VERDE if v > 0 else (VERMELHO if v < 0 else APAGADO)


def kpi(col, label, valor, sub="", cor=None):
    col.markdown(
        f"""<div class="card">
          <div class="kpi-l">{label}</div>
          <div class="kpi-v" style="color:{cor or TEXTO}">{valor}</div>
          <div class="kpi-s" style="color:{cor or APAGADO}">{sub}</div>
        </div>""", unsafe_allow_html=True)


def rgba(hexcor, alfa=0.15):
    """'#4f8cff' -> 'rgba(79,140,255,0.15)'.

    O Plotly em Python nao aceita hexadecimal de 8 digitos (#rrggbbaa) para
    transparencia — tem de ser rgba(). Foi o que rebentou a pagina Hoje.
    """
    h = str(hexcor).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) < 6:
        return f"rgba(79,140,255,{alfa})"
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return f"rgba(79,140,255,{alfa})"
    return f"rgba({r},{g},{b},{alfa})"


def sparkline(valores, cor=AZUL, altura=64):
    """Mini-grafico para viver DENTRO de um cartao de KPI.

    Sem eixos, sem grelha, sem numeros: o numero grande ja esta no cartao.
    Isto so mostra a trajetoria. (Tufte: maxima informacao, minima tinta.)
    """
    import plotly.graph_objects as go
    if not valores or len(valores) < 2:
        return None
    f = go.Figure(go.Scatter(
        y=valores, mode="lines", line=dict(color=cor, width=2),
        fill="tozeroy", fillcolor=rgba(cor, 0.16), hoverinfo="skip"))
    f.update_layout(
        margin=dict(l=0, r=0, t=0, b=0), height=altura,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        xaxis=dict(visible=False, fixedrange=True),
        yaxis=dict(visible=False, fixedrange=True,
                   range=[min(valores) * 0.995, max(valores) * 1.005]))
    return f


def kpi_com_grafico(col, label, valor, sub="", cor=None, serie=None,
                    cor_linha=None, alt=""):
    """Cartao de KPI com a trajetoria por baixo, no mesmo cartao."""
    import streamlit as _st
    with col.container(border=True):
        _st.markdown(
            f"""<div class="kpi-l">{label}</div>
            <div class="kpi-v" style="color:{cor or TEXTO}">{valor}</div>
            <div class="kpi-s" style="color:{cor or APAGADO}">{sub}</div>""",
            unsafe_allow_html=True)
        f = sparkline(serie, cor_linha or cor or AZUL)
        if f is not None:
            _st.plotly_chart(f, use_container_width=True,
                             config={"displayModeBar": False, "staticPlot": True})
            if alt:
                _st.markdown(f"<div class='sub' style='font-size:0.85rem;"
                             f"margin-top:-8px'>{alt}</div>",
                             unsafe_allow_html=True)


def barra_progresso(col, titulo, atual, alvo, unidade="€", nota="", cor=VERDE):
    """Bullet graph: valor contra objetivo, numa barra.

    A skill de design recomenda isto em vez de mostradores circulares — mesma
    informacao, menos espaco, e comparavel de relance.
    """
    import streamlit as _st
    pct = (atual / alvo * 100) if alvo else 0
    pct_v = max(0, min(100, pct))
    with col.container(border=True):
        _st.markdown(
            f"""<div style="display:flex;justify-content:space-between;
                 align-items:baseline">
              <div class="kpi-l">{titulo}</div>
              <div style="color:{cor};font-weight:700;font-size:1rem">{pct:.0f}%</div>
            </div>
            <div style="font-size:1.7rem;font-weight:700;color:{TEXTO};margin:6px 0">
              {unidade} {atual:,.2f}</div>
            <div style="height:9px;border-radius:5px;background:#222835;overflow:hidden">
              <div style="height:100%;width:{pct_v:.1f}%;background:{cor};
                   border-radius:5px"></div>
            </div>
            <div style="display:flex;justify-content:space-between;margin-top:6px">
              <div class="sub" style="font-size:0.88rem">{nota}</div>
              <div class="sub" style="font-size:0.88rem">meta {unidade} {alvo:,.2f}</div>
            </div>""", unsafe_allow_html=True)


def barra_alocacao(valores, etiquetas, cores, altura=58):
    """Barra horizontal empilhada — substitui o donut.

    Comparar comprimentos e mais facil para o olho do que comparar angulos.
    """
    import plotly.graph_objects as go
    total = sum(valores) or 1
    f = go.Figure()
    for v, e, c in zip(valores, etiquetas, cores):
        f.add_trace(go.Bar(
            x=[v], y=[""], orientation="h", name=e, marker=dict(color=c),
            hovertemplate=f"<b>{e}</b><br>€ %{{x:,.2f}} · "
                          f"{v/total*100:.1f}%<extra></extra>"))
    f.update_layout(
        barmode="stack", height=altura, margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False, bargap=0,
        hoverlabel=dict(bgcolor="#0f1319", font=dict(size=15, color="#fff")),
        xaxis=dict(visible=False, fixedrange=True),
        yaxis=dict(visible=False, fixedrange=True))
    return f
