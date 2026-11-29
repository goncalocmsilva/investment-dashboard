import { useState } from "react";

/** Logo da empresa pelo dominio; se falhar, monograma com as iniciais. */
export default function Logo({ dominio, ticker, tamanho = 34 }) {
  const [falhou, setFalhou] = useState(false);
  const lado = { width: tamanho, height: tamanho };
  const iniciais = (ticker || "?").split(".")[0].slice(0, 2).toUpperCase();

  if (!dominio || falhou) {
    return (
      <div
        style={lado}
        className="flex shrink-0 items-center justify-center rounded-lg border border-borda-clara bg-painel-alto text-[0.68rem] font-bold text-apagado"
      >
        {iniciais}
      </div>
    );
  }
  return (
    <img
      /* mesmo servico que as paginas Streamlit ja usam e que funciona para
         todos os tickers da carteira — incluindo o ETF IXUA.DE */
      src={`https://www.google.com/s2/favicons?domain=${dominio}&sz=128`}
      alt=""
      style={lado}
      loading="lazy"
      onError={() => setFalhou(true)}
      className="shrink-0 rounded-lg bg-white object-contain p-0.5"
    />
  );
}
