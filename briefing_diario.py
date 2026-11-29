"""briefing_diario.py — o briefing escrito pelo Claude, validado antes de entrar.

O briefing.py que ja existia responde a "quanto mexeu e o que saiu no Yahoo":
o Gemini le titulos de RSS e comenta. Isso tem um limite duro — um titulo nao
e um facto, e o proprio prompt la dentro avisa que inventar causa e o pior
erro possivel. Em 2026-11-10 o cache tinha quatro de cinco empresas marcadas
como "noticia" por causa de um price target e de uma compra da ARK. Nenhuma
das duas coisas muda negocio nenhum.

Este modulo e a outra metade: uma tarefa agendada do Claude pesquisa a serio
de manha (le as pecas, nao os titulos, e confirma na fonte), escreve um JSON
por dia em briefings/, e isto valida-o antes de deixar entrar.

Porque e que a validacao existe:

  * TICKERS INVENTADOS. Um modelo que escreve JSON escreve tickers que nao
    estao na carteira. Aqui, um ticker que nao esteja em portfolio.json nem em
    watchlist.json e rejeitado.

  * ITENS SEM FONTE. Um facto de nivel 1 ou 2 sem URL nao e um facto, e uma
    afirmacao. Rejeitado.

  * SILENCIO COERENTE. Nao pode dizer-se um dia silencioso e ao mesmo tempo
    trazer um corte de dividendo. Rejeitado.

Nada aqui depende de pacotes externos: so biblioteca padrao. Assim corre com
o python do .venv da app, com o python do sistema, ou dentro de uma sessao
agendada, sem instalar nada.

Uso:
    python briefing_diario.py --ver                 # mostra o de hoje
    python briefing_diario.py --gravar novo.json    # valida e grava
    python briefing_diario.py --validar novo.json   # so valida
    python briefing_diario.py --telegram            # envia o de hoje
    python briefing_diario.py --markdown            # escreve briefings/AAAA-MM-DD.md
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(BASE, "briefings")

NIVEIS = (1, 2, 3)
CLASSES = ("posicao", "watchlist")
TIPOS = ("resultados", "dividendo", "gestao", "regulacao", "capital",
         "operacional", "macro", "sem_evento")
ENCAMINHAMENTOS = ("nenhuma", "checklist", "reler_tese")

# Nivel 3 e contexto: nao obriga a fonte porque e macro geral. Nivel 1 e 2
# falam de uma empresa concreta e tem sempre de ser verificaveis.
NIVEIS_COM_FONTE_OBRIGATORIA = (1, 2)


# --------------------------------------------------------------- ficheiros

def _json(caminho, omissao=None):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return omissao


def tickers_conhecidos():
    """Os tickers sobre os quais o briefing pode falar.

    Tudo o resto e invencao, mesmo que a empresa exista: se nao esta na
    carteira nem na watchlist, nao tem nada que fazer no briefing dele.
    """
    carteira = _json(os.path.join(BASE, "portfolio.json"), {}) or {}
    watch = _json(os.path.join(BASE, "watchlist.json"), {}) or {}
    tk = {h.get("ticker") for h in carteira.get("holdings", []) if h.get("ticker")}
    tk |= {c.get("ticker") for c in watch.get("candidatos", []) if c.get("ticker")}
    return tk


def _classe_esperada(ticker):
    carteira = _json(os.path.join(BASE, "portfolio.json"), {}) or {}
    detidos = {h.get("ticker") for h in carteira.get("holdings", [])}
    return "posicao" if ticker in detidos else "watchlist"


# --------------------------------------------------------------- validacao

def validar(d):
    """Devolve lista de erros. Vazia significa que pode entrar."""
    erros = []
    if not isinstance(d, dict):
        return ["o briefing nao e um objecto JSON"]

    data = d.get("data")
    try:
        dia = date.fromisoformat(str(data))
    except Exception:
        erros.append(f"campo 'data' invalido: {data!r} (esperado AAAA-MM-DD)")
        dia = None
    if dia and dia > date.today():
        erros.append(f"'data' esta no futuro: {data}")

    if not str(d.get("resumo") or "").strip():
        erros.append("'resumo' vazio — mesmo um dia silencioso tem uma frase")

    if not isinstance(d.get("silencioso"), bool):
        erros.append("'silencioso' tem de ser true ou false")

    itens = d.get("itens")
    if itens is None:
        itens = []
    if not isinstance(itens, list):
        erros.append("'itens' tem de ser uma lista")
        itens = []

    validos = tickers_conhecidos()
    materiais = 0

    for i, it in enumerate(itens):
        rotulo = f"item {i + 1}"
        if not isinstance(it, dict):
            erros.append(f"{rotulo}: nao e um objecto")
            continue
        t = it.get("ticker")
        rotulo = f"item {i + 1} ({t})"
        if t not in validos:
            erros.append(f"{rotulo}: ticker fora da carteira e da watchlist")
        nivel = it.get("nivel")
        if nivel not in NIVEIS:
            erros.append(f"{rotulo}: 'nivel' tem de ser 1, 2 ou 3 (veio {nivel!r})")
        if it.get("classe") not in CLASSES:
            erros.append(f"{rotulo}: 'classe' tem de ser posicao ou watchlist")
        elif t in validos and it["classe"] != _classe_esperada(t):
            erros.append(f"{rotulo}: marcado como {it['classe']} mas esta na "
                         f"{'carteira' if it['classe'] == 'watchlist' else 'watchlist'}")
        if it.get("tipo") not in TIPOS:
            erros.append(f"{rotulo}: 'tipo' invalido ({it.get('tipo')!r})")
        if it.get("encaminhamento") not in ENCAMINHAMENTOS:
            erros.append(f"{rotulo}: 'encaminhamento' invalido "
                         f"({it.get('encaminhamento')!r})")
        if not str(it.get("facto") or "").strip():
            erros.append(f"{rotulo}: 'facto' vazio")

        fontes = it.get("fontes") or []
        com_url = [f for f in fontes
                   if isinstance(f, dict)
                   and str(f.get("url") or "").startswith("http")]
        if nivel in NIVEIS_COM_FONTE_OBRIGATORIA:
            materiais += 1
            if not com_url:
                erros.append(f"{rotulo}: nivel {nivel} sem fonte com URL — "
                             "um facto material tem de ser verificavel")

    if d.get("silencioso") is True and materiais:
        erros.append(f"'silencioso' e true mas ha {materiais} "
                     "item(ns) de nivel 1 ou 2")
    if d.get("silencioso") is False and not materiais:
        erros.append("'silencioso' e false mas nao ha nenhum item de nivel 1 ou 2")

    cal = d.get("calendario") or []
    if not isinstance(cal, list):
        erros.append("'calendario' tem de ser uma lista")
    else:
        for i, e in enumerate(cal):
            if not isinstance(e, dict):
                erros.append(f"calendario {i + 1}: nao e um objecto")
                continue
            if e.get("ticker") not in validos:
                erros.append(f"calendario {i + 1}: ticker desconhecido "
                             f"({e.get('ticker')!r})")
            try:
                date.fromisoformat(str(e.get("data")))
            except Exception:
                erros.append(f"calendario {i + 1}: data invalida ({e.get('data')!r})")
    return erros


# --------------------------------------------------------------- ler e gravar

def caminho_do_dia(dia=None):
    dia = dia or date.today().isoformat()
    return os.path.join(PASTA, f"{dia}.json")


def ler(dia=None):
    """O briefing de um dia, ou None. Nunca levanta excecao."""
    return _json(caminho_do_dia(dia))


def ultimo(max_dias=7):
    """O briefing mais recente dos ultimos dias — (dia, briefing) ou (None, None).

    Existe por causa dos fins de semana e dos dias em que o computador esteve
    desligado: mostrar o de sexta no sabado e melhor que mostrar nada, desde
    que o ecra diga de que dia e.
    """
    try:
        nomes = sorted(n for n in os.listdir(PASTA) if n.endswith(".json"))
    except Exception:
        return None, None
    for nome in reversed(nomes):
        dia = nome[:-5]
        try:
            idade = (date.today() - date.fromisoformat(dia)).days
        except Exception:
            continue
        if 0 <= idade <= max_dias:
            d = _json(os.path.join(PASTA, nome))
            if d:
                return dia, d
    return None, None


def gravar(d):
    """Valida e grava. Levanta ValueError com todos os erros de uma vez."""
    erros = validar(d)
    if erros:
        raise ValueError("briefing rejeitado:\n  - " + "\n  - ".join(erros))
    os.makedirs(PASTA, exist_ok=True)
    d.setdefault("gerado", datetime.now().isoformat(timespec="seconds"))
    d.setdefault("autor", "claude")
    caminho = caminho_do_dia(d["data"])
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    return caminho


# --------------------------------------------------------------- formatos

_NOME_NIVEL = {1: "muda a tese", 2: "informa a tese", 3: "contexto"}


def para_telegram(d):
    """Versao curta para o telemovel: so o que e material.

    De manha, ao telemovel, ninguem le o calendario inteiro. Vai o resumo,
    os niveis 1 e 2, e nada mais.
    """
    if not d:
        return "Sem briefing hoje."
    linhas = [f"Briefing {d.get('data', '')}", "", (d.get("resumo") or "").strip()]

    materiais = [i for i in (d.get("itens") or []) if i.get("nivel") in (1, 2)]
    if materiais:
        linhas.append("")
        for i in sorted(materiais, key=lambda x: x.get("nivel", 9)):
            marca = "!" if i.get("nivel") == 1 else "·"
            linhas.append(f"{marca} {i.get('ticker')}: {i.get('facto')}")
            porque = (i.get("porque_importa") or "").strip()
            if porque:
                linhas.append(f"   {porque}")
            if i.get("encaminhamento") == "checklist":
                linhas.append("   → passa pela checklist (48 h de cooldown)")
            elif i.get("encaminhamento") == "reler_tese":
                linhas.append("   → vale reler a tese desta posicao")

    proximos = sorted((d.get("calendario") or []),
                      key=lambda e: str(e.get("data")))[:3]
    if proximos:
        linhas.append("")
        linhas.append("A seguir: " + " · ".join(
            f"{e.get('ticker')} {e.get('evento')} {e.get('data')}"
            for e in proximos))
    return "\n".join(linhas)


def para_markdown(d):
    if not d:
        return "# Sem briefing\n"
    out = [f"# Briefing de {d.get('data')}", "", (d.get("resumo") or "").strip(), ""]
    for nivel in (1, 2, 3):
        itens = [i for i in (d.get("itens") or []) if i.get("nivel") == nivel]
        if not itens:
            continue
        out += [f"## Nível {nivel} — {_NOME_NIVEL[nivel]}", ""]
        for i in itens:
            out.append(f"**{i.get('ticker')} · {i.get('nome', '')}** "
                       f"({i.get('tipo')})")
            out.append("")
            out.append(i.get("facto", ""))
            if (i.get("porque_importa") or "").strip():
                out.append("")
                out.append(f"*{i['porque_importa'].strip()}*")
            for f in i.get("fontes") or []:
                out.append(f"- [{f.get('titulo', 'fonte')}]({f.get('url', '')})"
                           f" — {f.get('fonte', '')} {f.get('publicado', '')}".rstrip())
            out.append("")
    cal = sorted((d.get("calendario") or []), key=lambda e: str(e.get("data")))
    if cal:
        out += ["## Calendário", ""]
        for e in cal:
            incerta = "" if e.get("confirmado") else " (data estimada)"
            out.append(f"- {e.get('data')} · {e.get('ticker')} · "
                       f"{e.get('evento')}{incerta}")
        out.append("")
    if (d.get("contexto") or "").strip():
        out += ["## Contexto", "", d["contexto"].strip(), ""]
    if d.get("descartado"):
        out += ["## Visto e deixado de fora", ""]
        out += [f"- {x}" for x in d["descartado"]]
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------- telegram

def _env(chave):
    v = os.environ.get(chave)
    if v:
        return v
    try:                                   # le o .env sem precisar do dotenv
        with open(os.path.join(BASE, ".env"), "r", encoding="utf-8") as f:
            for linha in f:
                if linha.strip().startswith(chave + "="):
                    return linha.split("=", 1)[1].strip().strip("'\"")
    except Exception:
        pass
    return None


ENVIADOS = os.path.join(PASTA, "enviados.json")


def ja_enviado(dia):
    """O briefing deste dia ja foi para o telemovel?

    Existe para o envio poder ser tentado muitas vezes ao dia sem risco de
    mandar a mesma mensagem duas vezes. A tarefa do Windows corre ao iniciar
    sessao e de meia em meia hora, porque nao se sabe a que horas o
    computador vai ser ligado; e isto que torna isso inofensivo.
    """
    return bool((_json(ENVIADOS, {}) or {}).get(dia))


def marcar_enviado(dia):
    registo = _json(ENVIADOS, {}) or {}
    registo[dia] = datetime.now().isoformat(timespec="seconds")
    # guarda so os ultimos 60 dias: isto e um marcador, nao um historico
    for antigo in sorted(registo)[:-60]:
        registo.pop(antigo, None)
    try:
        os.makedirs(PASTA, exist_ok=True)
        with open(ENVIADOS, "w", encoding="utf-8") as f:
            json.dump(registo, f, ensure_ascii=False, indent=2)
    except Exception:
        pass                               # falhar aqui reenvia, nao perde nada


def enviar_telegram(texto):
    token = _env("TELEGRAM_BOT_TOKEN")
    chat = _env("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False, ("Telegram nao configurado: preenche TELEGRAM_BOT_TOKEN "
                       "e TELEGRAM_CHAT_ID no .env.")
    dados = urllib.parse.urlencode(
        {"chat_id": chat, "text": texto[:4000]}).encode()
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", data=dados)
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200, f"HTTP {r.status}"
    except Exception as e:
        return False, str(e)


# --------------------------------------------------------------- linha de comandos

def main(argv=None):
    p = argparse.ArgumentParser(description="O briefing diario do Advisor.")
    p.add_argument("--ver", action="store_true", help="mostra o briefing de hoje")
    p.add_argument("--validar", metavar="FICHEIRO", help="valida sem gravar")
    p.add_argument("--gravar", metavar="FICHEIRO", help="valida e grava")
    p.add_argument("--telegram", action="store_true", help="envia o de hoje")
    p.add_argument("--se-novo", action="store_true", dest="se_novo",
                   help="com --telegram: nao reenvia o que ja foi enviado")
    p.add_argument("--markdown", action="store_true",
                   help="escreve tambem a versao .md")
    p.add_argument("--dia", metavar="AAAA-MM-DD", help="outro dia que nao hoje")
    a = p.parse_args(argv)

    if a.validar or a.gravar:
        caminho = a.validar or a.gravar
        d = _json(caminho)
        if d is None:
            print(f"Nao consegui ler JSON de {caminho}", file=sys.stderr)
            return 2
        erros = validar(d)
        if erros:
            print("Rejeitado:", file=sys.stderr)
            for e in erros:
                print(f"  - {e}", file=sys.stderr)
            return 1
        print("JSON valido.")
        if a.gravar:
            destino = gravar(d)
            print(f"Gravado em {destino}")
            if a.markdown:
                md = destino[:-5] + ".md"
                with open(md, "w", encoding="utf-8") as f:
                    f.write(para_markdown(d))
                print(f"Markdown em {md}")
        return 0

    d = ler(a.dia)
    if a.ver:
        if not d:
            dia, antigo = ultimo()
            if antigo:
                print(f"(sem briefing hoje; o mais recente e de {dia})\n")
                print(para_markdown(antigo))
                return 0
            print("Sem briefing nos ultimos dias.")
            return 1
        print(para_markdown(d))
        return 0

    if a.telegram:
        dia = a.dia or date.today().isoformat()
        # Com --se-novo isto corre muitas vezes ao dia, e o silencio nos casos
        # em que nao ha nada a fazer e de proposito: o telegram.log passa a
        # conter so envios reais, em vez de dezenas de linhas por dia.
        if not d:
            if not a.se_novo:
                print(f"Sem briefing de {dia} para enviar.")
            return 0 if a.se_novo else 1
        if a.se_novo and ja_enviado(dia):
            return 0
        ok, msg = enviar_telegram(para_telegram(d))
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        print(f"{agora}  " + ("Enviado. " if ok else "Nao enviado: ") + msg)
        if ok:
            marcar_enviado(dia)
        return 0 if ok else 1

    p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
