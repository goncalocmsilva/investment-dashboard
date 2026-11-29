import Logo from "./Logo.jsx";
import { eurSinal, pct, sinalCor } from "../formatos.js";

/** Quem mexeu a carteira no ultimo dia.
 *
 *  A barra mede o IMPACTO EM EUROS, nao a percentagem: 2,7% na PEP (61 €)
 *  conta menos do que 2,1% na Meta (278 €). E o impacto que explica a
 *  variacao da carteira. A percentagem fica ao lado, em texto.
 */
export default function Movers({ movers = [] }) {
  const maxAbs = Math.max(...movers.map((m) => Math.abs(m.impacto)), 0.01);

  return (
    <ul className="divide-y divide-borda/60">
      {movers.map((m) => {
        const pos = m.impacto >= 0;
        const largura = (Math.abs(m.impacto) / maxAbs) * 50; // % da metade
        return (
          <li key={m.ticker} className="flex items-center gap-3 py-2.5">
            <Logo dominio={m.dominio} ticker={m.ticker} tamanho={30} />

            <div className="min-w-0 flex-1">
              <div className="truncate text-[0.88rem] font-medium leading-tight">
                {m.nome}
              </div>
              <div className="text-[0.72rem] text-apagado">{m.ticker}</div>
            </div>

            {/* barra divergente a partir do centro */}
            <div className="relative hidden h-2 w-[34%] shrink-0 sm:block">
              {/* o eixo zero, visivel de proposito: e o referencial */}
              <div className="absolute -inset-y-0.5 left-1/2 w-px bg-apagado/50" />
              <div
                className="absolute inset-y-0 rounded-sm"
                style={{
                  width: `${largura}%`,
                  [pos ? "left" : "right"]: "50%",
                  background: pos ? "#22c55e" : "#ef4444",
                }}
              />
            </div>

            <div className="w-[5.6rem] shrink-0 text-right">
              <div className={`tabular text-[0.88rem] font-semibold ${sinalCor(m.impacto)}`}>
                {eurSinal(m.impacto)}
              </div>
              <div className="tabular text-[0.72rem] text-apagado">
                {pct(m.variacao, 1)}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
