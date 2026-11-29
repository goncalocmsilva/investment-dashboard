import { useState } from "react";
import Hoje from "./paginas/Hoje.jsx";
import Carteira from "./paginas/Carteira.jsx";
import Dividendos from "./paginas/Dividendos.jsx";
import Benchmark from "./paginas/Benchmark.jsx";
import Advisor from "./paginas/Advisor.jsx";

// As paginas vao sendo migradas uma a uma do Streamlit; as que faltam ficam
// aqui marcadas para o menu mostrar o destino final.
const PAGINAS = [
  { id: "hoje", nome: "Hoje", icone: "◉", pronta: true },
  { id: "carteira", nome: "Carteira", icone: "▦", pronta: true },
  { id: "dividendos", nome: "Dividendos", icone: "◈", pronta: true },
  { id: "benchmark", nome: "Benchmark", icone: "⟋", pronta: true },
  { id: "advisor", nome: "Advisor", icone: "✦", pronta: true },
];

export default function App() {
  const [pagina, setPagina] = useState("hoje");

  return (
    <div className="flex min-h-screen bg-fundo">
      {/* ------------------------------------------------------- menu lateral */}
      <aside className="sticky top-0 hidden h-screen w-[13.5rem] shrink-0 flex-col border-r border-borda bg-painel/40 px-3 py-5 md:flex">
        <div className="mb-6 px-2">
          <div className="text-[1.05rem] font-semibold tracking-tight">
            Advisor
          </div>
          <div className="text-[0.72rem] text-apagado">Gonçalo · dividend growth</div>
        </div>

        <nav className="space-y-1">
          {PAGINAS.map((p) => {
            const activa = p.id === pagina;
            return (
              <button
                key={p.id}
                onClick={() => p.pronta && setPagina(p.id)}
                disabled={!p.pronta}
                title={p.pronta ? "" : "ainda no Streamlit"}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[0.88rem] transition ${
                  activa
                    ? "bg-azul/15 font-semibold text-azul"
                    : p.pronta
                      ? "text-texto/80 hover:bg-painel-alto"
                      : "cursor-not-allowed text-apagado/50"
                }`}
              >
                <span className="w-4 text-center text-[0.8rem]">{p.icone}</span>
                {p.nome}
                {!p.pronta && (
                  <span className="ml-auto text-[0.6rem] uppercase tracking-wide">
                    em breve
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="mt-auto rounded-xl border border-borda bg-painel px-3 py-2.5 text-[0.7rem] leading-relaxed text-apagado">
          Vende só por deterioração do negócio, nunca por causa do preço.
        </div>
      </aside>

      {/* ------------------------------------------------------- conteudo */}
      <main className="min-w-0 flex-1 px-5 py-5 md:px-8">
        <div className="mx-auto max-w-[1180px]">
          {pagina === "hoje" && <Hoje />}
          {pagina === "carteira" && <Carteira />}
          {pagina === "dividendos" && <Dividendos />}
          {pagina === "benchmark" && <Benchmark />}
          {pagina === "advisor" && <Advisor />}
        </div>
      </main>
    </div>
  );
}
