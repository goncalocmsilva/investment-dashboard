import { useEffect, useState } from "react";
import {
  getHoje,
  getBriefing,
  getBriefingDiario,
  forcarAtualizacao,
} from "../api.js";
import { eur, eurSinal, pct, pctDirecto, sinalCor, dataLonga } from "../formatos.js";
import Cartao from "../componentes/Cartao.jsx";
import Area from "../componentes/Area.jsx";
import Movers from "../componentes/Movers.jsx";
import Indices from "../componentes/Indices.jsx";
import Briefing from "../componentes/Briefing.jsx";
import BriefingDiario from "../componentes/BriefingDiario.jsx";

function MiniKpi({ etiqueta, valor, nota, cor = "text-texto" }) {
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

/** Bolsa aberta ou fechada — e, se aberta, que os dados se renovam sozinhos.
 *  Sem isto nao se percebia se um numero parado estava parado por o mercado
 *  estar fechado ou por a pagina ter deixado de ir buscar dados. */
function EstadoMercado({ mercado }) {
  if (!mercado) return null;
  const { abertoUS, abertoEU, aberto } = mercado;
  const onde = [abertoUS && "EUA", abertoEU && "Europa"]
    .filter(Boolean)
    .join(" e ");

  return (
    <span
      className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-[0.78rem] ${
        aberto
          ? "border-verde/30 bg-verde/10 text-verde"
          : "border-borda-clara bg-painel text-apagado"
      }`}
      title={
        aberto
          ? "Os valores renovam-se sozinhos a cada minuto."
          : "Mercado fechado: não há nada novo para ir buscar."
      }
    >
      <span
        className={`h-2 w-2 rounded-full ${
          aberto ? "animate-pulse bg-verde" : "bg-apagado"
        }`}
      />
      {aberto ? `${onde} a negociar` : "mercado fechado"}
    </span>
  );
}

export default function Hoje() {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);
  const [aCarregar, setACarregar] = useState(true);
  // O briefing da manha vem a parte: e um ficheiro em disco, nao depende
  // do Yahoo, e nao deve atrasar os numeros do topo.
  const [briefingDia, setBriefingDia] = useState(null);

  async function carregar(forcar = false, silencioso = false) {
    if (!silencioso) setACarregar(true);
    setErro(null);
    try {
      if (forcar) await forcarAtualizacao();
      const dados = await getHoje();
      setD(dados);
      // Os numeros aparecem ja; o texto do briefing pode demorar alguns
      // segundos a ser escrito, por isso vem a seguir e sozinho.
      if (!dados.briefing?.empresas) {
        getBriefing()
          .then((b) => setD((atual) => (atual ? { ...atual, briefing: b } : atual)))
          .catch(() => {});
      }
    } catch (e) {
      // numa renovacao automatica falhada, fica com os dados que ja tinha
      if (!silencioso) setErro(e.message);
    } finally {
      if (!silencioso) setACarregar(false);
    }
  }

  useEffect(() => {
    carregar();
    getBriefingDiario()
      .then(setBriefingDia)
      .catch(() => setBriefingDia({ fonte: "erro" }));
  }, []);

  // Com a bolsa aberta vai buscar dados de minuto a minuto, sozinho. Fechada,
  // nao ha nada a atualizar — pedir na mesma so gastava chamadas ao Yahoo.
  const aberto = d?.mercado?.aberto;
  useEffect(() => {
    if (!aberto) return;
    const id = setInterval(() => carregar(true, true), 60000);
    return () => clearInterval(id);
  }, [aberto]);

  if (erro) {
    return (
      <div className="rounded-2xl border border-vermelho/40 bg-vermelho/5 p-6">
        <div className="font-semibold text-vermelho">Não consegui falar com a API</div>
        <p className="mt-2 text-sm text-apagado">
          {erro}. Confirma que o servidor está a correr:
        </p>
        <code className="mt-2 block rounded bg-painel-alto px-3 py-2 text-xs text-texto/80">
          .\.venv\Scripts\python -m uvicorn api.main:app --reload --port 8000
        </code>
      </div>
    );
  }

  if (!d) {
    return (
      <div className="space-y-4">
        <div className="h-44 animate-pulse rounded-2xl border border-borda bg-painel" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-20 animate-pulse rounded-xl border border-borda bg-painel"
            />
          ))}
        </div>
      </div>
    );
  }

  const subiu = (d.variacaoDia ?? 0) >= 0;
  const corLinha = subiu ? "#22c55e" : "#ef4444";

  return (
    <div className="aparecer space-y-4">
      {/* ---------------------------------------------------- cabecalho */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.6rem] font-semibold leading-none tracking-tight">
            Hoje
          </h1>
          <p className="mt-1.5 text-sm capitalize text-apagado">{dataLonga()}</p>
        </div>

        <div className="flex items-center gap-3">
          <EstadoMercado mercado={d.mercado} />
          <button
            onClick={() => carregar(true)}
            disabled={aCarregar}
            className="rounded-lg border border-borda-clara bg-painel px-3.5 py-2 text-[0.82rem] font-medium text-texto/90 transition hover:border-azul hover:text-azul disabled:opacity-50"
          >
            {aCarregar ? "A atualizar…" : "Atualizar"}
          </button>
        </div>
      </div>

      {/* ------------------------------------------- a resposta principal */}
      <section className="overflow-hidden rounded-2xl border border-borda bg-painel">
        <div className="flex flex-wrap items-end justify-between gap-6 px-6 pt-5">
          <div>
            <div className="text-[0.75rem] uppercase tracking-wide text-apagado">
              Valor da carteira
            </div>
            <div className="tabular mt-1 text-[2.9rem] font-bold leading-none tracking-tight">
              {eur(d.total)}
            </div>
            <div className="mt-2.5 flex items-center gap-2">
              <span
                className={`tabular rounded-md px-2 py-1 text-[0.86rem] font-semibold ${
                  subiu
                    ? "bg-verde/15 text-verde"
                    : "bg-vermelho/15 text-vermelho"
                }`}
              >
                {pct(d.variacaoDia)} · {eurSinal(d.impactoDia)}
              </span>
              <span className="text-[0.78rem] text-apagado">
                {d.mercado?.emCurso
                  ? "hoje, sessão a decorrer"
                  : d.mercado?.data
                    ? `fecho de ${new Date(d.mercado.data + "T12:00:00")
                        .toLocaleDateString("pt-PT", {
                          weekday: "long",
                          day: "numeric",
                          month: "long",
                        })}`
                    : "último dia de negociação"}
              </span>
            </div>
          </div>

          <div className="text-right">
            <div className="text-[0.75rem] uppercase tracking-wide text-apagado">
              Desde a compra
            </div>
            <div
              className={`tabular mt-1 text-[1.5rem] font-semibold leading-none ${sinalCor(
                d.pl
              )}`}
            >
              {eurSinal(d.pl)}
            </div>
            <div className={`tabular mt-1 text-[0.82rem] ${sinalCor(d.pl)}`}>
              {pctDirecto(d.plPct)}
            </div>
          </div>
        </div>

        <div className="mt-2">
          <Area pontos={d.historico} cor={corLinha} altura={150} />
        </div>
        <p className="px-6 pb-3 text-[0.7rem] text-apagado">
          Valor total registado em cada dia em que abriste o dashboard
          ({d.historico?.length || 0} pontos). A linha é descritiva, não uma
          previsão.
        </p>
      </section>

      {/* -------------------------------------------------- mini-KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MiniKpi
          etiqueta="Rendimento anual"
          valor={eur(d.rendimentoAnual ?? 0)}
          nota="dividendos esperados a 12 meses"
        />
        <MiniKpi etiqueta="Posições" valor={d.nPosicoes} nota="empresas e ETF" />
        <MiniKpi
          etiqueta="Dinheiro parado"
          valor={eur(d.cash)}
          nota={d.cash > 50 ? "acima do normal" : "a aguardar aporte"}
          cor={d.cash > 50 ? "text-amarelo" : "text-texto"}
        />
        <MiniKpi
          etiqueta="Aportes seguidos"
          valor={`${d.aportesSeguidos} meses`}
          nota="o que faz a carteira crescer"
          cor={d.aportesSeguidos >= 3 ? "text-verde" : "text-texto"}
        />
      </div>

      {/* ------------------------------------- o briefing: muda a tese? */}
      <Cartao
        titulo="Briefing de hoje"
        acao="aconteceu algo que mude a tese?"
      >
        <BriefingDiario dados={briefingDia} />
      </Cartao>

      {/* ---------------------------------------- o dia, contado em texto */}
      <Cartao
        titulo="O que aconteceu"
        acao="empresa a empresa · últimas 72 h"
      >
        <Briefing briefing={d.briefing} />
      </Cartao>

      {/* --------------------------------------------------- duas colunas */}
      <div className="grid gap-4 lg:grid-cols-5">
        <Cartao
          titulo="Quem mexeu a carteira"
          acao="barra = impacto em euros"
          className="lg:col-span-3"
        >
          <Movers movers={d.movers} />
        </Cartao>

        <div className="space-y-4 lg:col-span-2">
          <Cartao titulo="Fui eu ou foi o mercado?">
            <Indices indices={d.indices} variacaoCarteira={d.variacaoDia} />
          </Cartao>
        </div>
      </div>

      <p className="pb-6 text-center text-[0.7rem] text-apagado">
        Dados Yahoo Finance (com atraso de ~15 min) · atualizado às{" "}
        {new Date(d.atualizado).toLocaleTimeString("pt-PT")}
        {d.mercado?.aberto && " · a renovar a cada minuto"}
      </p>
    </div>
  );
}
