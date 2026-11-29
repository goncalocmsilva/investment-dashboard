import { useEffect, useRef, useState } from "react";
import { perguntarAoAdvisor, limparConversa } from "../api.js";

/* O chat, deliberadamente em ultimo lugar na pagina.
 *
 * Nao porque seja inutil, mas porque a decisao boa nao sai de perguntar a um
 * modelo "devo comprar?" — sai de responder as cinco perguntas por escrito.
 * O chat serve para pensar em voz alta, e para isso chega estar aqui em baixo. */

const ATALHOS = [
  {
    rotulo: "O que está fora da estratégia?",
    pergunta:
      "Olhando para a minha carteira e para a minha filosofia, que posições " +
      "estão fora da estratégia e porquê? Sê específico e nomeia as regras.",
  },
  {
    rotulo: "Que perguntas fazer antes do próximo aporte?",
    pergunta:
      "Tendo em conta a minha filosofia, a carteira actual e os meus padrões " +
      "registados, que perguntas devo fazer antes de decidir o próximo aporte?",
  },
  {
    rotulo: "Estou a repetir algum erro?",
    pergunta:
      "Olhando para a minha memória de decisões e para os meus pontos cegos " +
      "registados, estou a repetir algum padrão que já me custou dinheiro?",
  },
];

export default function Conversa({ mensagens = [], aoMudar }) {
  const [msgs, setMsgs] = useState(mensagens);
  const [texto, setTexto] = useState("");
  const [aResponder, setAResponder] = useState(false);
  const fim = useRef(null);

  useEffect(() => setMsgs(mensagens), [mensagens]);
  useEffect(() => {
    fim.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [msgs]);

  async function perguntar(pergunta) {
    const q = (pergunta ?? texto).trim();
    if (!q || aResponder) return;
    setTexto("");
    setAResponder(true);
    setMsgs((m) => [...m, { role: "user", content: q },
                    { role: "assistant", content: "" }]);
    try {
      await perguntarAoAdvisor(q, (parcial) =>
        setMsgs((m) => {
          const c = [...m];
          c[c.length - 1] = { role: "assistant", content: parcial };
          return c;
        })
      );
    } catch (e) {
      setMsgs((m) => {
        const c = [...m];
        c[c.length - 1] = { role: "assistant", content: `(erro: ${e.message})` };
        return c;
      });
    } finally {
      setAResponder(false);
      aoMudar?.();
    }
  }

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-1.5">
        {ATALHOS.map((a) => (
          <button
            key={a.rotulo}
            onClick={() => perguntar(a.pergunta)}
            disabled={aResponder}
            className="rounded-lg border border-borda-clara bg-painel-alto px-2.5 py-1.5 text-[0.76rem] text-apagado transition hover:border-azul hover:text-azul disabled:opacity-40"
          >
            {a.rotulo}
          </button>
        ))}
        {msgs.length > 0 && (
          <button
            onClick={() =>
              limparConversa().then(() => {
                setMsgs([]);
                aoMudar?.();
              })
            }
            className="ml-auto rounded-lg px-2.5 py-1.5 text-[0.76rem] text-apagado transition hover:text-vermelho"
          >
            limpar conversa
          </button>
        )}
      </div>

      {msgs.length > 0 && (
        <div className="mb-3 max-h-[26rem] space-y-3 overflow-y-auto pr-1">
          {msgs.map((m, i) => (
            <div
              key={i}
              className={
                m.role === "user"
                  ? "ml-auto max-w-[85%] rounded-xl rounded-br-sm bg-azul/15 px-3.5 py-2.5"
                  : "max-w-[92%] rounded-xl rounded-bl-sm border border-borda bg-painel-alto/50 px-3.5 py-2.5"
              }
            >
              <div className="whitespace-pre-wrap text-[0.9rem] leading-relaxed text-texto/90">
                {m.content ||
                  (aResponder && i === msgs.length - 1 ? "…" : "")}
              </div>
            </div>
          ))}
          <div ref={fim} />
        </div>
      )}

      <div className="flex gap-2">
        <input
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && perguntar()}
          disabled={aResponder}
          placeholder="Pergunta ao teu advisor…"
          className="flex-1 rounded-lg border border-borda-clara bg-painel-alto px-3.5 py-2.5 text-[0.9rem] outline-none transition placeholder:text-apagado/60 focus:border-azul disabled:opacity-50"
        />
        <button
          onClick={() => perguntar()}
          disabled={aResponder || !texto.trim()}
          className="rounded-lg bg-azul px-4 py-2.5 text-[0.86rem] font-semibold text-white transition hover:brightness-110 disabled:opacity-40"
        >
          {aResponder ? "…" : "Enviar"}
        </button>
      </div>

      <p className="mt-2 text-[0.7rem] text-apagado">
        Responde com a tua filosofia, a tua memória e a carteira de hoje em
        contexto. Usa a quota gratuita do Gemini, que é limitada por dia.
      </p>
    </div>
  );
}
