import { useState } from "react";
import Logo from "./Logo.jsx";
import { pct, eurSinal, sinalCor } from "../formatos.js";

/* O dia empresa a empresa, e so depois o quadro geral.
 *
 * A etiqueta de causa e a parte que importa: distingue "a accao mexeu por
 * causa DISTO" de "a accao mexeu e ninguem sabe porque". A segunda e a
 * situacao normal, e esconde-la seria dar a ilusao de que ha sempre uma
 * explicacao. */

const CAUSAS = {
  noticia: { texto: "notícia", classe: "border-azul/40 bg-azul/10 text-azul" },
  mercado: {
    texto: "seguiu o mercado",
    classe: "border-borda-clara bg-painel-alto text-apagado",
  },
  sem_noticia: {
    texto: "sem notícia que explique",
    classe: "border-borda-clara bg-painel-alto text-apagado",
  },
};

function Empresa({ e }) {
  const [abertas, setAbertas] = useState(false);
  const causa = CAUSAS[e.causa] || CAUSAS.sem_noticia;

  return (
    <li className="flex gap-3 border-b border-borda/50 py-3.5 last:border-0">
      <Logo dominio={e.dominio} ticker={e.ticker} tamanho={30} />

      <div className="min-w-0 flex-1">
        <div className="mb-1 flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
          <span className="font-semibold leading-tight">{e.nome}</span>
          <span
            className={`tabular text-[0.82rem] font-semibold ${sinalCor(
              e.variacao
            )}`}
          >
            {pct(e.variacao, 1)}
          </span>
          {e.impacto != null && (
            <span className="tabular text-[0.72rem] text-apagado">
              {eurSinal(e.impacto)} na carteira
            </span>
          )}
          <span
            className={`rounded border px-1.5 py-px text-[0.64rem] uppercase tracking-wide ${causa.classe}`}
          >
            {causa.texto}
          </span>
        </div>

        <p className="text-[0.88rem] leading-relaxed text-texto/85">{e.nota}</p>

        {e.fontes?.length > 0 && (
          <div className="mt-1.5">
            <button
              onClick={() => setAbertas((v) => !v)}
              className="text-[0.7rem] text-apagado transition hover:text-azul"
            >
              {abertas ? "▾" : "▸"} {e.fontes.length}{" "}
              {e.fontes.length === 1 ? "fonte" : "fontes"}
            </button>
            {abertas && (
              <ul className="mt-1.5 space-y-1">
                {e.fontes.map((f, i) => (
                  <li key={i} className="text-[0.74rem] leading-snug">
                    <a
                      href={f.link || "#"}
                      target="_blank"
                      rel="noreferrer"
                      className="text-apagado underline decoration-borda-clara underline-offset-2 transition hover:text-azul hover:decoration-azul"
                    >
                      {f.titulo}
                    </a>
                    {f.fonte && (
                      <span className="ml-1.5 text-apagado/70">· {f.fonte}</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </li>
  );
}

export default function Briefing({ briefing }) {
  const { empresas, geral, atencao, modelo } = briefing || {};

  if (!empresas) {
    return (
      <div className="space-y-3 py-1" aria-live="polite" aria-busy="true">
        <span className="sr-only">A escrever o resumo do dia…</span>
        {[0, 1, 2].map((i) => (
          <div key={i} className="flex gap-3">
            <div className="h-7 w-7 shrink-0 animate-pulse rounded-lg bg-painel-alto" />
            <div className="flex-1 space-y-2">
              <div className="h-3 w-1/3 animate-pulse rounded bg-painel-alto" />
              <div className="h-3 w-full animate-pulse rounded bg-painel-alto" />
            </div>
          </div>
        ))}
        <p className="pt-1 text-[0.74rem] text-apagado">A escrever o resumo…</p>
      </div>
    );
  }

  return (
    <div>
      <ul>
        {empresas.map((e) => (
          <Empresa key={e.ticker} e={e} />
        ))}
      </ul>

      {geral && (
        <section className="mt-4 rounded-xl border border-borda bg-painel-alto/50 px-4 py-3">
          <h3 className="mb-1.5 text-[0.72rem] uppercase tracking-wide text-apagado">
            No geral
          </h3>
          <p className="text-[0.88rem] leading-relaxed text-texto/85">{geral}</p>
        </section>
      )}

      {atencao && (
        <section className="mt-3 rounded-xl border border-amarelo/30 bg-amarelo/5 px-4 py-3">
          <h3 className="mb-1.5 text-[0.72rem] uppercase tracking-wide text-amarelo">
            A ter atenção
          </h3>
          <p className="text-[0.88rem] leading-relaxed text-texto/85">
            {atencao}
          </p>
        </section>
      )}

      {!modelo && (
        <p className="mt-3 text-[0.72rem] text-amarelo/80">
          Escrito sem o modelo (sem chave ou quota esgotada) — só a partir dos
          números e dos títulos.
        </p>
      )}
    </div>
  );
}
