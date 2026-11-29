import { useMemo, useRef, useState } from "react";
import { eur } from "../formatos.js";

/** Grafico de area com tooltip no hover. SVG puro, sem bibliotecas.
 *
 *  Os pontos sao plotados por posicao, nao por data: o historico tem lacunas
 *  (dias em que o dashboard nao foi aberto) e um eixo temporal real deixaria
 *  buracos que nao significam nada.
 */
export default function Area({
  pontos = [],
  cor = "#4f8cff",
  altura = 170,
  descricao,
}) {
  const ref = useRef(null);
  const [activo, setActivo] = useState(null);
  const L = 1000; // unidades do viewBox; o SVG escala para a largura do pai

  const g = useMemo(() => {
    const vals = pontos.map((p) => p.valor);
    if (vals.length < 2) return null;
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const folga = (max - min) * 0.15 || Math.max(1, max * 0.01);
    const lo = min - folga;
    const hi = max + folga;
    const x = (i) => (i / (vals.length - 1)) * L;
    const y = (v) => altura - ((v - lo) / (hi - lo)) * altura;

    // curva suave (Catmull-Rom convertido para cubicas de Bezier)
    let d = `M ${x(0)} ${y(vals[0])}`;
    for (let i = 0; i < vals.length - 1; i++) {
      const x0 = x(Math.max(0, i - 1)),
        y0 = y(vals[Math.max(0, i - 1)]);
      const x1 = x(i),
        y1 = y(vals[i]);
      const x2 = x(i + 1),
        y2 = y(vals[i + 1]);
      const x3 = x(Math.min(vals.length - 1, i + 2)),
        y3 = y(vals[Math.min(vals.length - 1, i + 2)]);
      d +=
        ` C ${x1 + (x2 - x0) / 6} ${y1 + (y2 - y0) / 6},` +
        ` ${x2 - (x3 - x1) / 6} ${y2 - (y3 - y1) / 6}, ${x2} ${y2}`;
    }
    return { d, x, y, vals };
  }, [pontos, altura]);

  if (!g) {
    return (
      <div
        style={{ height: altura }}
        className="flex items-center justify-center text-xs text-apagado"
      >
        Sem histórico suficiente para traçar a linha.
      </div>
    );
  }

  const area = `${g.d} L ${L} ${altura} L 0 ${altura} Z`;
  const id = `grad-${cor.replace("#", "")}`;
  const primeiro = pontos[0];
  const ultimo = pontos[pontos.length - 1];
  const alt =
    descricao ||
    `Evolução do valor da carteira em ${pontos.length} registos, ` +
      `de ${eur(primeiro.valor)} em ${primeiro.data} ` +
      `a ${eur(ultimo.valor)} em ${ultimo.data}. ` +
      `Mínimo ${eur(Math.min(...g.vals))}, máximo ${eur(Math.max(...g.vals))}.`;

  function mover(e) {
    const caixa = ref.current?.getBoundingClientRect();
    if (!caixa) return;
    const frac = (e.clientX - caixa.left) / caixa.width;
    const i = Math.round(frac * (pontos.length - 1));
    setActivo(Math.min(pontos.length - 1, Math.max(0, i)));
  }

  const p = activo === null ? null : pontos[activo];

  return (
    <div ref={ref} className="relative" style={{ height: altura }}>
      <svg
        viewBox={`0 0 ${L} ${altura}`}
        preserveAspectRatio="none"
        className="h-full w-full overflow-visible"
        role="img"
        aria-label={alt}
        onMouseMove={mover}
        onMouseLeave={() => setActivo(null)}
      >
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={cor} stopOpacity="0.28" />
            <stop offset="100%" stopColor={cor} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={area} fill={`url(#${id})`} />
        <path
          d={g.d}
          fill="none"
          stroke={cor}
          strokeWidth="2.5"
          vectorEffect="non-scaling-stroke"
          strokeLinecap="round"
        />
        {activo !== null && (
          <>
            <line
              x1={g.x(activo)}
              x2={g.x(activo)}
              y1="0"
              y2={altura}
              stroke="#2a3240"
              strokeWidth="1"
              vectorEffect="non-scaling-stroke"
            />
            <circle
              cx={g.x(activo)}
              cy={g.y(g.vals[activo])}
              r="4"
              fill={cor}
              stroke="#0b0e13"
              strokeWidth="2"
            />
          </>
        )}
      </svg>
      {p && (
        <div
          className="pointer-events-none absolute -top-1 z-10 -translate-x-1/2 rounded-lg border border-borda-clara bg-painel-alto px-2.5 py-1.5 text-center shadow-lg"
          style={{
            left: `${(activo / (pontos.length - 1)) * 100}%`,
          }}
        >
          <div className="tabular text-sm font-semibold">{eur(p.valor)}</div>
          <div className="text-[0.68rem] text-apagado">{p.data}</div>
        </div>
      )}
    </div>
  );
}
