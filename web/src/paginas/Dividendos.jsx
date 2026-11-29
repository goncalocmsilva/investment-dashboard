import { useEffect, useState } from "react";
import { getDividendos, forcarAtualizacao } from "../api.js";
import { eur } from "../formatos.js";
import Cartao from "../componentes/Cartao.jsx";
import CalendarioMes from "../componentes/CalendarioMes.jsx";
import TiraMeses from "../componentes/TiraMeses.jsx";
import Logo from "../componentes/Logo.jsx";

function Kpi({ etiqueta, valor, nota, cor = "text-texto" }) {
  return (
    <div className="rounded-xl border border-borda bg-painel px-4 py-3">
      <div className="text-[0.72rem] uppercase tracking-wide text-apagado">
        {etiqueta}
      </div>
      <div className={`tabular mt-1 text-[1.3rem] font-semibold leading-none ${cor}`}>
        {valor}
      </div>
      {nota && <div className="mt-1 text-[0.72rem] text-apagado">{nota}</div>}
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

export default function Dividendos() {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);
  const [aCarregar, setACarregar] = useState(true);
  const [mesAberto, setMesAberto] = useState(0);   // 0 = o mês corrente

  async function carregar(forcar = false) {
    setACarregar(true);
    setErro(null);
    try {
      if (forcar) await forcarAtualizacao();
      setD(await getDividendos());
    } catch (e) {
      setErro(e.message);
    } finally {
      setACarregar(false);
    }
  }

  useEffect(() => {
    carregar();
  }, []);

  if (erro) {
    return (
      <div className="rounded-2xl border border-vermelho/40 bg-vermelho/5 p-6">
        <div className="font-semibold text-vermelho">
          Não consegui construir o calendário
        </div>
        <p className="mt-2 text-sm text-apagado">{erro}</p>
      </div>
    );
  }

  if (!d) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-20 animate-pulse rounded-xl border border-borda bg-painel"
            />
          ))}
        </div>
        <div className="h-64 animate-pulse rounded-2xl border border-borda bg-painel" />
        <p className="text-center text-[0.75rem] text-apagado">
          A ler o histórico de pagamentos de cada empresa…
        </p>
      </div>
    );
  }

  const pagadoras = d.empresas.filter((e) => e.anualBruto > 0);
  const naoPagam = d.empresas.filter((e) => e.anualBruto <= 0);

  return (
    <div className="aparecer space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.6rem] font-semibold leading-none tracking-tight">
            Dividendos
          </h1>
          <p className="mt-1.5 text-sm text-apagado">
            Projeção dos próximos 12 meses, a partir do que cada empresa pagou
            de facto no último ano
          </p>
        </div>
        <button
          onClick={() => carregar(true)}
          disabled={aCarregar}
          className="rounded-lg border border-borda-clara bg-painel px-3.5 py-2 text-[0.82rem] font-medium text-texto/90 transition hover:border-azul hover:text-azul disabled:opacity-50"
        >
          {aCarregar ? "A atualizar…" : "Atualizar"}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi
          etiqueta="A receber num ano"
          valor={eur(d.anualLiquido)}
          nota="já com a retenção descontada"
          cor="text-verde"
        />
        <Kpi
          etiqueta="Média por mês"
          valor={eur(d.mediaMensal)}
          nota="os meses não são iguais — vê a grelha"
        />
        <Kpi
          etiqueta="Imposto retido"
          valor={eur(d.impostoAno)}
          nota={`${((d.impostoAno / d.anualBruto) * 100 || 0).toFixed(0)} % do bruto, na fonte`}
          cor="text-amarelo"
        />
        <Kpi
          etiqueta="Já recebido"
          valor={eur(d.totalRecebido)}
          nota={`${d.recebidos.length} pagamentos no extrato`}
        />
      </div>

      {d.diasDesdeExtrato > 20 && (
        <div className="rounded-xl border border-amarelo/30 bg-amarelo/5 px-4 py-3 text-[0.85rem] leading-relaxed text-texto/85">
          <span className="font-semibold text-amarelo">
            O extrato tem {d.diasDesdeExtrato} dias.
          </span>{" "}
          A última importação foi a{" "}
          {new Date(d.extratoAte + "T12:00:00").toLocaleDateString("pt-PT", {
            day: "numeric",
            month: "long",
          })}
          , por isso os pagamentos desde então aparecem a amarelo — já devem ter
          entrado, mas não há como confirmar. Importa o extrato novo da XTB para
          o calendário passar a ler em vez de adivinhar.
        </div>
      )}

      <Cartao
        titulo="Quando entra o dinheiro"
        acao="confirmado no extrato até à data da última importação"
      >
        <TiraMeses meses={d.meses} indice={mesAberto} aoMudar={setMesAberto} />
        <div className="mt-5 border-t border-borda pt-4">
          <CalendarioMes
            meses={d.meses}
            indice={mesAberto}
            aoMudar={(i) => setMesAberto(Math.max(0, Math.min(d.meses.length - 1, i)))}
          />
        </div>
      </Cartao>

      <div className="grid gap-4 lg:grid-cols-5">
        <Cartao
          titulo="Por empresa"
          acao={`${pagadoras.length} de ${d.nPosicoes} pagam`}
          className="lg:col-span-3"
        >
          <table className="w-full text-[0.84rem]">
            <caption className="sr-only">
              Dividendo anual esperado por empresa, com frequência de pagamento
              e retenção na fonte.
            </caption>
            <thead>
              <tr className="border-b border-borda text-[0.7rem] uppercase tracking-wide text-apagado">
                <th scope="col" className="py-2 text-left font-medium">
                  Empresa
                </th>
                <th scope="col" className="py-2 text-left font-medium">
                  Paga
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Retenção
                </th>
                <th scope="col" className="py-2 text-right font-medium">
                  Líquido/ano
                </th>
              </tr>
            </thead>
            <tbody>
              {pagadoras.map((e) => (
                <tr key={e.ticker} className="border-b border-borda/50">
                  <td className="py-2.5 pr-3">
                    <div className="flex items-center gap-2.5">
                      <Logo dominio={e.dominio} ticker={e.ticker} tamanho={26} />
                      <div className="min-w-0">
                        <div className="truncate font-medium leading-tight">
                          {e.nome}
                        </div>
                        <div className="text-[0.68rem] text-apagado">
                          {e.ticker}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="py-2.5 text-left text-texto/80">
                    {e.frequencia}
                  </td>
                  <td className="tabular py-2.5 text-right text-texto/80">
                    {(e.retencao * 100).toFixed(e.retencao * 100 % 1 ? 2 : 0)} %
                    <div className="text-[0.66rem] text-apagado">
                      {e.paisFiscal}
                    </div>
                  </td>
                  <td className="tabular py-2.5 text-right font-semibold text-verde">
                    {eur(e.anualLiquido)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {naoPagam.length > 0 && (
            <p className="mt-3 border-t border-borda pt-3 text-[0.78rem] leading-relaxed text-apagado">
              Não entram:{" "}
              {naoPagam
                .map((e) =>
                  e.acumulacao
                    ? `${e.ticker} (acumulação — reinveste em vez de distribuir)`
                    : `${e.ticker} (não paga dividendo)`
                )
                .join(", ")}
              .
            </p>
          )}
        </Cartao>

        <Cartao
          titulo="Já recebido"
          acao="do extrato XTB"
          className="lg:col-span-2"
        >
          {d.recebidos.length ? (
            <>
              <ul className="divide-y divide-borda/50">
                {d.recebidos.map((r, i) => (
                  <li
                    key={i}
                    className="flex items-baseline gap-3 py-2 text-[0.82rem]"
                  >
                    <span className="tabular w-[4.6rem] shrink-0 text-apagado">
                      {dataCurta(r.data)}
                    </span>
                    <span className="min-w-0 flex-1 truncate">{r.ticker}</span>
                    <span className="tabular shrink-0 font-medium text-verde">
                      {eur(r.valorEur)}
                    </span>
                  </li>
                ))}
              </ul>
              <div className="mt-2 flex justify-between border-t border-borda pt-2 text-[0.84rem] font-semibold">
                <span>Total líquido</span>
                <span className="tabular text-verde">{eur(d.totalRecebido)}</span>
              </div>
            </>
          ) : (
            <p className="text-[0.82rem] text-apagado">
              Ainda sem dividendos no extrato importado.
            </p>
          )}
        </Cartao>
      </div>

      <div className="rounded-xl border border-borda bg-painel-alto/40 px-4 py-3 text-[0.8rem] leading-relaxed text-apagado">
        <span className="font-semibold text-texto/85">Como isto é calculado.</span>{" "}
        Repete-se o que cada empresa pagou nos últimos 12 meses, com a
        quantidade de ações que tens hoje. Não é garantia: as empresas mudam o
        valor e as datas, e um corte de dividendo não aparece aqui até
        acontecer. A retenção segue o país da empresa, não o da bolsa — por isso
        a Meta conta como americana (15 %) apesar de a teres comprada em
        Frankfurt.
        <br />
        <span className="text-amarelo/90">
          Falta aqui o imposto português.
        </span>{" "}
        Estes valores são líquidos da retenção na fonte, mas dividendos
        estrangeiros são tributados em Portugal e há crédito de imposto pelo
        que já foi retido. Não sou consultor fiscal e isto continua por
        esclarecer desde julho — vale a pena confirmares como declarar antes
        que o montante cresça.
      </div>

      <p className="pb-6 text-center text-[0.7rem] text-apagado">
        Histórico de pagamentos via Yahoo Finance · atualizado às{" "}
        {new Date(d.atualizado).toLocaleTimeString("pt-PT")}
      </p>
    </div>
  );
}
