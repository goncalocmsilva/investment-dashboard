// Tudo o que fala com o FastAPI vive aqui. O resto da app so usa estes nomes.
// Em desenvolvimento o Vite reencaminha /api para http://127.0.0.1:8000.

async function obter(caminho) {
  const r = await fetch(caminho, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new Error(`${caminho} respondeu ${r.status}`);
  return r.json();
}

export const getHoje = () => obter("/api/hoje");
export const getCarteira = () => obter("/api/carteira");
export const getInsights = () => obter("/api/insights");
export const getBriefing = () => obter("/api/briefing");
export const getBriefingDiario = () =>
  obter("/api/briefing-diario");
export const getDividendos = () => obter("/api/dividendos");
export const getBenchmark = (etf) =>
  obter(`/api/benchmark${etf ? `?etf=${encodeURIComponent(etf)}` : ""}`);
export const getPosicao = (ticker) =>
  obter(`/api/posicao/${encodeURIComponent(ticker)}`);

export const getAdvisor = () => obter("/api/advisor");

export async function forcarAtualizacao() {
  await fetch("/api/atualizar", { method: "POST" });
}

async function enviar(caminho, corpo, metodo = "POST") {
  const r = await fetch(caminho, {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: corpo ? JSON.stringify(corpo) : undefined,
  });
  if (!r.ok) throw new Error(`${caminho} respondeu ${r.status}`);
  return r.json();
}

export const guardarDecisao = (d) => enviar("/api/decisao", d);
export const marcarExecutada = (id) =>
  enviar(`/api/decisao/${id}/executada?feito=true`);
export const apagarDecisao = (id) => enviar(`/api/decisao/${id}`, null, "DELETE");
export const limparConversa = () => enviar("/api/chat/limpar");

/** Chama o advisor e vai entregando a resposta aos pedaços, como ela chega. */
export async function perguntarAoAdvisor(pergunta, aoReceber) {
  const r = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pergunta }),
  });
  if (!r.ok || !r.body) throw new Error(`O advisor respondeu ${r.status}`);
  const leitor = r.body.getReader();
  const desc = new TextDecoder();
  let tudo = "";
  for (;;) {
    const { done, value } = await leitor.read();
    if (done) break;
    tudo += desc.decode(value, { stream: true });
    aoReceber(tudo);
  }
  return tudo;
}
