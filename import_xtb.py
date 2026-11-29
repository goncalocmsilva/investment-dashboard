"""import_xtb.py — le um export da XTB (.xlsx) e gera transactions.json.

Usar sempre que descarregares um extrato novo da XTB:

    .\\.venv\\Scripts\\python import_xtb.py "C:\\caminho\\para\\o\\export.xlsx"

Gera/atualiza transactions.json com, por cada empresa: compras (data, quantidade,
preco, custo), vendas, dividendos recebidos e imposto retido.
O dashboard le este ficheiro para mostrar o historico de aportes de cada posicao.
"""
import json
import os
import re
import sys
from datetime import datetime

from openpyxl import load_workbook

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "transactions.json")

# ticker da XTB -> ticker usado no portfolio.json
def norm_ticker(t):
    if not t:
        return None
    t = str(t).strip().upper()
    return t[:-3] if t.endswith(".US") else t


def parse_qty_price(comment):
    """'OPEN BUY 1/1.4 @ 18.25' -> (1.0, 18.25)"""
    if not comment:
        return None, None
    m = re.search(r"(?:BUY|SELL)\s+([\d.]+)(?:/[\d.]+)?\s*@\s*([\d.]+)", str(comment), re.I)
    if m:
        try:
            return float(m.group(1)), float(m.group(2))
        except ValueError:
            return None, None
    return None, None


def find_header(ws, must_have):
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        vals = [str(c).strip().lower() if c is not None else "" for c in row]
        if all(any(h == v for v in vals) for h in must_have):
            return i, {v: j for j, v in enumerate(vals) if v}
    return None, None


def _desde_o_inicio(caminho, limite_ano=2015):
    """O extrato comeca na abertura da conta, ou e so de um periodo?

    A XTB escreve 'Date from (UTC)' no cabecalho de cada folha. Uma data
    anterior a 2015 significa "desde sempre" — a conta e de 2025.
    """
    try:
        import openpyxl
        # SEM read_only: estes ficheiros declaram mal as dimensoes e nesse modo
        # cada linha vem truncada a primeira coluna — a data ficava de fora e
        # a deteccao falhava sempre em silencio.
        wb = openpyxl.load_workbook(caminho, data_only=True)
        for nome in wb.sheetnames:
            for linha in wb[nome].iter_rows(min_row=1, max_row=6, values_only=True):
                if not linha or not linha[0]:
                    continue
                if "date from" in str(linha[0]).lower() and len(linha) > 1:
                    return int(str(linha[1])[:4]) <= limite_ano
    except Exception:
        pass
    return False


def main():
    if len(sys.argv) < 2:
        print("Uso: python import_xtb.py <ficheiro_export_xtb.xlsx>")
        sys.exit(1)
    path = sys.argv[1]
    if not os.path.exists(path):
        print("Ficheiro nao encontrado:", path)
        sys.exit(1)

    wb = load_workbook(path, data_only=True)
    sheet = None
    for name in wb.sheetnames:
        if "cash" in name.lower():
            sheet = wb[name]
            break
    if sheet is None:
        print("Nao encontrei a folha de operacoes de caixa ('Cash Operations').")
        sys.exit(1)

    hrow, cols = find_header(sheet, ["type", "time", "amount"])
    if not cols:
        print("Nao consegui identificar o cabecalho da folha.")
        sys.exit(1)

    i_type = cols.get("type")
    i_tick = cols.get("ticker")
    i_name = cols.get("instrument")
    i_time = cols.get("time")
    i_amt = cols.get("amount")
    i_com = cols.get("comment")
    i_id = cols.get("id")

    data = {}
    deposits = []
    for row in sheet.iter_rows(min_row=hrow + 1, values_only=True):
        if not row or row[i_type] is None:
            continue
        typ = str(row[i_type]).strip().lower()
        amt = row[i_amt] if i_amt is not None and i_amt < len(row) else None
        try:
            amt = float(amt)
        except (TypeError, ValueError):
            amt = None
        ts = row[i_time] if i_time is not None and i_time < len(row) else None
        when = ts.strftime("%Y-%m-%d") if isinstance(ts, datetime) else str(ts or "")[:10]
        comment = row[i_com] if i_com is not None and i_com < len(row) else ""

        if typ in ("deposit", "withdrawal"):
            deposits.append({"id": str(row[i_id]) if (i_id is not None and i_id < len(row)
                                                      and row[i_id]) else None,
                             "data": when, "tipo": typ, "valor": amt})
            continue

        tkr = norm_ticker(row[i_tick] if i_tick is not None and i_tick < len(row) else None)
        if not tkr:
            continue
        nome = row[i_name] if i_name is not None and i_name < len(row) else tkr
        d = data.setdefault(tkr, {"nome": nome, "compras": [], "vendas": [],
                                  "dividendos": [], "impostos": []})
        qty, price = parse_qty_price(comment)
        op_id = str(row[i_id]) if (i_id is not None and i_id < len(row) and row[i_id]) else None

        if "purchase" in typ or typ == "stock purchase":
            d["compras"].append({"id": op_id, "data": when, "qtd": qty, "preco": price,
                                 "custo_eur": abs(amt) if amt else None})
        elif "sell" in typ or "sale" in typ:
            d["vendas"].append({"id": op_id, "data": when, "qtd": qty, "preco": price,
                                "valor_eur": abs(amt) if amt else None})
        elif typ == "dividend":
            d["dividendos"].append({"id": op_id, "data": when, "valor_eur": amt})
        elif "withholding" in typ:
            d["impostos"].append({"id": op_id, "data": when, "valor_eur": amt})

    # --------------------------------------------------- juntar ao historico
    # Um extrato pode cobrir so um mes. Substituir o ficheiro apagaria tudo o
    # que veio antes - e o custo real das posicoes (usado no dashboard) deixava
    # de bater certo. Por isso juntamos, removendo repetidos pelo ID da operacao.
    # Excepcao: quando o extrato cobre desde o inicio da conta, ELE e a
    # historia toda. Juntar ao que ja existia so arrisca duplicados; a XTB e
    # a fonte de verdade e o que esta em disco e derivado dela.
    completo = _desde_o_inicio(path)
    antigo = {}
    if os.path.exists(OUT) and not completo:
        try:
            with open(OUT, "r", encoding="utf-8") as fh:
                antigo = json.load(fh)
        except Exception:
            antigo = {}
    if completo:
        print("  extrato completo desde o inicio da conta — substitui o histórico")

    def _chaves(item):
        """Duas assinaturas por movimento, porque nem todos tem ID.

        Os extratos antigos nao traziam o ID da operacao. Com `id OR data+valor`
        a mesma compra entrava duas vezes — uma sem ID (historico) e outra com
        (extrato novo) — e o investido da Meta aparecia a 671 EUR em vez de 393.
        Gerando as duas chaves, basta uma coincidir para o movimento ser
        reconhecido como ja conhecido.
        """
        saida = []
        if item.get("id"):
            saida.append(("id", str(item["id"])))
        saida.append(("dv", item.get("data"),
                      item.get("valor_eur"), item.get("custo_eur"),
                      item.get("valor")))
        return saida

    def juntar(novos, velhos):
        vistos, saida = set(), []
        for item in (velhos or []) + (novos or []):
            ks = _chaves(item)
            if any(k in vistos for k in ks):
                continue
            vistos.update(ks)
            saida.append(item)
        return saida

    novos_tickers, novas_ops = 0, 0
    for tkr, d in list(data.items()):
        ant = (antigo.get("por_ticker") or {}).get(tkr)
        if ant:
            for k in ("compras", "vendas", "dividendos", "impostos"):
                antes = len(d[k])
                d[k] = juntar(d[k], ant.get(k))
                novas_ops += max(0, len(d[k]) - len(ant.get(k) or []))
                del antes
        else:
            novos_tickers += 1
    # tickers que existiam antes e nao vem neste extrato mantem-se intactos
    for tkr, ant in (antigo.get("por_ticker") or {}).items():
        data.setdefault(tkr, ant)

    deposits = juntar(deposits, antigo.get("depositos"))

    # ordenar por data e somar totais
    def _fonte_sem_conta(caminho):
        """O periodo do extrato, sem o numero da conta que a XTB poe no nome."""
        nome = os.path.splitext(os.path.basename(caminho))[0]
        datas = re.findall(r"\d{4}-\d{2}-\d{2}", nome)
        if len(datas) >= 2:
            return f"extrato XTB {datas[0]} a {datas[-1]}"
        return "extrato XTB"

    for tkr, d in data.items():
        for k in ("compras", "vendas", "dividendos", "impostos"):
            d[k].sort(key=lambda x: x["data"])
        d["total_investido_eur"] = round(sum(c["custo_eur"] or 0 for c in d["compras"]), 2)
        d["total_vendido_eur"] = round(sum(v["valor_eur"] or 0 for v in d["vendas"]), 2)
        d["qtd_comprada"] = round(sum(c["qtd"] or 0 for c in d["compras"]), 4)
        d["div_bruto_eur"] = round(sum(x["valor_eur"] or 0 for x in d["dividendos"]), 2)
        d["imposto_eur"] = round(sum(x["valor_eur"] or 0 for x in d["impostos"]), 2)
        d["div_liquido_eur"] = round(d["div_bruto_eur"] + d["imposto_eur"], 2)

    deposits.sort(key=lambda x: x["data"])
    out = {
        # NOTA: a 'fonte' guarda so o periodo, nunca o nome completo do
        # ficheiro. A XTB nomeia os extratos EUR_<numero_de_conta>_<de>_<ate>,
        # e o numero da conta ficava gravado aqui sem necessidade nenhuma.
        # Nao e uma credencial, mas e um identificador — e para saber de que
        # periodo vieram os dados basta o periodo.
        "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fonte": _fonte_sem_conta(path),
        "depositos": deposits,
        "por_ticker": data,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"Escrito {OUT}")
    print(f"  {len(data)} instrumentos, {len(deposits)} movimentos de caixa")
    for t, d in sorted(data.items()):
        print(f"  {t:9} {len(d['compras'])} compras  investido {d['total_investido_eur']:8.2f} EUR"
              f"  dividendos liq. {d['div_liquido_eur']:6.2f} EUR")

    atualizar_portfolio(wb, data, completo=completo)


# ------------------------------------------------------------------ posicoes
def posicoes_abertas(wb):
    """Le a folha 'Open Positions' do export: quantidade, custo medio e preco atual."""
    ws = None
    for name in wb.sheetnames:
        if "open position" in name.lower():
            ws = wb[name]
            break
    if ws is None:
        return None, None, None

    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    # cabecalho da tabela de posicoes
    hidx = None
    for i, r in enumerate(rows):
        vals = [str(c).strip().lower() if c is not None else "" for c in r]
        if "ticker" in vals and "volume" in vals:
            hidx = i
            cols = {v: j for j, v in enumerate(vals) if v}
            break
    if hidx is None:
        return None, None, None

    # totais da conta (Value / Profit), que aparecem antes da tabela
    valor_total = None
    for r in rows[:hidx]:
        vals = [str(c).strip().lower() if c is not None else "" for c in r]
        if "value" in vals:
            for c in r:
                if isinstance(c, (int, float)):
                    valor_total = float(c)
                    break

    pos = {}
    for r in rows[hidx + 1:]:
        if not r or len(r) <= cols["ticker"]:
            continue
        tipo = str(r[cols.get("type", 4)] or "").strip().upper()
        if tipo == "BUY":          # ignora as linhas de detalhe por ordem
            continue
        tkr = norm_ticker(r[cols["ticker"]])
        if not tkr:
            continue
        try:
            vol = float(r[cols["volume"]])
        except (TypeError, ValueError):
            continue
        # nas linhas agregadas as colunas deslocam-se (nao tem 'Type')
        vals_num = [c for c in r[cols["volume"]:] if isinstance(c, (int, float))]
        valor = vals_num[1] if len(vals_num) > 1 else None      # Value
        custo_medio = vals_num[2] if len(vals_num) > 2 else None  # Open price
        pos[tkr] = {"shares": round(vol, 6), "valor_eur": valor, "avg_cost": custo_medio}
    return pos, valor_total, cols


def saldo_de_caixa(wb):
    """Dinheiro parado, somado dos movimentos de caixa do extrato.

    Antes este valor era escrito a mao e ficava para tras: o portfolio.json
    dizia 21,13 EUR quando ja so havia 7,04, porque entretanto houve um
    deposito e uma compra. Somar os movimentos e a unica forma de nao
    divergir — e so vale num extrato completo, claro.
    """
    try:
        ws = wb["Cash Operations"]
    except KeyError:
        return None
    cab, total = None, 0.0
    for r in ws.iter_rows(values_only=True):
        if r[0] == "Type" and r[1] == "Instrument":
            cab = {c: i for i, c in enumerate(r) if c}
            continue
        if not cab or not r[0] or str(r[0]).strip().lower() == "total":
            continue                       # a linha 'Total' e resumo, nao movimento
        try:
            total += float(r[cab["Amount"]])
        except (TypeError, ValueError, KeyError):
            continue
    return round(total, 2)


def atualizar_portfolio(wb, transacoes, completo=False):
    """Reescreve portfolio.json a partir das posicoes abertas do extrato."""
    pj = os.path.join(BASE, "portfolio.json")
    if not os.path.exists(pj):
        print("\n(portfolio.json nao encontrado — nao foi atualizado)")
        return
    pos, valor_total, _ = posicoes_abertas(wb)
    if not pos:
        print("\n(nao encontrei a folha 'Open Positions' — portfolio.json ficou como estava)")
        return

    with open(pj, "r", encoding="utf-8") as f:
        p = json.load(f)
    antigos = {h["ticker"]: h for h in p.get("holdings", [])}

    novos = []
    for tkr, d in sorted(pos.items(), key=lambda kv: -(kv[1]["valor_eur"] or 0)):
        base = antigos.get(tkr, {})
        novos.append({
            "ticker": tkr,
            "asset_class": base.get("asset_class", "stock"),
            "shares": d["shares"],
            "avg_cost": round(d["avg_cost"], 4) if d["avg_cost"] else base.get("avg_cost", 0),
            "current_price": base.get("current_price", 0),
        })
    p["holdings"] = novos

    saldo = saldo_de_caixa(wb) if completo else None
    if saldo is not None:
        antes = p.get("cash_usd")
        p["cash_usd"] = saldo          # nome historico; o valor esta em EUR
        if antes != saldo:
            print(f"\ncash: {antes} -> {saldo} EUR (somado do extrato)")

    p.setdefault("context", {})["notes"] = (
        p.get("context", {}).get("notes", "")
        + f" | Atualizado automaticamente de {os.path.basename(OUT)} em "
          f"{datetime.now().strftime('%Y-%m-%d')}."
    )[-1800:]

    with open(pj, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)

    print(f"\nportfolio.json atualizado a partir do extrato ({len(novos)} posicoes):")
    for h in novos:
        v = pos[h["ticker"]]["valor_eur"]
        print(f"  {h['ticker']:9} {h['shares']:>10} acoes  custo medio {h['avg_cost']:>9}"
              f"  valor {v if v else '-'} EUR")
    if valor_total:
        print(f"  Valor total das posicoes no extrato: {valor_total} EUR")
    print("  (os precos atuais sao obtidos ao vivo pelo dashboard)")


if __name__ == "__main__":
    main()
