import { useMemo, useState } from "react";
import Logo from "./Logo.jsx";
import { eur, eurSinal, pct, pctDirecto, sinalCor } from "../formatos.js";

/* Uma tabela, nao cartoes espalhados por tres colunas.
   Comparar oito numeros exige que estejam alinhados na mesma coluna — em
   cartoes, o olho tem de saltar e a comparacao deixa de ser possivel. */

const COLUNAS = [
  { id: "nome", etiqueta: "Empresa", alinha: "left" },
  { id: "peso", etiqueta: "Peso", alinha: "right" },
  { id: "valor", etiqueta: "Valor", alinha: "right" },
  { id: "pl", etiqueta: "P&L", alinha: "right" },
  { id: "variacaoDia", etiqueta: "Dia", alinha: "right" },
  { id: "yieldPct", etiqueta: "Yield", alinha: "right" },
  { id: "dividendoAno", etiqueta: "Div./ano", alinha: "right" },
];

export default function TabelaPosicoes({ posicoes = [], aoEscolher, escolhido }) {
  const [ordem, setOrdem] = useState({ campo: "valor", desc: true });

  const ordenadas = useMemo(() => {
    const c = [...posicoes];
    c.sort((a, b) => {
      const x = a[ordem.campo];
      const y = b[ordem.campo];
      if (typeof x === "string") return ordem.desc ? y.localeCompare(x) : x.localeCompare(y);
      const vx = x ?? -Infinity;
      const vy = y ?? -Infinity;
      return ordem.desc ? vy - vx : vx - vy;
    });
    return c;
  }, [posicoes, ordem]);

  function ordenarPor(campo) {
    setOrdem((o) =>
      o.campo === campo ? { campo, desc: !o.desc } : { campo, desc: true }
    );
  }

  const pesoMax = Math.max(...posicoes.map((p) => p.peso), 1);

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[0.86rem]">
        <caption className="sr-only">
          Posições da carteira, com peso, valor, ganho ou perda desde a compra,
          variação do dia e rendimento de dividendos.
        </caption>
        <thead>
          <tr className="border-b border-borda text-[0.72rem] uppercase tracking-wide text-apagado">
            {COLUNAS.map((c) => {
              const activa = ordem.campo === (c.id === "nome" ? "nome" : c.id);
              return (
                <th
                  key={c.id}
                  scope="col"
                  className={`py-2 font-medium ${
                    c.alinha === "right" ? "text-right" : "text-left"
                  }`}
                  aria-sort={
                    activa ? (ordem.desc ? "descending" : "ascending") : "none"
                  }
                >
                  <button
                    onClick={() => ordenarPor(c.id)}
                    className={`transition hover:text-texto ${
                      activa ? "text-texto" : ""
                    }`}
                  >
                    {c.etiqueta}
                    <span className="ml-1 inline-block w-2">
                      {activa ? (ordem.desc ? "▾" : "▴") : ""}
                    </span>
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>

        <tbody>
          {ordenadas.map((p) => (
            <tr
              key={p.ticker}
              onClick={() => aoEscolher?.(p.ticker)}
              className={`cursor-pointer border-b border-borda/50 transition ${
                escolhido === p.ticker ? "bg-azul/10" : "hover:bg-painel-alto/60"
              }`}
            >
              <td className="py-2.5 pr-3">
                <div className="flex items-center gap-2.5">
                  <Logo dominio={p.dominio} ticker={p.ticker} tamanho={28} />
                  <div className="min-w-0">
                    <div className="truncate font-medium leading-tight">
                      {p.nome}
                    </div>
                    <div className="truncate text-[0.7rem] text-apagado">
                      {p.ticker} · {p.setor}
                    </div>
                  </div>
                </div>
              </td>

              <td className="py-2.5 pl-3 text-right">
                <div className="tabular">{p.peso.toFixed(1)} %</div>
                {/* a barra repete o numero de proposito: deixa ver a
                    concentracao sem ler coluna nenhuma */}
                <div className="ml-auto mt-1 h-1 w-14 overflow-hidden rounded bg-painel-alto">
                  <div
                    className="h-full rounded bg-azul"
                    style={{ width: `${(p.peso / pesoMax) * 100}%` }}
                  />
                </div>
              </td>

              <td className="tabular py-2.5 pl-3 text-right font-medium">
                {eur(p.valor)}
              </td>

              <td className="py-2.5 pl-3 text-right">
                <div className={`tabular font-medium ${sinalCor(p.pl)}`}>
                  {eurSinal(p.pl)}
                </div>
                <div className={`tabular text-[0.72rem] ${sinalCor(p.pl)}`}>
                  {pctDirecto(p.plPct, 1)}
                </div>
              </td>

              <td
                className={`tabular py-2.5 pl-3 text-right ${sinalCor(
                  p.variacaoDia
                )}`}
              >
                {pct(p.variacaoDia, 1)}
              </td>

              <td className="tabular py-2.5 pl-3 text-right text-texto/80">
                {p.yieldPct ? `${p.yieldPct.toFixed(2)} %` : "—"}
              </td>

              <td className="tabular py-2.5 pl-3 text-right text-texto/80">
                {p.dividendoAno ? eur(p.dividendoAno) : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
