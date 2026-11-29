import { useEffect, useState } from "react";
import { getPosicao } from "../api.js";
import { eur, eurSinal, pct, pctDirecto, sinalCor } from "../formatos.js";
import Logo from "./Logo.jsx";
import Area from "./Area.jsx";

function Campo({ etiqueta, valor, cor = "text-texto" }) {
  return (
    <div>
      <div className="text-[0.68rem] uppercase tracking-wide text-apagado">
        {etiqueta}
      </div>
      <div className={`tabular mt-0.5 text-[0.95rem] font-semibold ${cor}`}>
        {valor}
      </div>
    </div>
  );
}

const dataCurta = (iso) =>
  iso
    ? new Date(iso + "T12:00:00").toLocaleDateString("pt-PT", {
        day: "2-digit",
        month: "short",
        year: "2-digit",
      })
    : "—";

export default function PainelPosicao({ ticker, aoFechar }) {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);

  useEffect(() => {
    if (!ticker) return;
    setD(null);
    setErro(null);
    getPosicao(ticker).then(setD).catch((e) => setErro(e.message));
  }, [ticker]);

  // Escape fecha: num painel que tapa a lista, e o reflexo de toda a gente.
  useEffect(() => {
    const f = (e) => e.key === "Escape" && aoFechar();
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [aoFechar]);

  if (!ticker) return null;

  return (
    <>
      <div
        className="fixed inset-0 z-40 bg-black/50"
        onClick={aoFechar}
        aria-hidden="true"
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`Detalhe de ${d?.nome || ticker}`}
        className="fixed right-0 top-0 z-50 flex h-full w-full max-w-[32rem] flex-col border-l border-borda bg-painel shadow-2xl"
        style={{ animation: "entrar .22s ease both" }}
      >
        <header className="flex items-center gap-3 border-b border-borda px-5 py-4">
          <Logo dominio={d?.dominio} ticker={ticker} tamanho={36} />
          <div className="min-w-0 flex-1">
            <div className="truncate font-semibold leading-tight">
              {d?.nome || ticker}
            </div>
            <div className="truncate text-[0.72rem] text-apagado">
              {ticker}
              {d?.setor ? ` · ${d.setor}` : ""}
              {d?.pais ? ` · ${d.pais}` : ""}
              {d?.moeda ? ` · ${d.moeda}` : ""}
            </div>
          </div>
          <button
            onClick={aoFechar}
            aria-label="Fechar"
            className="rounded-lg border border-borda-clara px-2.5 py-1 text-apagado transition hover:border-azul hover:text-azul"
          >
            ✕
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {erro && (
            <p className="rounded-lg border border-vermelho/40 bg-vermelho/5 p-3 text-sm text-vermelho">
              {erro}
            </p>
          )}

          {!d && !erro && (
            <div className="space-y-3">
              {[0, 1, 2].map((i) => (
                <div
                  key={i}
                  className="h-16 animate-pulse rounded-xl bg-painel-alto"
                />
              ))}
            </div>
          )}

          {d && (
            <>
              <div className="grid grid-cols-2 gap-x-4 gap-y-4 rounded-xl border border-borda bg-painel-alto/40 px-4 py-3.5">
                <Campo etiqueta="Valor hoje" valor={eur(d.valor)} />
                <Campo
                  etiqueta="Ganho / perda"
                  valor={`${eurSinal(d.pl)} · ${pctDirecto(d.plPct, 1)}`}
                  cor={sinalCor(d.pl)}
                />
                <Campo etiqueta="Investido" valor={eur(d.custo)} />
                <Campo
                  etiqueta="Variação do dia"
                  valor={pct(d.variacaoDia, 2)}
                  cor={sinalCor(d.variacaoDia)}
                />
                <Campo
                  etiqueta="Quantidade"
                  valor={d.quantidade?.toLocaleString("pt-PT", {
                    maximumFractionDigits: 4,
                  })}
                />
                <Campo etiqueta="Peso na carteira" valor={`${d.peso.toFixed(1)} %`} />
                <Campo etiqueta="Preço médio" valor={eur(d.custo / d.quantidade)} />
                <Campo etiqueta="Preço agora" valor={eur(d.valor / d.quantidade)} />
              </div>

              {d.historico?.length > 1 && (
                <section className="mt-5">
                  <h3 className="mb-1 text-[0.8rem] font-semibold">
                    Preço, últimos 6 meses
                  </h3>
                  <p className="mb-2 text-[0.7rem] text-apagado">
                    Em {d.moeda}, como está cotada na bolsa — não convertido.
                  </p>
                  <Area
                    pontos={d.historico}
                    cor={d.pl >= 0 ? "#22c55e" : "#ef4444"}
                    altura={110}
                    descricao={`Cotação de ${d.nome} nos últimos seis meses, em ${d.moeda}.`}
                  />
                </section>
              )}

              <section className="mt-6">
                <h3 className="mb-2 text-[0.8rem] font-semibold">
                  Os meus aportes
                </h3>
                {d.compras?.length ? (
                  <ul className="divide-y divide-borda/50">
                    {d.compras.map((c, i) => (
                      <li
                        key={i}
                        className="flex items-baseline gap-3 py-2 text-[0.82rem]"
                      >
                        <span className="tabular w-[4.6rem] shrink-0 text-apagado">
                          {dataCurta(c.data)}
                        </span>
                        <span className="min-w-0 flex-1 truncate text-texto/85">
                          {c.parcial ? (
                            <span className="text-apagado">
                              valor do extrato, sem quantidade registada
                            </span>
                          ) : (
                            `${c.quantidade} @ ${c.preco}`
                          )}
                        </span>
                        <span className="tabular shrink-0 font-medium">
                          {eur(c.custoEur)}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-[0.8rem] text-apagado">
                    Sem compras no extrato importado.
                  </p>
                )}
                {d.totalInvestido != null && (
                  <div className="mt-2 flex justify-between border-t border-borda pt-2 text-[0.82rem]">
                    <span className="text-apagado">Total investido (extrato)</span>
                    <span className="tabular font-semibold">
                      {eur(d.totalInvestido)}
                    </span>
                  </div>
                )}
              </section>

              <section className="mt-6 pb-4">
                <h3 className="mb-2 text-[0.8rem] font-semibold">
                  Dividendos recebidos
                </h3>
                {d.dividendos?.length ? (
                  <>
                    <ul className="divide-y divide-borda/50">
                      {d.dividendos.map((x, i) => (
                        <li
                          key={i}
                          className="flex items-baseline justify-between py-2 text-[0.82rem]"
                        >
                          <span className="tabular text-apagado">
                            {dataCurta(x.data)}
                          </span>
                          <span className="tabular font-medium text-verde">
                            {eur(x.valorEur)}
                          </span>
                        </li>
                      ))}
                    </ul>
                    <div className="mt-2 space-y-1 border-t border-borda pt-2 text-[0.82rem]">
                      <div className="flex justify-between">
                        <span className="text-apagado">Imposto retido</span>
                        <span className="tabular">{eur(d.impostoPago || 0)}</span>
                      </div>
                      <div className="flex justify-between font-semibold">
                        <span>Líquido recebido</span>
                        <span className="tabular text-verde">
                          {eur(d.dividendoRecebido || 0)}
                        </span>
                      </div>
                    </div>
                  </>
                ) : (
                  <p className="text-[0.8rem] text-apagado">
                    Ainda não recebeste dividendos desta posição.
                    {d.dividendoAno > 0 &&
                      ` A taxa actual, renderia ${eur(d.dividendoAno)} por ano.`}
                  </p>
                )}
              </section>
            </>
          )}
        </div>
      </aside>
    </>
  );
}
