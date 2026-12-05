const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })
const decimal1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const decimal2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** Contagens: null (suprimido) aparece como "< 10", nunca como zero. */
export const fmtN = (v: number | null | undefined) =>
  v === null ? '< 10' : v === undefined ? '—' : inteiro.format(v)

export const fmtInt = (v: number | null | undefined) => (v == null ? '—' : inteiro.format(v))
export const fmt1 = (v: number | null | undefined) => (v == null ? '—' : decimal1.format(v))
export const fmt2 = (v: number | null | undefined) => (v == null ? '—' : decimal2.format(v))
export const fmtPct = (v: number | null | undefined, casas = 1) =>
  v == null ? '—' : `${(casas === 2 ? decimal2 : decimal1).format(v)}%`
export const fmtVar = (v: number | null | undefined) =>
  v == null ? '—' : `${v > 0 ? '+' : ''}${decimal1.format(v)}%`

const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
/** "2023-07-01" -> "jul/2023" */
export const fmtMes = (iso: string) => `${MESES[Number(iso.slice(5, 7)) - 1]}/${iso.slice(0, 4)}`
/** "2019-03" -> "mar/2019" */
export const fmtAnoMes = (am: string) => fmtMes(`${am}-01`)

/** Lista de competências AAAA-MM-01 entre dois anos (inclusive). */
export function competencias(anoIni: number, anoFim: number): string[] {
  const out: string[] = []
  for (let a = anoIni; a <= anoFim; a++)
    for (let m = 1; m <= 12; m++) out.push(`${a}-${String(m).padStart(2, '0')}-01`)
  return out
}
