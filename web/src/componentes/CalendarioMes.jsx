import { useMemo, useState } from "react";
import Logo from "./Logo.jsx";
import { eur } from "../formatos.js";

/* Calendario a serio: um mes, com os dias, e em cada dia quem paga.
 *
 * A grelha de doze meses respondia a "em que meses entra dinheiro". Esta
 * responde a "em que DIA e que a Realty me paga" — que e a pergunta a seguir.
 * As duas convivem: a tira de meses em cima serve de selector. */

const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
  "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** 0 = segunda, 6 = domingo (o getDay() do JS tem o domingo em 0). */
const primeiroDiaSemana = (ano, mes) => (new Date(ano, mes - 1, 1).getDay() + 6) % 7;
const diasNoMes = (ano, mes) => new Date(ano, mes, 0).getDate();

export default function CalendarioMes({ meses = [], indice, aoMudar }) {
  const [diaAberto, setDiaAberto] = useState(null);
  const actual = meses[indice];

  const [ano, mes] = useMemo(() => {
    const [a, m] = (actual?.mes || "").split("-");
    return [Number(a), Number(m)];
  }, [actual]);

  // pagamentos agrupados pelo dia do mes
  const porDia = useMemo(() => {
    const d = {};
    for (const p of actual?.pagamentos || []) {
      const dia = Number(p.data.split("-")[2]);
      (d[dia] ||= []).push(p);
    }
    return d;
  }, [actual]);

  if (!actual || !ano) return null;

  const hoje = new Date();
  const ehMesDeHoje = hoje.getFullYear() === ano && hoje.getMonth() + 1 === mes;
  const diaDeHoje = hoje.getDate();

  const celulas = [];
  for (let i = 0; i < primeiroDiaSemana(ano, mes); i++) celulas.push(null);
  for (let dia = 1; dia <= diasNoMes(ano, mes); dia++) celulas.push(dia);
  while (celulas.length % 7) celulas.push(null);

  return (
    <div>
      {/* ------------------------------------------------------ navegacao */}
      <div className="mb-3 flex items-center gap-2">
        <button
          onClick={() => aoMudar(indice - 1)}
          disabled={indice <= 0}
          aria-label="Mês anterior"
          className="rounded-lg border border-borda-clara bg-painel px-2.5 py-1 text-apagado transition hover:border-azul hover:text-azul disabled:opacity-30"
        >
          ◀
        </button>
        <button
          onClick={() => aoMudar(indice + 1)}
          disabled={indice >= meses.length - 1}
          aria-label="Mês seguinte"
          className="rounded-lg border border-borda-clara bg-painel px-2.5 py-1 text-apagado transition hover:border-azul hover:text-azul disabled:opacity-30"
        >
          ▶
        </button>

        <h3 className="ml-1 text-[1.15rem] font-semibold capitalize">
          {MESES[mes - 1]} {ano}
        </h3>

        {actual.liquido > 0 && (
          <span className="tabular rounded-lg bg-verde/12 px-2.5 py-1 text-[0.85rem] font-semibold text-verde">
            + {eur(actual.liquido)}
          </span>
        )}

        {indice !== 0 && (
          <button
            onClick={() => aoMudar(0)}
            className="ml-auto text-[0.76rem] text-apagado transition hover:text-azul"
          >
            voltar a este mês
          </button>
        )}
      </div>

      {/* --------------------------------------------------------- grelha */}
      <div className="grid grid-cols-7 gap-1.5">
        {DIAS.map((d) => (
          <div
            key={d}
            className="py-1 text-center text-[0.68rem] font-semibold uppercase tracking-wide text-apagado"
          >
            {d}
          </div>
        ))}

        {celulas.map((dia, i) => {
          if (dia === null)
            return (
              <div
                key={`v${i}`}
                className="min-h-[5.5rem] rounded-lg border border-borda/40 bg-fundo/40"
              />
            );

          const eventos = porDia[dia] || [];
          const total = eventos.reduce((s, e) => s + e.liquido, 0);
          const ehHoje = ehMesDeHoje && dia === diaDeHoje;

          return (
            <div
              key={dia}
              className={`min-h-[5.5rem] rounded-lg border p-1.5 ${
                ehHoje
                  ? "border-azul bg-painel ring-1 ring-azul/50"
                  : eventos.length
                    ? "border-verde/25 bg-painel"
                    : "border-borda bg-painel/50"
              }`}
            >
              <div className="mb-1 flex items-baseline justify-between">
                <span
                  className={`text-[0.76rem] ${
                    ehHoje ? "font-bold text-azul" : "text-apagado"
                  }`}
                >
                  {dia}
                </span>
                {total > 0 && (
                  <span className="tabular text-[0.7rem] font-semibold text-verde">
                    +{eur(total)}
                  </span>
                )}
              </div>

              {eventos.map((e, k) => (
                <div
                  key={k}
                  title={
                    `${e.nome} · ${eur(e.liquido)} líquido` +
                    (e.recebido
                      ? " · confirmado no extrato"
                      : e.passado
                        ? " · já deve ter entrado, mas o extrato não confirma"
                        : " · previsto")
                  }
                  className={`mb-1 flex w-full items-center gap-1.5 rounded-md border px-1 py-1 text-left ${
                    e.recebido
                      ? "border-verde/50 bg-verde/10"
                      : e.passado
                        ? "border-amarelo/40 bg-amarelo/5"
                        : "border-borda-clara bg-painel-alto"
                  }`}
                >
                  <Logo dominio={e.dominio} ticker={e.ticker} tamanho={16} />
                  <span className="min-w-0 flex-1 truncate text-[0.64rem] font-medium">
                    {e.ticker}
                  </span>
                  {e.recebido && (
                    <span className="shrink-0 text-[0.6rem] text-verde">✓</span>
                  )}
                </div>
              ))}
            </div>
          );
        })}
      </div>

      {/* ------------------------------------------------- lista do mes */}
      {actual.pagamentos.length > 0 && (
        <ul className="mt-4 divide-y divide-borda/50 border-t border-borda pt-1">
          {actual.pagamentos.map((p, i) => (
            <li key={i} className="flex items-center gap-2.5 py-2">
              <span className="tabular w-11 shrink-0 text-[0.72rem] text-apagado">
                dia {Number(p.data.split("-")[2])}
              </span>
              <Logo dominio={p.dominio} ticker={p.ticker} tamanho={22} />
              <span className="min-w-0 flex-1 truncate text-[0.84rem]">
                {p.nome}
              </span>
              <span className="shrink-0 text-[0.7rem] text-apagado">
                {p.recebido
                  ? "recebido"
                  : p.passado
                    ? "por confirmar"
                    : p.vps
                      ? `${p.vps}/ação`
                      : "previsto"}
              </span>
              <span
                className={`tabular w-16 shrink-0 text-right text-[0.84rem] font-medium ${
                  p.recebido
                    ? "text-verde"
                    : p.passado
                      ? "text-amarelo"
                      : "text-texto/80"
                }`}
              >
                {eur(p.liquido)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {actual.pagamentos.length === 0 && (
        <p className="mt-4 border-t border-borda pt-3 text-center text-[0.8rem] text-apagado">
          Nenhum pagamento previsto neste mês.
        </p>
      )}

      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[0.7rem] text-apagado">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-verde/50 bg-verde/20" />
          recebido (confirmado no extrato)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-amarelo/50 bg-amarelo/15" />
          já deve ter entrado, por confirmar
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-borda-clara bg-painel-alto" />
          previsto
        </span>
      </div>
    </div>
  );
}
