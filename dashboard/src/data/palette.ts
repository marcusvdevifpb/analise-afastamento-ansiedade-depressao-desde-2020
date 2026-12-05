import type { Grupo } from './types'

// Paleta fixa por grupo: a cor segue a entidade em todos os gráficos, nunca a posição.
// Ordem categórica validada (skill dataviz, modo claro). Os grupos residuais usam cinzas.
export const COR_GRUPO: Record<Grupo, string> = {
  Ansiedade: '#2a78d6', // azul
  Depressão: '#eb6834', // laranja
  'Outros F': '#1baf7a', // água
  'Musculoesq. (M)': '#eda100', // amarelo
  'Lesões (S/T)': '#e87ba4', // magenta
  'Outras causas': '#6250d6', // violeta
  'CID ignorado': '#898781', // cinza neutro
}

export const COR_CAPITULO_F = '#1c5cab'

export const TINTA = {
  primaria: '#0b0b0b',
  secundaria: '#52514e',
  muda: '#898781',
  grade: '#e1e0d9',
  eixo: '#c3c2b7',
  superficie: '#fcfcfb',
  pagina: '#f9f9f7',
}

// Sequencial (magnitude: mapa de taxa) — azul, claro → escuro
export const SEQUENCIAL = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#184f95', '#0d366b']

// Divergente (variação): vermelho ← cinza → azul. Aumento = vermelho (mais afastamentos).
export const DIVERGENTE = ['#2a78d6', '#86b6ef', '#f0efec', '#f19a99', '#d03b3b']

export const COR_PRE = '#86b6ef'
export const COR_POS = '#184f95'
export const COR_FALTANTE = 'rgba(137,135,129,0.14)'
export const COR_EVENTO = '#52514e'
