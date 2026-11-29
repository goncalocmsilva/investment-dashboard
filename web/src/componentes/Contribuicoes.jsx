import Logo from "./Logo.jsx";
import { eur, eurSinal, pct, sinalCor } from "../formatos.js";

/* De onde vem a diferenca face ao indice, posicao a posicao.
 *
 * A barra mede EUROS, nao percentagem: 20% de ganho em 38 € conta menos do
 * que 5% em 278 €. A pergunta aqui e "que escolhas me custaram dinheiro",
 * e isso mede-se em dinheiro.
 *
 * Verde = essa escolha rendeu mais do que o indice teria rendido com o mesmo
 * dinheiro nas mesmas datas. Vermelho = menos. O lado da barra repete a
 * informacao da cor, para nao depender so dela. */

export default function Contribuicoes({ posicoes = [] }) {
  const max = Math.max(...posicoes.map((p) => Math.abs(p.contribuicao)), 0.01);

  return (
    <ul className="divide-y divide-borda/50">
      {posicoes.map((p) => {
        const pos = p.contribuicao >= 0;
        const largura = (Math.abs(p.contribuicao) / max) * 50;
        return (
          <li key={p.ticker} className="flex items-center gap-3 py-2.5">
            <Logo dominio={p.dominio} ticker={p.ticker} tamanho={28} />

            <div className="min-w-0 flex-1">
              <div className="flex items-baseline gap-2">
                <span className="truncate text-[0.86rem] font-medium leading-tight">
                  {p.nome}
                </span>
                {p.vendida && (
                  <span className="shrink-0 rounded border border-borda-clara bg-painel-alto px-1.5 py-px text-[0.6rem] uppercase tracking-wide text-apagado">
                    vendida
                  </span>
                )}
              </div>
              <div className="text-[0.7rem] text-apagado">
                {eur(p.investido)} investidos ·{" "}
                <span className={sinalCor(p.retReal)}>
                  {pct(p.retReal, 1)}
                </span>{" "}
                contra{" "}
                <span className={sinalCor(p.retIndice)}>
                  {pct(p.retIndice, 1)}
                </span>{" "}
                do índice
              </div>
            </div>

            <div className="relative hidden h-2 w-[26%] shrink-0 sm:block">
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

            <div
              className={`tabular w-[5.2rem] shrink-0 text-right text-[0.88rem] font-semibold ${sinalCor(
                p.contribuicao
              )}`}
            >
              {eurSinal(p.contribuicao)}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
