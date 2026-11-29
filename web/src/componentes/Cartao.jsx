export default function Cartao({ titulo, acao, children, className = "", corpoClassName = "" }) {
  return (
    <section
      className={`rounded-2xl border border-borda bg-painel ${className}`}
    >
      {(titulo || acao) && (
        <header className="flex items-baseline justify-between gap-3 border-b border-borda/70 px-5 py-3.5">
          <h2 className="text-[0.95rem] font-semibold tracking-tight text-texto">
            {titulo}
          </h2>
          {acao && <div className="text-xs text-apagado">{acao}</div>}
        </header>
      )}
      <div className={`px-5 py-4 ${corpoClassName}`}>{children}</div>
    </section>
  );
}
