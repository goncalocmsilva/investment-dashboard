// Formatacao numerica num so lugar — evita dez variantes de "€ 1.139,61".

export const eur = (v, casas = 2) =>
  v === null || v === undefined || Number.isNaN(v)
    ? "—"
    : new Intl.NumberFormat("pt-PT", {
        style: "currency",
        currency: "EUR",
        minimumFractionDigits: casas,
        maximumFractionDigits: casas,
      }).format(v);

export const eurSinal = (v, casas = 2) =>
  v === null || v === undefined ? "—" : (v >= 0 ? "+" : "−") + eur(Math.abs(v), casas);

/** fracao (0.0127) -> "+1,27 %" */
export const pct = (f, casas = 2) =>
  f === null || f === undefined || Number.isNaN(f)
    ? "—"
    : (f >= 0 ? "+" : "−") +
      new Intl.NumberFormat("pt-PT", {
        minimumFractionDigits: casas,
        maximumFractionDigits: casas,
      }).format(Math.abs(f) * 100) +
      " %";

/** ja em pontos percentuais (-1.13) -> "−1,13 %" */
export const pctDirecto = (p, casas = 2) => pct(p === null ? null : p / 100, casas);

export const sinalCor = (v) =>
  v === null || v === undefined || v === 0
    ? "text-apagado"
    : v > 0
      ? "text-verde"
      : "text-vermelho";

export function horaRelativa(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const mins = Math.round((Date.now() - d.getTime()) / 60000);
  if (mins < 60) return `há ${Math.max(1, mins)} min`;
  const horas = Math.round(mins / 60);
  if (horas < 24) return `há ${horas} h`;
  const dias = Math.round(horas / 24);
  return dias === 1 ? "ontem" : `há ${dias} dias`;
}

export const dataLonga = () =>
  new Intl.DateTimeFormat("pt-PT", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date());
