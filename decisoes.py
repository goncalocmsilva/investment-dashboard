"""decisoes.py — a checklist pre-compra, gravada.

O checklist-pre-compra.md chama-se a si proprio "a minha defesa escrita contra
o impulso". Uma defesa que vive num ficheiro que ninguem abre nao defende nada.
Isto poe as cinco perguntas no caminho da decisao e guarda as respostas.

Tres coisas que o modulo faz e que importam:

  * OBRIGA A ESCREVER. Nao ha botoes de "sim/nao" sozinhos: cada pergunta
    precisa de uma resposta em texto. Escrever e o que obriga a pensar, e e
    isso que daqui a tres meses se vai poder reler.

  * CONTA AS 48 HORAS. A regra por cima de todas e o cooldown entre decidir e
    comprar. O cronometro comeca quando a checklist e gravada, nao quando
    apetece.

  * DEIXA RASTO NO memory.md. A decisao e acrescentada ao ficheiro que o
    advisor le em cada resposta, por isso entra na memoria em vez de ficar
    fechada na base de dados.
"""
import json
import os
import sqlite3
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "memory.db")
MEMORIA_MD = os.path.join(BASE, "investor-os", "memory.md")

COOLDOWN_HORAS = 48

# As cinco do checklist-pre-compra.md, por ordem. O `id` e estavel: se o texto
# da pergunta for reescrito, as respostas antigas continuam a casar.
PERGUNTAS = [
    {"id": "tese", "titulo": "Tese, não narrativa",
     "pergunta": "Consegues explicar em duas frases porque este negócio vale "
                 "mais daqui a 10 anos, sem mencionar o preço e sem citar onde "
                 "ouviste a ideia?"},
    {"id": "dividendo", "titulo": "O dividendo",
     "pergunta": "Paga dividendo hoje e tem historial ou margem para o fazer "
                 "crescer? Se paga zero, estás conscientemente a assumir "
                 "crescimento puro — e isso ainda é a tua estratégia?"},
    {"id": "preco", "titulo": "Teste do preço",
     "pergunta": "Comprarias isto hoje se tivesse SUBIDO 15% na semana passada, "
                 "em vez de cair? Se não, estás a comprar o preço e não a empresa."},
    {"id": "euforia", "titulo": "Teste da euforia / ciclo",
     "pergunta": "Os números actuais são crescimento sustentável, ou um pico de "
                 "ciclo ou de moda? Estás a comprar caro?"},
    {"id": "concentracao", "titulo": "Concentração",
     "pergunta": "Isto aumenta o teu peso num nome ou sector que já domina a "
                 "carteira? Aguentas isso por convicção no negócio, ou é "
                 "conforto e familiaridade?"},
]

MINIMO_CARACTERES = 15        # abaixo disto nao e uma resposta, e um encolher de ombros


def _conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS decisoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                ticker TEXT NOT NULL,
                nome TEXT,
                valor REAL,
                veredicto TEXT NOT NULL,
                respostas TEXT NOT NULL,
                nota TEXT,
                executada INTEGER NOT NULL DEFAULT 0,
                executada_ts TEXT
            )"""
        )


def avaliar(respostas):
    """(veredicto, falhadas) a partir das respostas.

    respostas: {id: {"passa": bool, "texto": str}}

    - "nao"       : alguma pergunta respondida com nao. A regra e explicita:
                    "se falha uma, nao compro".
    - "incompleto": alguma resposta por escrever ou demasiado curta.
    - "sim"       : passou as cinco, com texto em todas.
    """
    falhadas, vazias = [], []
    for p in PERGUNTAS:
        r = respostas.get(p["id"]) or {}
        texto = (r.get("texto") or "").strip()
        if len(texto) < MINIMO_CARACTERES:
            vazias.append(p["id"])
        if r.get("passa") is False:
            falhadas.append(p["id"])
    if falhadas:
        return "nao", falhadas
    if vazias:
        return "incompleto", vazias
    return "sim", []


def guardar(ticker, nome, valor, respostas, nota=""):
    """Grava a decisao e devolve-a. O cooldown comeca agora."""
    init_db()
    veredicto, _ = avaliar(respostas)
    ts = datetime.now().isoformat()
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO decisoes (ts, ticker, nome, valor, veredicto,
                                     respostas, nota)
               VALUES (?,?,?,?,?,?,?)""",
            (ts, ticker.upper(), nome, valor, veredicto,
             json.dumps(respostas, ensure_ascii=False), nota),
        )
        novo = cur.lastrowid
    if veredicto == "sim":
        _escrever_no_memory_md(ticker.upper(), nome, valor, respostas, ts)
    return ler(novo)


def _linha(d):
    return {
        "id": d[0], "ts": d[1], "ticker": d[2], "nome": d[3], "valor": d[4],
        "veredicto": d[5], "respostas": json.loads(d[6] or "{}"),
        "nota": d[7], "executada": bool(d[8]), "executadaTs": d[9],
        **_cooldown(d[1], d[5]),
    }


def _cooldown(ts, veredicto):
    """Quanto falta das 48 horas. So faz sentido para decisoes aprovadas."""
    if veredicto != "sim":
        return {"podeComprar": False, "horasRestantes": None, "libertaEm": None}
    try:
        inicio = datetime.fromisoformat(ts)
    except ValueError:
        return {"podeComprar": False, "horasRestantes": None, "libertaEm": None}
    liberta = inicio + timedelta(hours=COOLDOWN_HORAS)
    restantes = (liberta - datetime.now()).total_seconds() / 3600
    return {
        "podeComprar": restantes <= 0,
        "horasRestantes": max(0.0, restantes),
        "libertaEm": liberta.isoformat(),
    }


def ler(id_):
    init_db()
    with _conn() as c:
        d = c.execute("SELECT * FROM decisoes WHERE id=?", (id_,)).fetchone()
    return _linha(d) if d else None


def listar(n=30):
    init_db()
    with _conn() as c:
        linhas = c.execute(
            "SELECT * FROM decisoes ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    return [_linha(d) for d in linhas]


def marcar_executada(id_, executada=True):
    init_db()
    with _conn() as c:
        c.execute("UPDATE decisoes SET executada=?, executada_ts=? WHERE id=?",
                  (1 if executada else 0,
                   datetime.now().isoformat() if executada else None, id_))
    return ler(id_)


def apagar(id_):
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM decisoes WHERE id=?", (id_,))


def _escrever_no_memory_md(ticker, nome, valor, respostas, ts):
    """Acrescenta a decisao ao memory.md, que o advisor le em cada resposta.

    Acrescenta no fim, nunca reescreve o que la esta: o ficheiro tem meses de
    historico escrito a mao e perde-lo seria pior do que nao registar nada.
    """
    try:
        data = datetime.fromisoformat(ts).strftime("%d/%m/%Y")
    except ValueError:
        data = ts[:10]

    linhas = [
        f"\n### {data} — checklist pré-compra: {nome or ticker} ({ticker})",
        "",
        f"Montante considerado: € {valor:,.2f}." if valor else "",
        "",
    ]
    for p in PERGUNTAS:
        r = respostas.get(p["id"]) or {}
        marca = "✓" if r.get("passa") else "✗"
        texto = (r.get("texto") or "").strip()
        linhas.append(f"- **{marca} {p['titulo']}** — {texto}")
    linhas += [
        "",
        f"Passou as cinco. Cooldown de {COOLDOWN_HORAS}h a contar de {data}.",
        "",
    ]
    bloco = "\n".join(l for l in linhas if l is not None)

    try:
        os.makedirs(os.path.dirname(MEMORIA_MD), exist_ok=True)
        with open(MEMORIA_MD, "a", encoding="utf-8") as f:
            f.write(bloco)
    except Exception:
        pass                     # o registo na base de dados e que e obrigatorio
