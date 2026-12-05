import { useCallback, useEffect, useState } from 'react'
import type { Grupo } from './types'

export type EspecieFiltro = '31' | '91' | 'ambas'
export type Metrica = 'absoluto' | 'indice' | 'taxa'
export type Aba = 'visao' | 'comparacao' | 'quem' | 'territorio' | 'notas'

export interface Filtros {
  aba: Aba
  anoIni: number
  anoFim: number
  especie: EspecieFiltro
  grupos: Grupo[]
  metrica: Metrica
}

export const ANO_MIN = 2013
export const ANO_MAX = 2025

export const TODOS_GRUPOS: Grupo[] = [
  'Ansiedade',
  'Depressão',
  'Outros F',
  'Musculoesq. (M)',
  'Lesões (S/T)',
  'CID ignorado',
  'Outras causas',
]

export const PADRAO: Filtros = {
  aba: 'visao',
  anoIni: ANO_MIN,
  anoFim: ANO_MAX,
  especie: 'ambas',
  grupos: ['Ansiedade', 'Depressão', 'Outros F'],
  metrica: 'absoluto',
}

const ABAS: Aba[] = ['visao', 'comparacao', 'quem', 'territorio', 'notas']

function lerUrl(): Filtros {
  const q = new URLSearchParams(window.location.search)
  const num = (k: string, d: number) => {
    const v = Number(q.get(k))
    return Number.isInteger(v) && v >= ANO_MIN && v <= ANO_MAX ? v : d
  }
  const aba = q.get('aba') as Aba
  const especie = q.get('especie') as EspecieFiltro
  const metrica = q.get('metrica') as Metrica
  const grupos = (q.get('grupos') ?? '')
    .split(',')
    .filter((g): g is Grupo => (TODOS_GRUPOS as string[]).includes(g))
  let anoIni = num('de', PADRAO.anoIni)
  let anoFim = num('ate', PADRAO.anoFim)
  if (anoIni > anoFim) [anoIni, anoFim] = [anoFim, anoIni]
  return {
    aba: ABAS.includes(aba) ? aba : PADRAO.aba,
    anoIni,
    anoFim,
    especie: ['31', '91', 'ambas'].includes(especie) ? especie : PADRAO.especie,
    grupos: grupos.length ? grupos : PADRAO.grupos,
    metrica: ['absoluto', 'indice', 'taxa'].includes(metrica) ? metrica : PADRAO.metrica,
  }
}

function escreverUrl(f: Filtros) {
  const q = new URLSearchParams()
  if (f.aba !== PADRAO.aba) q.set('aba', f.aba)
  if (f.anoIni !== PADRAO.anoIni) q.set('de', String(f.anoIni))
  if (f.anoFim !== PADRAO.anoFim) q.set('ate', String(f.anoFim))
  if (f.especie !== PADRAO.especie) q.set('especie', f.especie)
  if (f.metrica !== PADRAO.metrica) q.set('metrica', f.metrica)
  if (f.grupos.join(',') !== PADRAO.grupos.join(',')) q.set('grupos', f.grupos.join(','))
  const s = q.toString()
  window.history.replaceState(null, '', s ? `?${s}` : window.location.pathname)
}

/** Estado dos filtros globais, sincronizado com a query string. */
export function useFiltros() {
  const [filtros, setFiltros] = useState<Filtros>(lerUrl)
  useEffect(() => escreverUrl(filtros), [filtros])
  const atualizar = useCallback((p: Partial<Filtros>) => setFiltros((f) => ({ ...f, ...p })), [])
  return { filtros, atualizar }
}

/** Grupos selecionados na ordem canônica (para cores e legendas estáveis). */
export const ordenarGrupos = (gs: Grupo[]) => TODOS_GRUPOS.filter((g) => gs.includes(g))
