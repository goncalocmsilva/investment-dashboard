import { useEffect, useState } from "react";
import { getBenchmark } from "../api.js";
import { eur, eurSinal, pct, sinalCor } from "../formatos.js";
import Cartao from "../componentes/Cartao.jsx";
import Contribuicoes from "../componentes/Contribuicoes.jsx";

function Kpi({ etiqueta, valor, nota, cor = "text-texto" }) {
  return (
    <div className="rounded-xl border border-borda bg-painel px-4 py-3">
      <div className="text-[0.72rem] uppercase tracking-wide text-apagado">
        {etiqueta}
      </div>
      <div className={`tabular mt-1 text-[1.3rem] font-semibold leading-none ${cor}`}>
        {valor}
      </div>
      {nota && <div className="mt-1 text-[0.72rem] text-apagado">{nota}</div>}
    </div>
  );
}

export default function Benchmark() {
  const [etf, setEtf] = useState("SXR8.DE");
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);
  const [aCarregar, setACarregar] = useState(true);

  useEffect(() => {
    let vivo = true;
    setACarregar(true);
    setErro(null);
    getBenchmark(etf)
      .then((r) => vivo && setD(r))
      .catch((e) => vivo && setErro(e.message))
      .finally(() => vivo && setACarregar(false));
    return () => {
      vivo = false;
    };
  }, [etf]);

  if (erro) {
    return (
      <div className="rounded-2xl border border-vermelho/40 bg-vermelho/5 p-6">
        <div className="font-semibold text-vermelho">
          Não consegui fazer a comparação
        </div>
        <p className="mt-2 text-sm text-apagado">{erro}</p>
      </div>
    );
  }

  if (!d) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-2xl border border-borda bg-painel" />
        <div className="h-64 animate-pulse rounded-2xl border border-borda bg-painel" />
        <p className="text-center text-[0.75rem] text-apagado">
          A simular os teus depósitos no índice, data a data…
        </p>
      </div>
    );
  }

  const aFrente = d.diferenca >= 0;
  const anos = d.anos;
  const fiavel = anos >= 5;

  return (
    <div className="aparecer space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.6rem] font-semibold leading-none tracking-tight">
            Benchmark
          </h1>
          <p className="mt-1.5 text-sm text-apagado">
            Se cada euro que depositaste tivesse ido para um índice, nas mesmas
            datas
          </p>
        </div>
        <select
          value={etf}
          onChange={(e) => setEtf(e.target.value)}
          disabled={aCarregar}
          className="rounded-lg border border-borda-clara bg-painel px-3 py-2 text-[0.82rem] text-texto outline-none transition focus:border-azul disabled:opacity-50"
        >
          {d.opcoes.map((o) => (
            <option key={o.ticker} value={o.ticker}>
              {o.nome}
            </option>
          ))}
        </select>
      </div>

      {/* ----------------------------------------------- o número principal */}
      <section className="rounded-2xl border border-borda bg-painel px-6 py-5">
        <div className="flex flex-wrap items-end gap-8">
          <div>
            <div className="text-[0.75rem] uppercase tracking-wide text-apagado">
              A tua carteira
            </div>
            <div className="tabular mt-1 text-[2.1rem] font-bold leading-none">
              {eur(d.valorCarteira)}
            </div>
            <div className={`tabular mt-1.5 text-[0.86rem] ${sinalCor(d.retCarteira)}`}>
              {pct(d.retCarteira)}
            </div>
          </div>

          <div className="pb-1 text-[1.4rem] text-apagado">vs</div>

          <div>
            <div className="text-[0.75rem] uppercase tracking-wide text-apagado">
              {d.etf} ({d.etf.split(".")[0]})
            </div>
            <div className="tabular mt-1 text-[2.1rem] font-bold leading-none text-apagado">
              {eur(d.valorIndice)}
            </div>
            <div className={`tabular mt-1.5 text-[0.86rem] ${sinalCor(d.retIndice)}`}>
              {pct(d.retIndice)}
            </div>
          </div>

          <div className="ml-auto text-right">
            <div className="text-[0.75rem] uppercase tracking-wide text-apagado">
              Diferença
            </div>
            <div
              className={`tabular mt-1 text-[2.1rem] font-bold leading-none ${
                aFrente ? "text-verde" : "text-vermelho"
              }`}
            >
              {eurSinal(d.diferenca)}
            </div>
            <div className="mt-1.5 text-[0.78rem] text-apagado">
              {aFrente ? "à frente do índice" : "atrás do índice"}
            </div>
          </div>
        </div>

        <p className="mt-4 border-t border-borda pt-3 text-[0.8rem] text-apagado">
          {eur(d.investido)} depositados desde{" "}
          {new Date(d.desde + "T12:00:00").toLocaleDateString("pt-PT", {
            month: "long",
            year: "numeric",
          })}
          , em {d.fluxos.length} movimentos. O valor da carteira inclui os{" "}
          {eur(d.cash)} que ainda estão por aplicar.
        </p>
      </section>

      {/* ------------------------------------------------------ fiabilidade */}
      {!fiavel && (
        <div className="rounded-xl border border-amarelo/30 bg-amarelo/5 px-4 py-3 text-[0.85rem] leading-relaxed text-texto/85">
          <span className="font-semibold text-amarelo">
            {anos < 1
              ? `${d.dias} dias de histórico.`
              : `${anos.toFixed(1)} anos de histórico.`}
          </span>{" "}
          Isto ainda não mede as tuas decisões — mede o que o mercado fez neste
          intervalo. Um único depósito de dezembro domina os fluxos, e uma
          estratégia de dividend growth joga-se a vinte anos. O número é real e
          vale a pena ver; o que não vale é mudar de rumo por causa dele.
          A comparação começa a dizer alguma coisa por volta dos cinco anos.
        </div>
      )}

      {/* ----------------------------------------------------- decomposição */}
      <Cartao
        titulo="De onde vem a diferença"
        acao="cada posição contra o mesmo dinheiro no índice"
      >
        <Contribuicoes posicoes={d.posicoes} />

        <div className="mt-3 space-y-1 border-t border-borda pt-3 text-[0.8rem]">
          <div className="flex justify-between">
            <span className="text-apagado">Soma das posições</span>
            <span className={`tabular font-medium ${sinalCor(d.somaPosicoes)}`}>
              {eurSinal(d.somaPosicoes)}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-apagado">
              Não explicado (dinheiro parado, dividendos, taxas)
            </span>
            <span className="tabular text-apagado">
              {eurSinal(d.naoExplicado)}
            </span>
          </div>
          <div className="flex justify-between border-t border-borda pt-1 font-semibold">
            <span>Diferença total</span>
            <span className={`tabular ${sinalCor(d.diferenca)}`}>
              {eurSinal(d.diferenca)}
            </span>
          </div>
        </div>
      </Cartao>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi
          etiqueta="Depositado"
          valor={eur(d.investido)}
          nota={`${d.fluxos.length} movimentos`}
        />
        <Kpi
          etiqueta="Posições comparadas"
          valor={d.posicoes.length}
          nota={`${d.posicoes.filter((p) => p.vendida).length} já vendidas`}
        />
        <Kpi
          etiqueta="Melhor escolha"
          valor={d.posicoes[0]?.ticker || "—"}
          nota={d.posicoes[0] ? eurSinal(d.posicoes[0].contribuicao) : ""}
          cor={d.posicoes[0]?.contribuicao >= 0 ? "text-verde" : "text-vermelho"}
        />
        <Kpi
          etiqueta="Pior escolha"
          valor={d.posicoes[d.posicoes.length - 1]?.ticker || "—"}
          nota={
            d.posicoes.length
              ? eurSinal(d.posicoes[d.posicoes.length - 1].contribuicao)
              : ""
          }
          cor="text-vermelho"
        />
      </div>

      <div className="rounded-xl border border-borda bg-painel-alto/40 px-4 py-3 text-[0.8rem] leading-relaxed text-apagado">
        <span className="font-semibold text-texto/85">Como é calculado.</span>{" "}
        Cada depósito teu é convertido em unidades do índice ao preço desse dia,
        e os levantamentos vendem unidades. Por posição, compara-se o que cada
        compra rendeu com o que o mesmo dinheiro, no mesmo dia, teria rendido no
        índice — e nas posições já vendidas, o índice é vendido na mesma data,
        senão comparava períodos diferentes. A soma das posições não bate com a
        diferença total: o dinheiro parado e os dividendos não pertencem a
        posição nenhuma, e essa sobra está à vista em cima em vez de ser
        escondida na conta.
      </div>

      <p className="pb-6 text-center text-[0.7rem] text-apagado">
        Preços do índice via Yahoo Finance · depósitos lidos do extrato XTB ·
        atualizado às {new Date(d.atualizado).toLocaleTimeString("pt-PT")}
      </p>
    </div>
  );
}
