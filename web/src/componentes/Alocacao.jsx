import { useState } from "react";
import { eur } from "../formatos.js";

// Okabe-Ito: a mesma paleta do ui.py, verificada com check_palette.py para
// continuar legivel com daltonismo (a anterior falhava em deuteranopia).
export const PALETA = [
  "#56B4E9", "#E69F00", "#009E73", "#F0E442", "#0072B2",
  "#D55E00", "#CC79A7", "#BBBBBB", "#8FD6FF",
];

const VISTAS = [
  { id: "setor", nome: "Setor" },
  { id: "pais", nome: "Geografia" },
  { id: "moeda", nome: "Moeda" },
];

/* Barra empilhada em vez de donut: comparar comprimentos e mais facil para o
   olho do que comparar angulos, e a legenda ao lado leva o numero exacto. */
export default function Alocacao({ alocacao }) {
  const [vista, setVista] = useState("setor");
  const linhas = alocacao?.[vista] || [];
  const total = linhas.reduce((s, l) => s + l.valor, 0) || 1;

  return (
    <div>
      <div className="mb-4 flex gap-1">
        {VISTAS.map((v) => (
          <button
            key={v.id}
            onClick={() => setVista(v.id)}
            className={`rounded-lg px-3 py-1.5 text-[0.78rem] transition ${
              vista === v.id
                ? "bg-azul/15 font-semibold text-azul"
                : "text-apagado hover:bg-painel-alto hover:text-texto"
            }`}
          >
            {v.nome}
          </button>
        ))}
      </div>

      <div
        className="flex h-3.5 w-full overflow-hidden rounded-md"
        role="img"
        aria-label={`Repartição por ${vista}: ${linhas
          .map((l) => `${l.nome} ${l.peso.toFixed(1)}%`)
          .join(", ")}.`}
      >
        {linhas.map((l, i) => (
          <div
            key={l.nome}
            style={{
              width: `${(l.valor / total) * 100}%`,
              background: PALETA[i % PALETA.length],
            }}
            title={`${l.nome} · ${l.peso.toFixed(1)} %`}
          />
        ))}
      </div>

      <ul className="mt-3">
        {linhas.map((l, i) => (
          <li
            key={l.nome}
            className="flex items-center gap-2.5 border-b border-borda/50 py-1.5 text-[0.82rem] last:border-0"
          >
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-sm"
              style={{ background: PALETA[i % PALETA.length] }}
            />
            <span className="min-w-0 flex-1 truncate text-texto/85">{l.nome}</span>
            <span className="tabular shrink-0 text-apagado">{eur(l.valor)}</span>
            <span className="tabular w-12 shrink-0 text-right font-semibold">
              {l.peso.toFixed(1)} %
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
