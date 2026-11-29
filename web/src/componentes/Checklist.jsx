import { useState } from "react";
import { guardarDecisao } from "../api.js";
import { eur } from "../formatos.js";

/* As cinco perguntas, no caminho da decisao.
 *
 * Duas escolhas de desenho que sao deliberadas e podem irritar:
 *
 *   - Nao da para submeter sem escrever. O "passa / nao passa" sozinho era
 *     fácil de clicar sem pensar; escrever e o que obriga a formular a tese,
 *     e e isso que daqui a tres meses se vai poder reler.
 *
 *   - O botao diz "Registar decisao", nao "Comprar". Isto nao compra nada
 *     nem e suposto comprar: grava a decisao e poe as 48 horas a contar. */

const MINIMO = 15;

export default function Checklist({ perguntas, posicoes, cash, aoGravar }) {
  const [ticker, setTicker] = useState("");
  const [nome, setNome] = useState("");
  const [valor, setValor] = useState("");
  const [respostas, setRespostas] = useState({});
  const [nota, setNota] = useState("");
  const [aGravar, setAGravar] = useState(false);
  const [erro, setErro] = useState(null);

  function responder(id, campo, v) {
    setRespostas((r) => ({ ...r, [id]: { ...(r[id] || {}), [campo]: v } }));
  }

  const porEscrever = perguntas.filter(
    (p) => ((respostas[p.id]?.texto || "").trim().length < MINIMO)
  );
  const porResponder = perguntas.filter(
    (p) => respostas[p.id]?.passa === undefined
  );
  const falhadas = perguntas.filter((p) => respostas[p.id]?.passa === false);
  const pronto =
    ticker.trim() && !porEscrever.length && !porResponder.length;

  async function gravar() {
    setAGravar(true);
    setErro(null);
    try {
      const d = await guardarDecisao({
        ticker: ticker.trim().toUpperCase(),
        nome: nome.trim() || null,
        valor: valor ? Number(valor) : null,
        respostas,
        nota,
      });
      setTicker("");
      setNome("");
      setValor("");
      setRespostas({});
      setNota("");
      aoGravar?.(d);
    } catch (e) {
      setErro(e.message);
    } finally {
      setAGravar(false);
    }
  }

  return (
    <div>
      {/* ------------------------------------------------------- a empresa */}
      <div className="mb-5 grid gap-3 sm:grid-cols-[7rem_1fr_9rem]">
        <input
          value={ticker}
          onChange={(e) => setTicker(e.target.value.toUpperCase())}
          placeholder="TICKER"
          className="rounded-lg border border-borda-clara bg-painel-alto px-3 py-2 text-[0.9rem] font-semibold uppercase outline-none transition placeholder:font-normal placeholder:text-apagado/60 focus:border-azul"
        />
        <input
          value={nome}
          onChange={(e) => setNome(e.target.value)}
          placeholder="Nome da empresa (opcional)"
          className="rounded-lg border border-borda-clara bg-painel-alto px-3 py-2 text-[0.9rem] outline-none transition placeholder:text-apagado/60 focus:border-azul"
        />
        <input
          value={valor}
          onChange={(e) => setValor(e.target.value.replace(",", "."))}
          inputMode="decimal"
          placeholder="€ montante"
          className="tabular rounded-lg border border-borda-clara bg-painel-alto px-3 py-2 text-[0.9rem] outline-none transition placeholder:text-apagado/60 focus:border-azul"
        />
      </div>

      {posicoes?.length > 0 && !ticker && (
        <div className="mb-5 flex flex-wrap items-center gap-1.5">
          <span className="text-[0.72rem] text-apagado">reforçar:</span>
          {posicoes.map((p) => (
            <button
              key={p.ticker}
              onClick={() => {
                setTicker(p.ticker);
                setNome(p.nome);
                if (cash) setValor(String(Math.round(cash)));
              }}
              className="rounded-md border border-borda-clara bg-painel-alto px-2 py-1 text-[0.72rem] text-apagado transition hover:border-azul hover:text-azul"
            >
              {p.ticker}
              <span className="ml-1 opacity-60">{p.peso.toFixed(0)}%</span>
            </button>
          ))}
        </div>
      )}

      {/* ------------------------------------------------- as cinco perguntas */}
      <ol className="space-y-4">
        {perguntas.map((p, i) => {
          const r = respostas[p.id] || {};
          const curta = (r.texto || "").trim().length < MINIMO;
          return (
            <li
              key={p.id}
              className={`rounded-xl border px-4 py-3.5 transition ${
                r.passa === false
                  ? "border-vermelho/40 bg-vermelho/5"
                  : r.passa === true && !curta
                    ? "border-verde/30 bg-verde/5"
                    : "border-borda bg-painel-alto/40"
              }`}
            >
              <div className="mb-1 flex items-baseline gap-2">
                <span className="text-[0.76rem] font-bold text-apagado">
                  {i + 1}.
                </span>
                <span className="font-semibold">{p.titulo}</span>
              </div>
              <p className="mb-2.5 text-[0.85rem] leading-relaxed text-apagado">
                {p.pergunta}
              </p>

              <textarea
                value={r.texto || ""}
                onChange={(e) => responder(p.id, "texto", e.target.value)}
                rows={2}
                placeholder="Escreve a tua resposta…"
                className="w-full resize-y rounded-lg border border-borda-clara bg-painel px-3 py-2 text-[0.88rem] leading-relaxed outline-none transition placeholder:text-apagado/50 focus:border-azul"
              />

              <div className="mt-2 flex items-center gap-2">
                <button
                  onClick={() => responder(p.id, "passa", true)}
                  className={`rounded-lg border px-3 py-1 text-[0.78rem] transition ${
                    r.passa === true
                      ? "border-verde bg-verde/15 font-semibold text-verde"
                      : "border-borda-clara text-apagado hover:border-verde/50"
                  }`}
                >
                  Passa
                </button>
                <button
                  onClick={() => responder(p.id, "passa", false)}
                  className={`rounded-lg border px-3 py-1 text-[0.78rem] transition ${
                    r.passa === false
                      ? "border-vermelho bg-vermelho/15 font-semibold text-vermelho"
                      : "border-borda-clara text-apagado hover:border-vermelho/50"
                  }`}
                >
                  Não passa
                </button>
                {curta && (r.texto || "").length > 0 && (
                  <span className="text-[0.7rem] text-apagado">
                    escreve um pouco mais
                  </span>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      <textarea
        value={nota}
        onChange={(e) => setNota(e.target.value)}
        rows={2}
        placeholder="Nota livre (opcional) — de onde veio a ideia, o que te fez olhar para isto…"
        className="mt-4 w-full resize-y rounded-lg border border-borda-clara bg-painel-alto/40 px-3 py-2 text-[0.85rem] outline-none transition placeholder:text-apagado/50 focus:border-azul"
      />

      {/* ------------------------------------------------------- veredicto */}
      <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-borda pt-4">
        <button
          onClick={gravar}
          disabled={!pronto || aGravar}
          className="rounded-lg bg-azul px-4 py-2 text-[0.86rem] font-semibold text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {aGravar ? "A gravar…" : "Registar decisão"}
        </button>

        {falhadas.length > 0 ? (
          <span className="text-[0.82rem] text-vermelho">
            Falha {falhadas.length === 1 ? "a pergunta" : "as perguntas"}{" "}
            {falhadas.map((p) => p.titulo.toLowerCase()).join(", ")} — pela tua
            regra, isso é um não.
          </span>
        ) : !ticker.trim() ? (
          <span className="text-[0.82rem] text-apagado">
            Começa por indicar o ticker.
          </span>
        ) : porEscrever.length || porResponder.length ? (
          <span className="text-[0.82rem] text-apagado">
            Faltam {Math.max(porEscrever.length, porResponder.length)} de{" "}
            {perguntas.length}.
          </span>
        ) : (
          <span className="text-[0.82rem] text-verde">
            Passa as cinco. Ao registar, começam as 48 horas.
          </span>
        )}
      </div>

      {valor && Number(valor) > cash && (
        <p className="mt-2 text-[0.78rem] text-amarelo">
          Tens {eur(cash)} disponíveis — este montante implica um depósito novo.
        </p>
      )}

      {erro && <p className="mt-2 text-[0.82rem] text-vermelho">{erro}</p>}
    </div>
  );
}
