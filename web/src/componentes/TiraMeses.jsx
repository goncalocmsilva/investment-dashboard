import { eur } from "../formatos.js";

/* Doze meses numa tira fina, para escolher o mes e ver a forma do ano de
   relance. O calendario em baixo e que mostra os dias. */
export default function TiraMeses({ meses = [], indice, aoMudar }) {
  const max = Math.max(...meses.map((m) => m.liquido), 0.01);

  return (
    <div
      className="grid grid-cols-6 gap-1.5 lg:grid-cols-12"
      role="group"
      aria-label="Escolher o mês"
    >
      {meses.map((m, i) => {
        const vazio = m.liquido <= 0.005;
        const activo = i === indice;
        return (
          <button
            key={m.mes}
            onClick={() => aoMudar(i)}
            aria-current={activo ? "true" : undefined}
            className={`rounded-lg border px-1.5 py-1.5 text-left transition ${
              activo
                ? "border-azul bg-azul/10"
                : "border-borda bg-painel hover:border-borda-clara"
            }`}
          >
            <div className="text-[0.62rem] uppercase text-apagado">
              {m.rotulo}
            </div>
            <div
              className={`tabular text-[0.76rem] font-semibold ${
                vazio ? "text-apagado/45" : "text-verde"
              }`}
            >
              {vazio ? "—" : eur(m.liquido)}
            </div>
            <div className="mt-1 h-0.5 overflow-hidden rounded bg-painel-alto">
              <div
                className="h-full rounded bg-verde"
                style={{ width: `${(m.liquido / max) * 100}%` }}
              />
            </div>
          </button>
        );
      })}
    </div>
  );
}
