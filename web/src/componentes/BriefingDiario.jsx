import { useState } from "react";
import Logo from "./Logo.jsx";

/* O briefing da manha: o que aconteceu que mexe (ou nao) na tese.
 *
 * O cartao de baixo ("O que aconteceu") responde a "quanto mexeu e o que saiu
 * no Yahoo". Este responde a outra pergunta, que e a que importa a 25 anos:
 * aconteceu alguma coisa que mude o motivo pelo qual tenho isto?
 *
 * Duas decisoes de desenho que parecem pequenas e nao sao:
 *
 *   * O DIA SILENCIOSO TEM DE PARECER SILENCIOSO. Noventa por cento dos dias
 *     nao tem nada material. Se nesses dias o ecra se enchesse de caixas e
 *     titulos, ensinava que ha sempre algo a fazer — que e exactamente o
 *     ponto cego registado no portfolio.json. Sem nada material, isto e uma
 *     frase e o calendario. Mais nada.
 *
 *   * O NIVEL E A HIERARQUIA, NAO A DECORACAO. Nivel 1 muda a tese e tem
 *     moldura amarela; nivel 2 informa e e neutro; nivel 3 e contexto e vive
 *     numa linha no fim. Ler a cor ja diz se vale a pena parar.
 */

const NIVEIS = {
  1: {
    etiqueta: "muda a tese",
    classe: "border-amarelo/40 bg-amarelo/5",
    chip: "border-amarelo/50 bg-amarelo/10 text-amarelo",
  },
  2: {
    etiqueta: "informa a tese",
    classe: "border-borda bg-painel-alto/40",
    chip: "border-borda-clara bg-painel-alto text-apagado",
  },
};

const ENCAMINHAMENTO = {
  checklist: {
    texto: "passa pela checklist · 48 h de cooldown",
    classe: "border-azul/40 bg-azul/10 text-azul",
  },
  reler_tese: {
    texto: "vale reler a tese",
    classe: "border-amarelo/50 bg-amarelo/10 text-amarelo",
  },
};

function diaCurto(iso) {
  if (!iso) return "";
  try {
    return new Date(iso + "T12:00:00").toLocaleDateString("pt-PT", {
      day: "numeric",
      month: "short",
    });
  } catch {
    return iso;
  }
}

function Item({ it }) {
  const [fontesAbertas, setFontesAbertas] = useState(false);
  const n = NIVEIS[it.nivel] || NIVEIS[2];
  const enc = ENCAMINHAMENTO[it.encaminhamento];

  return (
    <li className={`rounded-xl border px-4 py-3.5 ${n.classe}`}>
      <div className="flex gap-3">
        <Logo ticker={it.ticker} tamanho={28} />

        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
            <span className="font-semibold leading-tight">
              {it.nome || it.ticker}
            </span>
            <span className="text-[0.72rem] text-apagado">{it.ticker}</span>
            <span
              className={`rounded border px-1.5 py-px text-[0.64rem] uppercase tracking-wide ${n.chip}`}
            >
              {n.etiqueta}
            </span>
            {it.classe === "watchlist" && (
              <span className="rounded border border-borda-clara bg-painel-alto px-1.5 py-px text-[0.64rem] uppercase tracking-wide text-apagado">
                candidato
              </span>
            )}
          </div>

          <p className="text-[0.88rem] leading-relaxed text-texto/90">
            {it.facto}
          </p>

          {it.porque_importa && (
            <p className="mt-1.5 text-[0.82rem] italic leading-relaxed text-apagado">
              {it.porque_importa}
            </p>
          )}

          {enc && (
            <div
              className={`mt-2 inline-block rounded border px-2 py-0.5 text-[0.7rem] ${enc.classe}`}
            >
              {enc.texto}
            </div>
          )}

          {it.fontes?.length > 0 && (
            <div className="mt-1.5">
              <button
                onClick={() => setFontesAbertas((v) => !v)}
                className="text-[0.7rem] text-apagado transition hover:text-azul"
              >
                {fontesAbertas ? "▾" : "▸"} {it.fontes.length}{" "}
                {it.fontes.length === 1 ? "fonte" : "fontes"}
              </button>
              {fontesAbertas && (
                <ul className="mt-1.5 space-y-1">
                  {it.fontes.map((f, i) => (
                    <li key={i} className="text-[0.74rem] leading-snug">
                      <a
                        href={f.url || "#"}
                        target="_blank"
                        rel="noreferrer"
                        className="text-apagado underline decoration-borda-clara underline-offset-2 transition hover:text-azul hover:decoration-azul"
                      >
                        {f.titulo || f.url}
                      </a>
                      {f.fonte && (
                        <span className="ml-1.5 text-apagado/70">
                          · {f.fonte}
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

function Calendario({ eventos }) {
  if (!eventos?.length) return null;
  const ordenados = [...eventos].sort((a, b) =>
    String(a.data).localeCompare(String(b.data))
  );
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {ordenados.map((e, i) => (
        <span
          key={i}
          title={e.confirmado ? "data confirmada" : "data estimada"}
          className="rounded-lg border border-borda bg-painel-alto/50 px-2.5 py-1 text-[0.74rem] text-apagado"
        >
          <span className="font-semibold text-texto/80">{e.ticker}</span>{" "}
          {e.evento} · {diaCurto(e.data)}
          {!e.confirmado && <span className="text-apagado/60"> ?</span>}
        </span>
      ))}
    </div>
  );
}

export default function BriefingDiario({ dados }) {
  const [descartadoAberto, setDescartadoAberto] = useState(false);

  if (!dados) {
    return (
      <div className="space-y-2 py-1" aria-busy="true">
        <div className="h-3 w-2/3 animate-pulse rounded bg-painel-alto" />
        <div className="h-3 w-1/3 animate-pulse rounded bg-painel-alto" />
      </div>
    );
  }

  // Sem briefing escrito: dizer porque, e nao fingir que o cartao de baixo
  // e a mesma coisa.
  if (dados.fonte !== "claude" || !dados.briefing) {
    return (
      <p className="text-[0.86rem] leading-relaxed text-apagado">
        {dados.porque ||
          "Ainda não há briefing escrito para hoje."}{" "}
        <span className="text-apagado/70">
          Corre a tarefa agendada, ou pede o briefing na conversa.
        </span>
      </p>
    );
  }

  const b = dados.briefing;
  const materiais = (b.itens || []).filter((i) => i.nivel === 1 || i.nivel === 2);
  const contextoItens = (b.itens || []).filter((i) => i.nivel === 3);

  return (
    <div>
      {dados.atrasado && (
        <div className="mb-3 rounded-lg border border-amarelo/30 bg-amarelo/5 px-3 py-2 text-[0.76rem] text-amarelo/90">
          Este briefing é de {diaCurto(dados.dia)} — hoje ainda não foi escrito.
        </div>
      )}

      <p className="text-[0.95rem] leading-relaxed text-texto/90">{b.resumo}</p>

      {materiais.length > 0 && (
        <ul className="mt-3.5 space-y-2.5">
          {materiais
            .slice()
            .sort((a, c) => (a.nivel || 9) - (c.nivel || 9))
            .map((it, i) => (
              <Item key={`${it.ticker}-${i}`} it={it} />
            ))}
        </ul>
      )}

      <Calendario eventos={b.calendario} />

      {(b.contexto || contextoItens.length > 0) && (
        <p className="mt-3 border-t border-borda/60 pt-3 text-[0.8rem] leading-relaxed text-apagado">
          {b.contexto}
          {contextoItens.map((i) => ` ${i.facto}`).join("")}
        </p>
      )}

      {b.descartado?.length > 0 && (
        <div className="mt-2.5">
          <button
            onClick={() => setDescartadoAberto((v) => !v)}
            className="text-[0.72rem] text-apagado/80 transition hover:text-azul"
            title="O que foi visto e deliberadamente deixado de fora: price targets, fluxos de fundos, listas de acções."
          >
            {descartadoAberto ? "▾" : "▸"} visto e deixado de fora (
            {b.descartado.length})
          </button>
          {descartadoAberto && (
            <ul className="mt-1.5 space-y-0.5">
              {b.descartado.map((x, i) => (
                <li key={i} className="text-[0.74rem] text-apagado/70">
                  · {x}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {b.cobertura?.falhas?.length > 0 && (
        <p className="mt-2 text-[0.72rem] text-amarelo/70">
          Não consegui confirmar nada sobre:{" "}
          {b.cobertura.falhas.join("; ")}.
        </p>
      )}
    </div>
  );
}
