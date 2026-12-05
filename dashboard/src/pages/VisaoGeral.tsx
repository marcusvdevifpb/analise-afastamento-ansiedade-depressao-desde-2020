import { useMemo } from 'react'
import type { EChartsOption, LineSeriesOption } from 'echarts'
import { Chart } from '../components/Chart'
import { Kpi } from '../components/Kpi'
import { Painel } from '../components/Painel'
import { eixoX, GRADE, marcarEventos, marcarFaltantes, setFaltantes, tooltipMensal } from '../components/series'
import { porMesGrupo, somaAno } from '../data/agg'
import { ordenarGrupos, type Filtros } from '../data/filters'
import { competencias, fmt1, fmtInt, fmtMes, fmtN, fmtPct, fmtVar } from '../data/format'
import { COR_GRUPO } from '../data/palette'
import type { Evento, Grupo, Indice, Meta, Qualidade, SerieMensal } from '../data/types'
import { useJson } from '../data/useData'

const F: Grupo[] = ['Ansiedade', 'Depressão', 'Outros F']
const ALVO: Grupo[] = ['Ansiedade', 'Depressão']

export function VisaoGeral({ filtros }: { filtros: Filtros }) {
  const serie = useJson<SerieMensal[]>('serie_mensal.json')
  const eventos = useJson<Evento[]>('eventos.json')
  const qualidade = useJson<Qualidade[]>('qualidade.json')
  const indices = useJson<Indice[]>('indices.json')
  const meta = useJson<Meta>('meta.json')

  const mapa = useMemo(() => (serie.data ? porMesGrupo(serie.data, filtros.especie) : undefined), [serie.data, filtros.especie])
  const eixo = useMemo(() => competencias(filtros.anoIni, filtros.anoFim), [filtros.anoIni, filtros.anoFim])
  const grupos = ordenarGrupos(filtros.grupos)
  const faltantes = useMemo(() => setFaltantes(qualidade.data), [qualidade.data])
  const usarIndice = filtros.metrica === 'indice'

  const kpis = useMemo(() => {
    if (!mapa || !meta.data) return null
    const ano = filtros.anoFim
    const atual = somaAno(mapa, ano, ALVO)
    const [b0, b1] = meta.data.base_indice
    let base = 0
    for (const [c, m] of mapa) {
      const am = c.slice(0, 7)
      if (am >= b0 && am <= b1) for (const g of ALVO) base += m.get(g) ?? 0
    }
    const anualizado = atual.meses ? (atual.soma * 12) / atual.meses : 0
    const todos = somaAno(mapa, ano, [...F, 'Musculoesq. (M)', 'Lesões (S/T)', 'CID ignorado', 'Outras causas'])
    const fAno = somaAno(mapa, ano, F)
    const ign = somaAno(mapa, ano, ['CID ignorado'])
    return {
      ano,
      meses: atual.meses,
      total: atual.soma,
      varBase: base ? (anualizado / base - 1) * 100 : null,
      partF: todos.soma ? (fAno.soma / todos.soma) * 100 : null,
      pctIgn: todos.soma ? (ign.soma / todos.soma) * 100 : null,
    }
  }, [mapa, meta.data, filtros.anoFim])

  const option = useMemo<EChartsOption | null>(() => {
    if (!mapa) return null
    let series: LineSeriesOption[]
    if (usarIndice) {
      if (!indices.data) return null
      const idx = new Map<string, number | null>()
      for (const r of indices.data) if (r.frequencia === 'mensal_mm12') idx.set(`${r.grupo}|${r.periodo}`, r.indice)
      series = grupos.map((g) => ({
        name: g,
        type: 'line',
        connectNulls: false,
        color: COR_GRUPO[g],
        data: eixo.map((c) => idx.get(`${g}|${c}`) ?? null),
      }))
    } else {
      series = grupos.map((g) => ({
        name: g,
        type: 'line',
        connectNulls: false,
        color: COR_GRUPO[g],
        data: eixo.map((c) => (mapa.get(c)?.has(g) ? mapa.get(c)!.get(g)! : null)),
      }))
    }
    if (series.length) {
      series[0].markLine = marcarEventos(eventos.data, eixo)
      series[0].markArea = marcarFaltantes(qualidade.data, eixo)
    }
    const fmt = usarIndice ? fmt1 : fmtInt
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis', formatter: tooltipMensal(fmt, faltantes) },
      xAxis: eixoX(eixo),
      yAxis: { type: 'value', name: usarIndice ? 'índice' : 'concessões/mês', nameTextStyle: { align: 'left' }, axisLabel: { formatter: (v: number) => fmtInt(v) } },
      series,
    }
  }, [mapa, indices.data, eventos.data, qualidade.data, grupos.join(), eixo, usarIndice, faltantes])

  if (serie.erro) return <p className="erro">Erro ao carregar dados: {serie.erro}</p>
  if (!option || !kpis) return <p className="carregando">Carregando…</p>

  const tabela = {
    colunas: ['Competência', ...grupos],
    linhas: eixo.map((c) => [fmtMes(c), ...grupos.map((g) => (faltantes.has(c) ? 'sem dados' : fmtN(mapa?.get(c)?.get(g))))]),
  }

  return (
    <>
      <div className="kpis">
        <Kpi
          rotulo={`Ansiedade + depressão em ${kpis.ano}`}
          valor={fmtInt(kpis.total)}
          detalhe={kpis.meses < 12 ? `${kpis.meses} meses com dados` : 'concessões (F41, F32, F33)'}
        />
        <Kpi
          rotulo={`Variação contra ${meta.data?.base_indice_rotulo.replace(' = 100', '')}`}
          valor={fmtVar(kpis.varBase)}
          detalhe="12 meses, anualizado se o ano estiver incompleto"
        />
        <Kpi rotulo={`Capítulo F no total em ${kpis.ano}`} valor={fmtPct(kpis.partF)} detalhe="das concessões 31/91" />
        <Kpi rotulo={`CID ignorado em ${kpis.ano}`} valor={fmtPct(kpis.pctIgn)} detalhe="das concessões 31/91" />
      </div>
      <Painel
        titulo={usarIndice ? 'Índice de concessões (soma móvel de 12 meses)' : 'Concessões mensais por grupo de CID'}
        subtitulo={
          usarIndice
            ? `${meta.data?.base_indice_rotulo}. O índice usa as espécies 31 + 91, sem filtro de espécie.`
            : `Espécie: ${filtros.especie === 'ambas' ? '31 + 91' : filtros.especie}. Linhas tracejadas: eventos administrativos. Faixa cinza: meses sem microdados.`
        }
        nota={
          filtros.metrica === 'taxa'
            ? 'A taxa por 100 mil só existe por UF (aba Território). Aqui são exibidos valores absolutos.'
            : undefined
        }
        tabela={tabela}
      >
        <Chart option={option} altura={420} rotulo="Série mensal de concessões por grupo de CID" />
      </Painel>
    </>
  )
}
