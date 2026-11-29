import { useEffect, useState } from "react";
import { getAdvisor } from "../api.js";
import { eur } from "../formatos.js";
import Cartao from "../componentes/Cartao.jsx";
import Checklist from "../componentes/Checklist.jsx";
import Cooldown from "../componentes/Cooldown.jsx";
import Conversa from "../componentes/Conversa.jsx";
import Logo from "../componentes/Logo.jsx";

const ICONES = { alerta: "●", aviso: "●", info: "●", ok: "●" };

const VEREDICTOS = {
  sim: { texto: "passou as 5", classe: "border-verde/40 bg-verde/10 text-verde" },
  nao: { texto: "não passou", classe: "border-vermelho/40 bg-vermelho/10 text-vermelho" },
  incompleto: {
    texto: "incompleta",
    classe: "border-borda-clara bg-painel-alto text-apagado",
  },
};

const dataCurta = (iso) =>
  new Date(iso).toLocaleDateString("pt-PT", {
    day: "2-digit",
    month: "short",
    year: "2-digit",
  });

function Decisao({ d, perguntas }) {
  const [aberta, setAberta] = useState(false);
  const v = VEREDICTOS[d.veredicto] || VEREDICTOS.incompleto;

  return (
    <li className="border-b border-borda/50 py-2.5 last:border-0">
      <button
        onClick={() => setAberta((x) => !x)}
        className="flex w-full items-center gap-2.5 text-left"
      >
        <span className="tabular w-[4.4rem] shrink-0 text-[0.72rem] text-apagado">
          {dataCurta(d.ts)}
        </span>
        <span className="min-w-0 flex-1 truncate text-[0.86rem] font-medium">
          {d.nome || d.ticker}{" "}
          <span className="font-normal text-apagado">{d.ticker}</span>
        </span>
        {d.valor ? (
          <span className="tabular shrink-0 text-[0.78rem] text-apagado">
            {eur(d.valor)}
          </span>
        ) : null}
        <span
          className={`shrink-0 rounded border px-1.5 py-px text-[0.64rem] uppercase tracking-wide ${v.classe}`}
        >
          {v.texto}
        </span>
        {d.executada && (
          <span className="shrink-0 rounded border border-borda-clara bg-painel-alto px-1.5 py-px text-[0.64rem] uppercase text-apagado">
            comprada
          </span>
        )}
        <span className="shrink-0 text-[0.7rem] text-apagado">
          {aberta ? "▾" : "▸"}
        </span>
      </button>

      {aberta && (
        <ul className="mt-2.5 space-y-2 pl-[4.4rem]">
          {perguntas.map((p) => {
            const r = d.respostas?.[p.id] || {};
            return (
              <li key={p.id} className="text-[0.8rem] leading-relaxed">
                <span
                  className={`mr-1.5 font-bold ${
                    r.passa ? "text-verde" : "text-vermelho"
                  }`}
                >
                  {r.passa ? "✓" : "✗"}
                </span>
                <span className="font-medium">{p.titulo}</span>
                <span className="text-apagado"> — {r.texto || "(sem resposta)"}</span>
              </li>
            );
          })}
          {d.nota && (
            <li className="text-[0.78rem] italic text-apagado">{d.nota}</li>
          )}
        </ul>
      )}
    </li>
  );
}

export default function Advisor() {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);

  async function carregar() {
    try {
      setD(await getAdvisor());
    } catch (e) {
      setErro(e.message);
    }
  }

  useEffect(() => {
    carregar();
  }, []);

  if (erro) {
    return (
      <div className="rounded-2xl border border-vermelho/40 bg-vermelho/5 p-6">
        <div className="font-semibold text-vermelho">Não consegui carregar</div>
        <p className="mt-2 text-sm text-apagado">{erro}</p>
      </div>
    );
  }

  if (!d) {
    return (
      <div className="space-y-4">
        <div className="h-28 animate-pulse rounded-2xl border border-borda bg-painel" />
        <div className="h-96 animate-pulse rounded-2xl border border-borda bg-painel" />
      </div>
    );
  }

  const anteriores = d.decisoes.filter((x) => x.id !== d.decisaoActiva?.id);

  return (
    <div className="aparecer space-y-4">
      <div>
        <h1 className="text-[1.6rem] font-semibold leading-none tracking-tight">
          Advisor
        </h1>
        <p className="mt-1.5 text-sm text-apagado">
          As tuas regras aplicadas à carteira de hoje — e a defesa contra o
          impulso, no caminho da decisão
        </p>
      </div>

      {/* --------------------------------------------- avisos (sem IA, rápidos) */}
      {d.avisos.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {d.avisos.map((a, i) => (
            <div
              key={i}
              className="rounded-xl border border-borda bg-painel px-4 py-3"
              style={{ borderLeft: `3px solid ${a.cor}` }}
            >
              <div className="mb-1 flex items-baseline gap-2">
                <span style={{ color: a.cor }} className="text-[0.7rem]">
                  {ICONES[a.nivel]}
                </span>
                <span className="font-semibold">{a.titulo}</span>
              </div>
              <p className="text-[0.85rem] leading-relaxed text-texto/85">
                {a.texto}
              </p>
              {a.regra && (
                <p className="mt-1.5 text-[0.75rem] italic text-apagado">
                  ↳ {a.regra}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {/* ------------------------------------------------- cooldown a decorrer */}
      {d.decisaoActiva && (
        <Cooldown
          decisao={d.decisaoActiva}
          horas={d.cooldownHoras}
          aoMudar={carregar}
        />
      )}

      {/* ------------------------------------------------ a peça principal */}
      <Cartao
        titulo="Checklist pré-compra"
        acao="as cinco perguntas · nenhuma se salta"
      >
        <Checklist
          perguntas={d.perguntas}
          posicoes={d.posicoes}
          cash={d.cash}
          aoGravar={carregar}
        />
      </Cartao>

      {/* ------------------------------------------------------- histórico */}
      {anteriores.length > 0 && (
        <Cartao
          titulo="Decisões anteriores"
          acao="clica para ler o que escreveste na altura"
        >
          <ul>
            {anteriores.map((x) => (
              <Decisao key={x.id} d={x} perguntas={d.perguntas} />
            ))}
          </ul>
        </Cartao>
      )}

      {/* ------------------------------------------------------------ chat */}
      <Cartao titulo="Conversa" acao="para pensar em voz alta">
        <Conversa mensagens={d.mensagens} aoMudar={carregar} />
      </Cartao>

      <p className="pb-6 text-center text-[0.7rem] text-apagado">
        Os avisos no topo não usam IA — são verificações directas contra o teu
        one-pager, instantâneas e sem gastar quota.
      </p>
    </div>
  );
}
