import { useEffect, useState } from "react";
import { getCarteira, forcarAtualizacao } from "../api.js";
import { eur, eurSinal, pctDirecto, sinalCor } from "../formatos.js";
import Cartao from "../componentes/Cartao.jsx";
import TabelaPosicoes from "../componentes/TabelaPosicoes.jsx";
import Alocacao from "../componentes/Alocacao.jsx";
import PainelPosicao from "../componentes/PainelPosicao.jsx";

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

export default function Carteira() {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState(null);
  const [aCarregar, setACarregar] = useState(true);
  const [escolhido, setEscolhido] = useState(null);

  async function carregar(forcar = false) {
    setACarregar(true);
    setErro(null);
    try {
      if (forcar) await forcarAtualizacao();
      setD(await getCarteira());
    } catch (e) {
      setErro(e.message);
    } finally {
      setACarregar(false);
    }
  }

  useEffect(() => {
    carregar();
  }, []);

  if (erro) {
    return (
      <div className="rounded-2xl border border-vermelho/40 bg-vermelho/5 p-6">
        <div className="font-semibold text-vermelho">Não consegui ler a carteira</div>
        <p className="mt-2 text-sm text-apagado">{erro}</p>
      </div>
    );
  }

  if (!d) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-20 animate-pulse rounded-xl border border-borda bg-painel"
            />
          ))}
        </div>
        <div className="h-96 animate-pulse rounded-2xl border border-borda bg-painel" />
      </div>
    );
  }

  if (!d.posicoes?.length) {
    return (
      <div className="rounded-2xl border border-borda bg-painel p-8 text-center">
        <p className="text-apagado">
          Sem posições no <code>portfolio.json</code>.
        </p>
      </div>
    );
  }

  const maior = d.posicoes[0];

  return (
    <div className="aparecer space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.6rem] font-semibold leading-none tracking-tight">
            Carteira
          </h1>
          <p className="mt-1.5 text-sm text-apagado">
            Onde está o teu dinheiro e o que rende
          </p>
        </div>
        <button
          onClick={() => carregar(true)}
          disabled={aCarregar}
          className="rounded-lg border border-borda-clara bg-painel px-3.5 py-2 text-[0.82rem] font-medium text-texto/90 transition hover:border-azul hover:text-azul disabled:opacity-50"
        >
          {aCarregar ? "A atualizar…" : "Atualizar"}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi
          etiqueta="Valor das posições"
          valor={eur(d.valorPosicoes)}
          nota={`mais ${eur(d.cash)} em dinheiro`}
        />
        <Kpi
          etiqueta="Ganho / perda"
          valor={eurSinal(d.pl)}
          nota={`${pctDirecto(d.plPct, 2)} sobre ${eur(d.custo)} investidos`}
          cor={sinalCor(d.pl)}
        />
        <Kpi
          etiqueta="Rendimento anual"
          valor={eur(d.rendimentoAnual)}
          nota={`yield de ${d.yieldCarteira.toFixed(2)} % sobre o valor actual`}
        />
        <Kpi
          etiqueta="Maior posição"
          valor={`${maior.peso.toFixed(0)} %`}
          nota={`${maior.ticker} · ${eur(maior.valor)}`}
          cor={maior.peso > 30 ? "text-amarelo" : "text-texto"}
        />
      </div>

      {maior.peso > 25 && (
        <div className="rounded-xl border border-amarelo/30 bg-amarelo/5 px-4 py-3 text-[0.85rem] leading-relaxed text-texto/85">
          <span className="font-semibold text-amarelo">Concentração.</span>{" "}
          A {maior.nome} vale {maior.peso.toFixed(0)} % da carteira. Escreveste
          que conheces o teu sizing de cor — se este número te surpreende, é
          sinal de que o aporte seguinte não deve ir para aqui.
        </div>
      )}

      {/* A tabela leva a largura toda: sao sete colunas de numeros e espremi-la
          a 60% obrigava a cortar as ultimas. A reparticao vive bem por baixo. */}
      <Cartao titulo="Posições" acao={`${d.nPosicoes} · clica numa linha para o detalhe`}>
        <TabelaPosicoes
          posicoes={d.posicoes}
          aoEscolher={setEscolhido}
          escolhido={escolhido}
        />
      </Cartao>

      <Cartao titulo="Repartição" acao="a mesma carteira, vista de três ângulos">
        <Alocacao alocacao={d.alocacao} />
      </Cartao>

      <p className="pb-6 text-center text-[0.7rem] text-apagado">
        Dados Yahoo Finance (com atraso de ~15 min) · custos reais lidos do
        extrato XTB · atualizado às{" "}
        {new Date(d.atualizado).toLocaleTimeString("pt-PT")}
      </p>

      <PainelPosicao ticker={escolhido} aoFechar={() => setEscolhido(null)} />
    </div>
  );
}
