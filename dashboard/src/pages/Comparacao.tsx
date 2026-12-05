import { useMemo, useState } from 'react'
import type { EChartsOption, LineSeriesOption } from 'echarts'
import { Chart } from '../components/Chart'
import { Painel } from '../components/Painel'
import { eixoX, GRADE, marcarEventos, marcarFaltantes, setFaltantes, tooltipMensal } from '../components/series'
import { ordenarGrupos, type Filtros } from '../data/filters'
import { competencias, fmt1, fmt2, fmtInt, fmtMes } from '../data/format'
import { COR_CAPITULO_F, COR_GRUPO, TINTA } from '../data/palette'
import type { Evento, Grupo, Indice, Its, Meta, Participacao, Qualidade, Stl } from '../data/types'
import { useJson } from '../data/useData'

export function Comparacao({ filtros }: { filtros: Filtros }) {
  const indices = useJson<Indice[]>('indices.json')
  const part = useJson<Participacao[]>('participacao.json')
  const its = useJson<Its>('its.json')
  const stl = useJson<Stl[]>('stl.json')
  const eventos = useJson<Evento[]>('eventos.json')
  const qualidade = useJson<Qualidade[]>('qualidade.json')
  const meta = useJson<Meta>('meta.json')
  const [modeloId, setModeloId] = useState('Ansiedade')
  const [grupoStl, setGrupoStl] = useState<Grupo>('Ansiedade')

  const eixo = useMemo(() => competencias(filtros.anoIni, filtros.anoFim), [filtros.anoIni, filtros.anoFim])
  const anos = useMemo(
    () => Array.from({ length: filtros.anoFim - filtros.anoIni + 1 }, (_, i) => String(filtros.anoIni + i)),
    [filtros.anoIni, filtros.anoFim],
  )
  const faltantes = useMemo(() => setFaltantes(qualidade.data), [qualidade.data])
  const grupos = ordenarGrupos(filtros.grupos)

  // --- Índice anual ---------------------------------------------------------
  const optIndice = useMemo<EChartsOption | null>(() => {
    if (!indices.data) return null
    const m = new Map<string, Indice>()
    for (const r of indices.data) if (r.frequencia === 'anual') m.set(`${r.grupo}|${r.periodo}`, r)
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: {
        trigger: 'axis',
        formatter: (ps: unknown) => {
          const arr = ps as { axisValue: string; marker: string; seriesName: string; value: number | null }[]
          const ano = arr[0]?.axisValue
          const meses = m.get(`${arr[0]?.seriesName}|${ano}`)?.meses
          const aviso = meses && meses < 12 ? `<br/><i>${meses} meses com dados, anualizado</i>` : ''
          return `<b>${ano}</b>${aviso}<br/>` + arr.map((p) => `${p.marker}${p.seriesName}: <b>${fmt1(p.value)}</b>`).join('<br/>')
        },
      },
      xAxis: { type: 'category', data: anos, boundaryGap: false },
      yAxis: { type: 'value', name: 'índice', min: (v: { min: number }) => Math.min(80, Math.floor(v.min / 10) * 10) },
      series: grupos.map<LineSeriesOption>((g, i) => ({
        name: g,
        type: 'line',
        symbol: 'circle',
        symbolSize: 8,
        color: COR_GRUPO[g],
        endLabel: grupos.length <= 4 ? { show: true, formatter: '{a}', color: TINTA.secundaria, fontSize: 12 } : undefined,
        data: anos.map((a) => m.get(`${g}|${a}`)?.indice ?? null),
        markLine:
          i === 0
            ? { silent: true, symbol: 'none', lineStyle: { color: TINTA.eixo, type: 'solid' }, label: { show: false }, data: [{ yAxis: 100 }] }
            : undefined,
      })),
    }
  }, [indices.data, anos, grupos.join()])

  // --- Participação ---------------------------------------------------------
  const optPart = useMemo<EChartsOption | null>(() => {
    if (!part.data) return null
    const m = new Map(part.data.map((r) => [`${r.grupo}|${r.competencia}`, r.pct]))
    const defs = [
      { nome: 'Capítulo F', cor: COR_CAPITULO_F },
      { nome: 'Ansiedade', cor: COR_GRUPO.Ansiedade },
      { nome: 'Depressão', cor: COR_GRUPO['Depressão'] },
    ]
    const series: LineSeriesOption[] = defs.map((d) => ({
      name: d.nome,
      type: 'line',
      color: d.cor,
      data: eixo.map((c) => m.get(`${d.nome}|${c}`) ?? null),
    }))
    series[0].markLine = marcarEventos(eventos.data, eixo)
    series[0].markArea = marcarFaltantes(qualidade.data, eixo)
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis', formatter: tooltipMensal((v) => `${fmt2(v)}%`, faltantes) },
      xAxis: eixoX(eixo),
      yAxis: { type: 'value', name: '% do total', axisLabel: { formatter: (v: number) => `${fmt1(v)}%` } },
      series,
    }
  }, [part.data, eventos.data, qualidade.data, eixo, faltantes])

  // --- ITS ------------------------------------------------------------------
  const modelo = its.data?.modelos.find((m) => m.id === modeloId) ?? its.data?.modelos[0]
  const optIts = useMemo<EChartsOption | null>(() => {
    if (!modelo) return null
    const m = new Map(modelo.pontos.map((p) => [p.competencia, p]))
    const log = modelo.escala === 'log_razao'
    const fmt = log ? fmt2 : fmtInt
    const s = (nome: string, campo: 'observado' | 'ajustado' | 'contrafactual' | 'contrafactual_atestmed', estilo: Partial<LineSeriesOption>): LineSeriesOption => ({
      name: nome,
      type: 'line',
      data: eixo.map((c) => m.get(c)?.[campo] ?? null),
      ...estilo,
    })
    const obs = s('Observado', 'observado', { color: TINTA.muda, lineStyle: { width: 1.5 } })
    obs.markLine = marcarEventos(eventos.data, eixo)
    obs.markArea = marcarFaltantes(qualidade.data, eixo)
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis', formatter: tooltipMensal(fmt, faltantes) },
      xAxis: eixoX(eixo),
      yAxis: {
        type: 'value',
        scale: true,
        name: log ? 'log da razão' : 'concessões/mês',
        axisLabel: { formatter: (v: number) => fmt(v) },
      },
      series: [
        obs,
        s('Ajuste do modelo', 'ajustado', { color: COR_CAPITULO_F }),
        s('Contrafactual sem pandemia e Atestmed', 'contrafactual', { color: COR_GRUPO['Depressão'], lineStyle: { type: 'dashed', width: 2 } }),
        s('Contrafactual sem Atestmed', 'contrafactual_atestmed', { color: COR_GRUPO['Outros F'], lineStyle: { type: 'dotted', width: 2 } }),
      ],
    }
  }, [modelo, eventos.data, qualidade.data, eixo, faltantes])

  // --- STL ------------------------------------------------------------------
  const optStl = useMemo<EChartsOption | null>(() => {
    if (!stl.data) return null
    const m = new Map(stl.data.filter((r) => r.grupo === grupoStl).map((r) => [r.competencia, r]))
    const obs: LineSeriesOption = {
      name: 'Observado',
      type: 'line',
      color: TINTA.muda,
      lineStyle: { width: 1.5 },
      data: eixo.map((c) => m.get(c)?.observado ?? null),
      markArea: marcarFaltantes(qualidade.data, eixo),
    }
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis', formatter: tooltipMensal(fmtInt, faltantes) },
      xAxis: eixoX(eixo),
      yAxis: { type: 'value', scale: true, axisLabel: { formatter: (v: number) => fmtInt(v) } },
      series: [
        obs,
        { name: 'Tendência', type: 'line', color: COR_GRUPO[grupoStl], data: eixo.map((c) => m.get(c)?.tendencia ?? null) },
      ],
    }
  }, [stl.data, grupoStl, qualidade.data, eixo, faltantes])

  if (!optIndice || !optPart) return <p className="carregando">Carregando…</p>

  return (
    <>
      <div className="grade-2">
        <Painel
          titulo="Índice anual por grupo de CID"
          subtitulo={`${meta.data?.base_indice_rotulo ?? ''}. Espécies 31 + 91. Acima da linha cinza = cresceu em relação à base.`}
          nota="Anos com meses faltantes (2018 e 2019) são anualizados pela média mensal."
          tabela={{
            colunas: ['Ano', ...grupos],
            linhas: anos.map((a) => [a, ...grupos.map((g) => fmt1(indices.data?.find((r) => r.frequencia === 'anual' && r.grupo === g && r.periodo === a)?.indice))]),
          }}
        >
          <Chart option={optIndice} rotulo="Índice anual por grupo de CID" />
        </Painel>
        <Painel
          titulo="Participação no total de concessões"
          subtitulo="% das concessões 31 + 91 no mês. Como o Atestmed afeta todas as causas, a razão atenua o efeito administrativo."
          tabela={{
            colunas: ['Competência', 'Capítulo F', 'Ansiedade', 'Depressão'],
            linhas: eixo
              .filter((c) => !faltantes.has(c))
              .map((c) => [fmtMes(c), ...['Capítulo F', 'Ansiedade', 'Depressão'].map((g) => fmt2(part.data?.find((r) => r.competencia === c && r.grupo === g)?.pct)) ]),
          }}
        >
          <Chart option={optPart} rotulo="Participação de F no total ao longo do tempo" />
        </Painel>
      </div>

      <Painel
        titulo="Série temporal interrompida (ITS)"
        subtitulo={
          <>
            Modelo:{' '}
            <select value={modelo?.id} onChange={(e) => setModeloId(e.target.value)}>
              {its.data?.modelos.map((m) => <option key={m.id} value={m.id}>{m.rotulo}</option>)}
            </select>{' '}
            · Intervenções em {Object.values(its.data?.intervencoes ?? {}).map((d) => fmtMes(`${d}-01`)).join(' e ')}
          </>
        }
        nota={<>Modelo exploratório, <b>não estabelece causalidade</b>. Método: {its.data?.metodo}.</>}
      >
        {optIts && <Chart option={optIts} altura={380} rotulo="Série observada, ajuste e contrafactual do ITS" />}
        {modelo && (
          <table className="coef">
            <thead>
              <tr><th>Termo</th><th>Estimativa</th><th>IC 95%</th></tr>
            </thead>
            <tbody>
              {modelo.coeficientes.filter((c) => c.termo !== 'intercepto').map((c) => {
                const sig = c.ic95_inf > 0 || c.ic95_sup < 0
                const f = modelo.escala === 'log_razao' ? (v: number) => v.toFixed(4).replace('.', ',') : fmt1
                return (
                  <tr key={c.termo} className={sig ? '' : 'fraco'}>
                    <td>{c.rotulo}</td>
                    <td>{f(c.estimativa)}</td>
                    <td>[{f(c.ic95_inf)}; {f(c.ic95_sup)}]</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </Painel>

      <Painel
        titulo="Tendência (decomposição STL)"
        subtitulo={
          <>
            Grupo:{' '}
            <select value={grupoStl} onChange={(e) => setGrupoStl(e.target.value as Grupo)}>
              {(['Ansiedade', 'Depressão', 'Outros F', 'Musculoesq. (M)', 'Lesões (S/T)'] as Grupo[]).map((g) => <option key={g}>{g}</option>)}
            </select>{' '}
            · sazonalidade de 12 meses removida
          </>
        }
      >
        {optStl && <Chart option={optStl} altura={300} rotulo="Tendência STL do grupo selecionado" />}
      </Painel>
    </>
  )
}
