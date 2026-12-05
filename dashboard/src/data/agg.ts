import type { EspecieFiltro } from './filters'
import type { Grupo, SerieMensal } from './types'

/**
 * Soma de células com supressão: se todas as partes são null, o resultado é null ("< 10").
 * Se só algumas são null, devolve a soma das conhecidas, que é um limite inferior
 * (subestima em no máximo 9 por célula suprimida).
 */
export function somar(vals: (number | null)[]): number | null {
  let s = 0
  let algum = false
  for (const v of vals) {
    if (v !== null) {
      s += v
      algum = true
    }
  }
  return algum ? s : vals.length ? null : 0
}

/** Mapa competência → grupo → n, aplicando o filtro de espécie. */
export function porMesGrupo(serie: SerieMensal[], especie: EspecieFiltro): Map<string, Map<Grupo, number | null>> {
  const tmp = new Map<string, Map<Grupo, (number | null)[]>>()
  for (const r of serie) {
    if (especie !== 'ambas' && r.especie !== especie) continue
    let m = tmp.get(r.competencia)
    if (!m) tmp.set(r.competencia, (m = new Map()))
    const l = m.get(r.grupo) ?? []
    l.push(r.n)
    m.set(r.grupo, l)
  }
  const out = new Map<string, Map<Grupo, number | null>>()
  for (const [c, m] of tmp) {
    const mm = new Map<Grupo, number | null>()
    for (const [g, l] of m) mm.set(g, somar(l))
    out.set(c, mm)
  }
  return out
}

/** Soma por ano para um conjunto de grupos (null tratado como desconhecido). */
export function somaAno(mapa: Map<string, Map<Grupo, number | null>>, ano: number, grupos: Grupo[]) {
  let s = 0
  let meses = 0
  for (const [c, m] of mapa) {
    if (!c.startsWith(String(ano))) continue
    meses++
    for (const g of grupos) s += m.get(g) ?? 0
  }
  return { soma: s, meses }
}
