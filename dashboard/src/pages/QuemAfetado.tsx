import { useMemo, useState } from 'react'
import type { EChartsOption } from 'echarts'
import { Chart } from '../components/Chart'
import { Painel } from '../components/Painel'
import { fmtInt, fmtN, fmtPct, fmtVar } from '../data/format'
import { COR_POS, COR_PRE, DIVERGENTE, TINTA } from '../data/palette'
import type { FaixaIdade, Grupo, Meta, PerfilVariacao, Qualidade } from '../data/types'
import { useJson } from '../data/useData'

const FAIXAS: FaixaIdade[] = ['<25', '25-34', '35-44', '45-54', '55+']
const GRUPOS_FOCO: Grupo[] = ['Ansiedade', 'Depressão', 'Outros F', 'Musculoesq. (M)', 'Lesões (S/T)']

export function QuemAfetado() {
  const pv = useJson<PerfilVariacao[]>('perfil_variacao.json')
  const qualidade = useJson<Qualidade[]>('qualidade.json')
  const meta = useJson<Meta>('meta.json')
  const [grupo, setGrupo] = useState<Grupo>('Ansiedade')

  const anos = (p: [string, string]) => `${p[0].slice(0, 4)}–${p[1].slice(0, 4)}`
  const rotPre = meta.data ? anos(meta.data.periodo_pre) : 'pré'
  const rotPos = meta.data ? anos(meta.data.periodo_pos) : 'pós'

  const piramide = useMemo(() => {
    if (!pv.data) return null
    const linhas = pv.data.filter((r) => r.dimensao === 'sexo_idade' && r.grupo === grupo)
    const get = (sexo: string, faixa: string) => linhas.find((r) => r.sexo === sexo && r.faixa_idade === faixa)
    const neg = (v: number | null | undefined) => (v == null ? null : -v)
    const opt: EChartsOption = {
      grid: { left: 64, right: 24, top: 56, bottom: 32 },
      legend: { top: 0, left: 0 },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (ps: unknown) => {
          const arr = ps as { axisValue: string; marker: string; seriesName: string; value: number | null }[]
          return `<b>${arr[0].axisValue} anos</b><br/>` + arr.map((p) => `${p.marker}${p.seriesName}: <b>${fmtN(p.value == null ? null : Math.abs(p.value))}</b>/ano`).join('<br/>')
        },
      },
      xAxis: { type: 'value', axisLabel: { formatter: (v: number) => fmtInt(Math.abs(v)) } },
      yAxis: { type: 'category', data: FAIXAS, axisTick: { show: false } },
      graphic: [
        { type: 'text', left: '20%', top: 28, style: { text: '◀ Masculino', fill: TINTA.secundaria, fontSize: 13 } },
        { type: 'text', right: '10%', top: 28, style: { text: 'Feminino ▶', fill: TINTA.secundaria, fontSize: 13 } },
      ],
      series: [
        { name: rotPre, type: 'bar', stack: 'pre', color: COR_PRE, barGap: '8%', data: FAIXAS.map((f) => neg(get('Masculino', f)?.n_pre)), itemStyle: { borderRadius: [4, 0, 0, 4] } },
        { name: rotPos, type: 'bar', stack: 'pos', color: COR_POS, data: FAIXAS.map((f) => neg(get('Masculino', f)?.n_pos)), itemStyle: { borderRadius: [4, 0, 0, 4] } },
        { name: rotPre, type: 'bar', stack: 'pre', color: COR_PRE, data: FAIXAS.map((f) => get('Feminino', f)?.n_pre ?? null), itemStyle: { borderRadius: [0, 4, 4, 0] } },
        { name: rotPos, type: 'bar', stack: 'pos', color: COR_POS, data: FAIXAS.map((f) => get('Feminino', f)?.n_pos ?? null), itemStyle: { borderRadius: [0, 4, 4, 0] } },
      ],
    }
    const tabela = {
      colunas: ['Sexo', 'Faixa', `Média/ano ${rotPre}`, `Média/ano ${rotPos}`, 'Variação'],
      linhas: linhas.map((r) => [r.sexo ?? '', r.faixa_idade ?? '', fmtN(r.n_pre), fmtN(r.n_pos), fmtVar(r.var_pct)]),
    }
    return { opt, tabela }
  }, [pv.data, grupo, rotPre, rotPos])

  const ramo = useMemo(() => {
    if (!pv.data) return null
    const linhas = pv.data
      .filter((r) => r.dimensao === 'ramo' && r.grupo === grupo && r.categoria !== 'Ignorado')
      .sort((a, b) => (a.var_pct ?? -Infinity) - (b.var_pct ?? -Infinity))
    const max = Math.max(10, ...linhas.map((r) => Math.abs(r.var_pct ?? 0)))
    const opt: EChartsOption = {
      grid: { left: 150, right: 64, top: 16, bottom: 32 },
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const { name, value } = p as { name: string; value: number | null }
          const r = linhas.find((l) => l.categoria === name)
          return `<b>${name}</b><br/>Variação: <b>${fmtVar(value)}</b><br/>${rotPre}: ${fmtN(r?.n_pre)}/ano<br/>${rotPos}: ${fmtN(r?.n_pos)}/ano`
        },
      },
      visualMap: { show: false, min: -max, max, dimension: 0, inRange: { color: DIVERGENTE } },
      xAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${v}%` } },
      yAxis: { type: 'category', data: linhas.map((r) => r.categoria), axisTick: { show: false } },
      series: [
        {
          type: 'bar',
          barMaxWidth: 22,
          data: linhas.map((r) => r.var_pct),
          itemStyle: { borderRadius: 4 },
          label: { show: true, position: 'right', color: TINTA.secundaria, formatter: (p: unknown) => fmtVar((p as { value: number }).value) },
        },
      ],
    }
    const tabela = {
      colunas: ['Ramo', `Média/ano ${rotPre}`, `Média/ano ${rotPos}`, 'Variação'],
      linhas: linhas.map((r) => [r.categoria, fmtN(r.n_pre), fmtN(r.n_pos), fmtVar(r.var_pct)]),
    }
    return { opt, tabela, altura: Math.max(220, linhas.length * 34 + 60) }
  }, [pv.data, grupo, rotPre, rotPos])

  const pctRamoIgn = useMemo(() => {
    const q = (qualidade.data ?? []).filter((r) => !r.faltante && r.pct_ramo_ignorado != null && r.total)
    const tot = q.reduce((s, r) => s + (r.total ?? 0), 0)
    return tot ? q.reduce((s, r) => s + (r.total ?? 0) * (r.pct_ramo_ignorado ?? 0), 0) / tot : null
  }, [qualidade.data])

  if (!piramide || !ramo) return <p className="carregando">Carregando…</p>

  return (
    <>
      <div className="seletor">
        Grupo de CID:{' '}
        {GRUPOS_FOCO.map((g) => (
          <button key={g} className={`chip ${g === grupo ? 'ativo' : ''}`} aria-pressed={g === grupo} onClick={() => setGrupo(g)}>
            {g}
          </button>
        ))}
      </div>
      <div className="grade-2">
        <Painel
          titulo={`Sexo × faixa etária — ${grupo}`}
          subtitulo={`Média anual de concessões, ${rotPre} (claro) contra ${rotPos} (escuro). Espécies 31 + 91.`}
          nota="Sexo 'Ignorado' omitido do gráfico (está na tabela quando não suprimido)."
          tabela={piramide.tabela}
        >
          <Chart option={piramide.opt} altura={380} rotulo={`Pirâmide etária por sexo, ${grupo}`} />
        </Painel>
        <Painel
          titulo={`Variação por ramo de atividade — ${grupo}`}
          subtitulo={`Variação % da média anual, ${rotPre} → ${rotPos}. Vermelho = aumento.`}
          nota={
            <>
              ⚠ Ramo é uma classificação herdada, não é CNAE: na prática "Comerciário" ≈ clientela urbana e "Rural" ≈
              rural. O conjunto mar/2019–mai/2023 não traz a coluna, então esses meses viram "Ignorado" (excluído
              do gráfico). Em média, {fmtPct(pctRamoIgn)} das concessões têm ramo "Ignorado".
            </>
          }
          tabela={ramo.tabela}
        >
          <Chart option={ramo.opt} altura={ramo.altura} rotulo={`Variação por ramo de atividade, ${grupo}`} />
        </Painel>
      </div>
    </>
  )
}
