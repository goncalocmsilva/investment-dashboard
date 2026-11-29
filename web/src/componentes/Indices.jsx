import { pct, sinalCor } from "../formatos.js";

/** Contexto: a minha queda foi minha ou foi o mercado todo? */
export default function Indices({ indices = [], variacaoCarteira }) {
  const linhas = [
    { nome: "A minha carteira", regiao: "", variacao: variacaoCarteira, eu: true },
    ...indices,
  ];
  const maxAbs = Math.max(
    ...linhas.map((l) => Math.abs(l.variacao ?? 0)),
    0.005
  );

  return (
    <ul className="space-y-2.5">
      {linhas.map((l) => {
        const pos = (l.variacao ?? 0) >= 0;
        const largura = (Math.abs(l.variacao ?? 0) / maxAbs) * 50;
        return (
          <li key={l.nome} className="flex items-center gap-3">
            <div className="w-[7.5rem] shrink-0">
              <div
                className={`truncate text-[0.82rem] leading-tight ${
                  l.eu ? "font-semibold text-texto" : "text-texto/80"
                }`}
              >
                {l.nome}
              </div>
              {l.regiao && (
                <div className="text-[0.68rem] text-apagado">{l.regiao}</div>
              )}
            </div>
            <div className="relative h-2 flex-1">
              <div className="absolute -inset-y-0.5 left-1/2 w-px bg-apagado/50" />
              <div
                className="absolute inset-y-0 rounded-sm"
                style={{
                  width: `${largura}%`,
                  [pos ? "left" : "right"]: "50%",
                  background: pos ? "#22c55e" : "#ef4444",
                  opacity: l.eu ? 1 : 0.55,
                }}
              />
            </div>
            <div
              className={`tabular w-[4.4rem] shrink-0 text-right text-[0.82rem] font-semibold ${sinalCor(
                l.variacao
              )}`}
            >
              {pct(l.variacao)}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
