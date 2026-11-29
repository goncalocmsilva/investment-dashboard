"""briefing.py — o que aconteceu, empresa a empresa, mais o quadro geral.

Uma lista de manchetes obriga-me a clicar em oito sitios para perceber o dia.
Isto pega nos mesmos dados (variacoes reais + manchetes) e pede ao Gemini uma
nota curta por empresa, um paragrafo de contexto e, se houver, um aviso.

Tres cuidados que importam mais do que parece:

  * QUOTA. O free tier do Gemini e limitado. O resultado fica em cache em
    disco, com chave feita a partir dos titulos: carregar "Atualizar" dez
    vezes nao gasta dez pedidos, so volta a chamar o modelo quando ha
    noticias novas. As variacoes de preco NAO entram na chave — com a bolsa
    aberta mudam a cada minuto e a quota diaria acabava em vinte minutos.

  * CAUSALIDADE INVENTADA. Este e o risco maior. Perguntar "porque e que a
    accao subiu" faz o modelo arranjar sempre uma razao, mesmo quando nao
    existe nenhuma: a maior parte dos movimentos diarios nao tem noticia que
    os explique. Por isso cada empresa traz um campo `causa` que so pode ser
    "noticia" quando uma manchete concreta justifica o movimento. Na duvida,
    "sem_noticia" — e o ecra escreve isso, em vez de inventar.

  * INVENCAO EM GERAL. As manchetes dizem pouco ("SoFi Stock Is Ready for Its
    Next Big Move"). O prompt proibe extrapolar: numeros so os que lhe sao
    dados, e manchetes de opiniao tem de ser marcadas como opiniao. Se o
    modelo falhar ou a quota acabar, ha um resultado de recurso construido so
    com os dados, sem modelo nenhum.
"""
import hashlib
import json
import os
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "briefing_cache.json")

# Abaixo disto, uma oscilacao diaria e ruido e nao vale a pena comentar.
LIMIAR_MOVIMENTO = 0.015          # 1,5%

PROMPT = """És o analista do Gonçalo, investidor particular português de
dividend growth. Resume-lhe o dia da carteira.

Responde APENAS com JSON válido, nesta forma exacta:

{{
  "empresas": [
    {{"ticker": "MSFT",
      "nota": "uma ou duas frases sobre esta empresa",
      "causa": "noticia" | "sem_noticia" | "mercado"}}
  ],
  "geral": "um parágrafo curto sobre o quadro geral",
  "atencao": "uma frase, ou vazio se não houver nada"
}}

REGRAS DE CONTEÚDO
- Português europeu. Tom sóbrio. Sem conselhos de compra ou venda. Trata-o
  por tu. Sem exclamações.
- Só podes usar a informação que te dou abaixo. Não inventes números,
  resultados trimestrais, datas, acordos ou acontecimentos.

O CAMPO "causa" É O MAIS IMPORTANTE — lê com atenção:
- "noticia"     → há uma manchete concreta na lista abaixo que explica
                  mesmo o movimento desta acção hoje (resultados, um acordo,
                  uma revisão de guidance, um processo). Na nota, diz qual.
- "mercado"     → a acção acompanhou o movimento geral dos índices e não há
                  nada específico desta empresa.
- "sem_noticia" → a acção mexeu e NÃO há nada na lista que o explique.
                  Este é o caso mais comum. Escolhe-o sempre que tiveres
                  dúvidas.
NUNCA uses "noticia" por causa de uma manchete de opinião, previsão ou
listagem ("está pronta para subir", "onde estará em 2030", "3 acções para
Novembro"). Essas não explicam nada: são opinião de quem as escreveu, e se as
mencionares tem de ser como tal.
Inventar uma causa é o pior erro que podes cometer aqui. "Sem notícia que
explique" é uma resposta correcta e útil.

AS OUTRAS REGRAS
- Uma entrada por cada empresa da lista "EMPRESAS A COMENTAR", pela mesma
  ordem, e nenhuma além dessas.
- "nota": uma ou duas frases. Se houver manchete relevante, é disso que falas.
  Se não houver, di-lo em poucas palavras, sem encher.
- "geral": o que se passou no mercado em geral e o que ligou estes
  movimentos. Duas a quatro frases.
- "atencao": só se houver mesmo algo concreto a vigiar nos próximos dias
  (resultados anunciados numa manchete, um processo em curso). Se não
  houver, devolve string vazia. Não inventes vigilâncias genéricas.

ESTADO DO MERCADO — ATENÇÃO AO TEMPO VERBAL
{estado}

EMPRESAS A COMENTAR (com o movimento de hoje)
{movimento}

ÍNDICES
{indices}

MANCHETES DISPONÍVEIS
{manchetes}
"""


# Minimos para nao gastar a quota gratuita (poucas dezenas de pedidos por dia).
INTERVALO_MINIMO_MIN = 90


def _chave(movs, indices, noticias):
    """Muda quando ha NOTICIAS novas — e so entao.

    As variacoes de preco ficaram deliberadamente de fora. Com a bolsa aberta
    mudam a cada minuto, e o auto-refresh faria uma chamada ao modelo por
    minuto: a quota diaria do free tier acabava em vinte minutos. O briefing
    responde a "o que aconteceu", e isso e noticia; os numeros ao vivo estao
    no resto da pagina.
    """
    _ = movs, indices
    crus = [datetime.now().strftime("%Y-%m-%d"),
            sorted(n["titulo"] for n in noticias)]
    return hashlib.sha256(
        json.dumps(crus, ensure_ascii=False).encode()
    ).hexdigest()[:16]


def _ler_cache(chave, em_curso):
    """Devolve o que esta guardado se a chave bater — ou se foi escrito ha
    pouco, mesmo com chave diferente (uma manchete nova nao justifica gastar
    um pedido).

    A excecao e a bolsa ter entretanto aberto ou fechado: ai o texto esta no
    tempo verbal errado ("os indices encerraram" com a sessao a decorrer) e
    tem mesmo de ser reescrito.
    """
    try:
        with open(CACHE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    if d.get("emCurso") is not None and d["emCurso"] != em_curso:
        return None
    if d.get("chave") == chave:
        return d
    try:
        idade = (datetime.now()
                 - datetime.fromisoformat(d["quando"])).total_seconds() / 60
        if idade < INTERVALO_MINIMO_MIN:
            return d
    except Exception:
        pass
    return None


def _gravar_cache(d):
    try:
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass                                   # cache e um luxo, nao um requisito


def _a_comentar(movs, noticias):
    """Quais as empresas que merecem uma linha — e porque.

    Comentar as oito todas enchia o ecra de "sem novidades". Entra quem tem
    manchete, quem mexeu acima do limiar, e os dois extremos do dia (esses
    sempre, porque sao a resposta a "o que e que mexeu a carteira").
    """
    com_noticia = {n["ticker"] for n in noticias}
    ordenados = sorted(movs, key=lambda m: m.get("impacto") or 0, reverse=True)
    extremos = set()
    if ordenados:
        extremos = {ordenados[0]["ticker"], ordenados[-1]["ticker"]}

    saida = []
    for m in ordenados:
        t = m["ticker"]
        if (t in com_noticia or t in extremos
                or abs(m.get("var") or 0) >= LIMIAR_MOVIMENTO):
            saida.append(m)
    return saida


def _recurso(movs, indices, noticias, a_comentar):
    """Sem modelo: monta o mesmo formato a partir dos numeros. Nunca falha."""
    por_ticker = {}
    for n in noticias:
        por_ticker.setdefault(n["ticker"], []).append(n["titulo"])

    empresas = []
    for m in a_comentar:
        titulos = por_ticker.get(m["ticker"], [])
        if titulos:
            nota = f"Publicado sobre esta empresa: “{titulos[0]}”."
            causa = "noticia"
        else:
            nota = "Sem notícia publicada que explique este movimento."
            causa = "sem_noticia"
        empresas.append({"ticker": m["ticker"], "nota": nota, "causa": causa})

    com_var = [i for i in indices if i.get("var") is not None]
    geral = ("Mercado: "
             + ", ".join(f"{i['nome']} {i['var']*100:+.2f}%" for i in com_var)
             + "." if com_var else "Sem dados dos índices.")
    geral += " (Resumo automático: o modelo não estava disponível.)"
    return {"empresas": empresas, "geral": geral, "atencao": ""}


ESTADO_ABERTO = (
    "A sessão AINDA ESTÁ A DECORRER neste momento. Os números abaixo são "
    "parciais e vão mudar até ao fecho. Escreve no presente ("
    "\"está a descer\", \"segue a ganhar\"). NUNCA escrevas que os índices "
    "ou as acções fecharam, encerraram ou terminaram o dia — não fecharam."
)
ESTADO_FECHADO = (
    "A sessão já fechou. Os números abaixo são definitivos. "
    "Escreve no passado (\"fechou\", \"encerrou\")."
)


def _montar(bruto, movs, noticias):
    """Junta o que o modelo escreveu aos dados reais de cada empresa.

    As variacoes e os links nunca vem do modelo — vem daqui. Assim o numero
    que aparece ao lado da nota e sempre o verdadeiro, mesmo que o texto
    tenha sido escrito ha uma hora.
    """
    info = {m["ticker"]: m for m in movs}
    links = {}
    for n in noticias:
        links.setdefault(n["ticker"], []).append(
            {"titulo": n["titulo"], "fonte": n.get("fonte") or "",
             "link": n.get("link")})

    empresas = []
    for e in bruto.get("empresas", []):
        t = e.get("ticker")
        m = info.get(t)
        if not m:
            continue                       # o modelo inventou um ticker
        empresas.append({
            "ticker": t,
            "nome": m.get("nome") or t,
            "dominio": m.get("dominio"),
            "variacao": m.get("var"),
            "impacto": m.get("impacto"),
            "nota": (e.get("nota") or "").strip(),
            "causa": e.get("causa") if e.get("causa") in
                     ("noticia", "mercado", "sem_noticia") else "sem_noticia",
            "fontes": links.get(t, []),
        })
    return {"empresas": empresas,
            "geral": (bruto.get("geral") or "").strip(),
            "atencao": (bruto.get("atencao") or "").strip()}


def gerar(movs, indices, noticias, so_cache=False, em_curso=False):
    """Devolve {empresas, geral, atencao, quando, modelo}. Nunca levanta excecao.

    Com so_cache=True nao chama o modelo: devolve o que ja estiver escrito,
    ou empresas=None. A pagina usa isso para carregar de imediato e so depois
    pedir o briefing — escrever demora segundos, os numeros nao.
    """
    a_comentar = _a_comentar(movs, noticias)

    chave = _chave(movs, indices, noticias)
    guardado = _ler_cache(chave, em_curso)
    if guardado and guardado.get("bruto"):
        return {**_montar(guardado["bruto"], movs, noticias),
                "quando": guardado.get("quando"),
                "modelo": guardado.get("modelo", "cache")}
    if so_cache:
        return {"empresas": None, "geral": None, "atencao": None,
                "quando": None, "modelo": None}

    movimento = "\n".join(
        f"- {m['nome']} ({m['ticker']}): {m['var']*100:+.2f}% no dia, "
        f"impacto de {m['impacto']:+.2f} € na carteira"
        for m in a_comentar
    ) or "- sem dados"
    txt_indices = "\n".join(
        f"- {i['nome']} ({i['regiao']}): {i['var']*100:+.2f}%"
        for i in indices if i.get("var") is not None
    ) or "- sem dados"
    manchetes = "\n".join(
        f"- [{n['ticker']}] \"{n['titulo']}\" ({n.get('fonte') or 'fonte desconhecida'})"
        for n in noticias
    ) or "- nenhuma manchete relevante nas últimas 72 horas"

    pedido = PROMPT.format(
        estado=ESTADO_ABERTO if em_curso else ESTADO_FECHADO,
        movimento=movimento, indices=txt_indices, manchetes=manchetes)

    try:
        import google.generativeai as genai
        import analyzer

        analyzer._configure()
        erro = None
        for nome in analyzer._cadeia():
            try:
                modelo = genai.GenerativeModel(
                    nome,
                    generation_config={"response_mime_type": "application/json"},
                )
                resp = modelo.generate_content(pedido)
                texto = (getattr(resp, "text", "") or "").strip()
                if not texto:
                    continue
                try:
                    bruto = json.loads(texto)
                except json.JSONDecodeError:
                    continue               # resposta malformada: tenta o seguinte
                if not isinstance(bruto, dict) or "empresas" not in bruto:
                    continue
                quando = datetime.now().isoformat()
                _gravar_cache({"chave": chave, "bruto": bruto,
                               "emCurso": em_curso, "quando": quando,
                               "modelo": nome})
                return {**_montar(bruto, movs, noticias),
                        "quando": quando, "modelo": nome}
            except Exception as e:
                erro = e
                if analyzer._sem_quota(e) or "not found" in str(e).lower():
                    continue
                break
        _ = erro
    except Exception:
        pass

    # recurso: dados sem modelo. Nao vai para cache — na proxima tenta outra vez.
    return {**_montar(_recurso(movs, indices, noticias, a_comentar),
                      movs, noticias),
            "quando": datetime.now().isoformat(), "modelo": None}
