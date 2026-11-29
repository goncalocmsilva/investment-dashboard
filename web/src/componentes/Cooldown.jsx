import { useEffect, useState } from "react";
import { marcarExecutada, apagarDecisao } from "../api.js";
import { eur } from "../formatos.js";

/* A regra por cima de todas: 48h entre decidir e comprar.
 *
 * Mostrar o relogio a andar e o ponto. "O impulso e o inimigo, nao a
 * oportunidade perdida" — esta escrito no checklist dele, e agora esta
 * tambem no ecra, com o tempo que falta. */

export default function Cooldown({ decisao, horas, aoMudar }) {
  const [agora, setAgora] = useState(Date.now());

  useEffect(() => {
    const id = setInterval(() => setAgora(Date.now()), 60000);
    return () => clearInterval(id);
  }, []);

  if (!decisao) return null;

  const liberta = new Date(decisao.libertaEm).getTime();
  const restantesH = Math.max(0, (liberta - agora) / 3600000);
  const pode = restantesH <= 0;
  const decorrido = Math.min(100, ((horas - restantesH) / horas) * 100);

  const h = Math.floor(restantesH);
  const m = Math.round((restantesH - h) * 60);

  return (
    <div
      className={`rounded-2xl border px-5 py-4 ${
        pode ? "border-verde/40 bg-verde/5" : "border-azul/40 bg-azul/5"
      }`}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <div className="text-[0.72rem] uppercase tracking-wide text-apagado">
            Decisão em cooldown
          </div>
          <div className="mt-0.5 text-[1.15rem] font-semibold">
            {decisao.nome || decisao.ticker}{" "}
            <span className="text-apagado">({decisao.ticker})</span>
            {decisao.valor ? (
              <span className="ml-2 text-[0.88rem] font-normal text-apagado">
                {eur(decisao.valor)}
              </span>
            ) : null}
          </div>
        </div>

        <div className="text-right">
          {pode ? (
            <>
              <div className="text-[1.3rem] font-bold text-verde">
                As 48h passaram
              </div>
              <div className="text-[0.76rem] text-apagado">
                se a tese ainda se aguenta, podes avançar
              </div>
            </>
          ) : (
            <>
              <div className="tabular text-[1.5rem] font-bold leading-none text-azul">
                {h}h {String(m).padStart(2, "0")}m
              </div>
              <div className="text-[0.76rem] text-apagado">até poderes comprar</div>
            </>
          )}
        </div>
      </div>

      <div className="mt-3 h-1.5 overflow-hidden rounded bg-painel-alto">
        <div
          className={`h-full rounded transition-all ${pode ? "bg-verde" : "bg-azul"}`}
          style={{ width: `${decorrido}%` }}
        />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          onClick={() => marcarExecutada(decisao.id).then(aoMudar)}
          className="rounded-lg border border-verde/50 bg-verde/10 px-3 py-1.5 text-[0.8rem] font-medium text-verde transition hover:bg-verde/20"
        >
          Já comprei
        </button>
        <button
          onClick={() => apagarDecisao(decisao.id).then(aoMudar)}
          className="rounded-lg border border-borda-clara px-3 py-1.5 text-[0.8rem] text-apagado transition hover:border-vermelho/50 hover:text-vermelho"
        >
          Desisti
        </button>
        <span className="text-[0.74rem] text-apagado">
          Desistir também é uma resposta — fica registado na mesma.
        </span>
      </div>
    </div>
  );
}
