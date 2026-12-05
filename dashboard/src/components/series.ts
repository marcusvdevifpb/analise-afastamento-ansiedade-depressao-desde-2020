// Utilitários para séries mensais: eixo de competências, eventos e lacunas.
import type { MarkAreaComponentOption, MarkLineComponentOption } from 'echarts'
import { COR_EVENTO, COR_FALTANTE, TINTA } from '../data/palette'
import { fmtMes } from '../data/format'
import type { Evento, Qualidade } from '../data/types'

/** Linhas verticais nos eventos administrativos dentro do intervalo exibido. */
export function marcarEventos(eventos: Evento[] | undefined, eixo: string[]): MarkLineComponentOption {
  const dentro = new Set(eixo)
  return {
    silent: false,
    symbol: 'none',
    animation: false,
    lineStyle: { color: COR_EVENTO, type: 'dashed', width: 1 },
    label: {
      color: TINTA.secundaria,
      fontSize: 11,
      formatter: (p) => fmtMes(String((p as { value: string }).value)),
    },
    tooltip: { formatter: (p) => (p as { name: string }).name },
    data: (() => {
      const vis = (eventos ?? []).filter((e) => dentro.has(e.data))
      // Eventos a poucos meses de distância teriam os rótulos sobrepostos:
      // o primeiro fica à esquerda da linha e o seguinte à direita.
      return vis.map((e, i) => {
        const pertoAntes = i > 0 && distMeses(vis[i - 1].data, e.data) <= PERTO_MESES
        const pertoDepois = i < vis.length - 1 && distMeses(e.data, vis[i + 1].data) <= PERTO_MESES
        const align = pertoAntes ? 'left' : pertoDepois ? 'right' : 'center'
        return {
          xAxis: e.data,
          name: e.evento,
          label: align === 'center' ? undefined : { align, padding: align === 'left' ? [0, 0, 0, 2] : [0, 2, 0, 0] },
        }
      })
    })(),
  }
}

const PERTO_MESES = 6
function distMeses(a: string, b: string): number {
  const [ya, ma] = a.split('-').map(Number)
  const [yb, mb] = b.split('-').map(Number)
  return (yb - ya) * 12 + (mb - ma)
}

/** Faixas cinzas nos meses sem microdados. */
export function marcarFaltantes(qualidade: Qualidade[] | undefined, eixo: string[]): MarkAreaComponentOption {
  const faltantes = new Set((qualidade ?? []).filter((q) => q.faltante).map((q) => q.competencia))
  const faixas: [{ xAxis: string; name?: string }, { xAxis: string }][] = []
  let ini: string | null = null
  eixo.forEach((c, i) => {
    const f = faltantes.has(c)
    if (f && ini === null) ini = c
    if (ini !== null && (!f || i === eixo.length - 1)) {
      const fim = f ? c : eixo[i - 1]
      faixas.push([{ xAxis: ini, name: 'Sem dados' }, { xAxis: fim }])
      ini = null
    }
  })
  return {
    silent: true,
    itemStyle: { color: COR_FALTANTE },
    label: { color: TINTA.muda, fontSize: 11, position: 'insideTop' },
    data: faixas,
  }
}

export function setFaltantes(qualidade: Qualidade[] | undefined): Set<string> {
  return new Set((qualidade ?? []).filter((q) => q.faltante).map((q) => q.competencia))
}

/** Tooltip de eixo: "< 10" para suprimidos, "sem dados" para meses faltantes. */
export function tooltipMensal(fmt: (v: number) => string, faltantes: Set<string>) {
  return (params: unknown) => {
    const ps = params as { axisValue: string; marker: string; seriesName: string; value: number | null }[]
    if (!ps.length) return ''
    const comp = ps[0].axisValue
    const cab = `<b>${fmtMes(comp)}</b>`
    if (faltantes.has(comp)) return `${cab}<br/>Mês sem microdados`
    const linhas = ps.map(
      (p) => `${p.marker}${p.seriesName}: <b>${p.value === null ? '< 10' : p.value === undefined ? '—' : fmt(p.value)}</b>`,
    )
    return [cab, ...linhas].join('<br/>')
  }
}

export const eixoX = (eixo: string[]) => ({
  type: 'category' as const,
  data: eixo,
  boundaryGap: false,
  axisLabel: {
    formatter: (v: string) => v.slice(0, 4),
    interval: (i: number, v: string) => v.endsWith('-01-01') && i >= 0,
    hideOverlap: true,
  },
})

export const GRADE = { left: 56, right: 24, top: 48, bottom: 32, containLabel: false }
