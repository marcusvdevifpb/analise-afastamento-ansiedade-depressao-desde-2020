import { useMemo, useState } from 'react'
import type { EChartsOption } from 'echarts'
import { Chart, echarts } from '../components/Chart'
import { Painel } from '../components/Painel'
import type { Filtros } from '../data/filters'
import { fmt1, fmtInt, fmtN, fmtVar } from '../data/format'
import { DIVERGENTE, SEQUENCIAL, TINTA } from '../data/palette'
import type { Grupo, Meta, PerfilVariacao, UfLinha } from '../data/types'
import { useJson } from '../data/useData'

const GRUPOS_FOCO: Grupo[] = ['Ansiedade', 'Depressão', 'Outros F', 'Musculoesq. (M)', 'Lesões (S/T)']
let mapaRegistrado = false

export function Territorio({ filtros }: { filtros: Filtros }) {
  const uf = useJson<UfLinha[]>('uf.json')
  const pv = useJson<PerfilVariacao[]>('perfil_variacao.json')
  const geo = useJson<object>('br_uf.geojson')
  const meta = useJson<Meta>('meta.json')
  const [grupo, setGrupo] = useState<Grupo>('Ansiedade')
  const ano = filtros.anoFim
  const temTaxa = useMemo(() => (uf.data ?? []).some((r) => r.taxa_100mil != null), [uf.data])
  const usarTaxa = filtros.metrica !== 'absoluto' && temTaxa

  if (geo.data && !mapaRegistrado) {
    echarts.registerMap('BR', geo.data as Parameters<typeof echarts.registerMap>[1])
    mapaRegistrado = true
  }

  const mapa = useMemo<EChartsOption | null>(() => {
    if (!uf.data || !geo.data) return null
    const linhas = uf.data.filter((r) => r.ano === ano && r.grupo === grupo)
    const vals = linhas.map((r) => (usarTaxa ? r.taxa_100mil : r.n)).filter((v): v is number => v != null)
    return {
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const { name } = p as { name: string }
          const r = linhas.find((l) => l.uf === name)
          return `<b>${name}</b> (${r?.regiao ?? ''})<br/>Taxa: <b>${fmt1(r?.taxa_100mil)}</b> por 100 mil<br/>Concessões: ${fmtN(r?.n)}`
        },
      },
      visualMap: {
        type: 'continuous',
        min: Math.min(...vals),
        max: Math.max(...vals),
        left: 8,
        bottom: 8,
        text: [usarTaxa ? 'por 100 mil' : 'concessões', ''],
        textStyle: { color: TINTA.secundaria },
        inRange: { color: SEQUENCIAL },
        formatter: (v: unknown) => (usarTaxa ? fmt1(Number(v)) : fmtInt(Number(v))),
        calculable: true,
      },
      series: [
        {
          type: 'map',
          map: 'BR',
          nameProperty: 'uf',
          roam: false,
          itemStyle: { borderColor: '#ffffff', borderWidth: 1 },
          emphasis: { label: { show: true, color: TINTA.primaria }, itemStyle: { areaColor: undefined, borderColor: TINTA.primaria, borderWidth: 1.5 } },
          select: { disabled: true },
          data: linhas.map((r) => ({ name: r.uf, value: (usarTaxa ? r.taxa_100mil : r.n) ?? '-' as const })),
        },
      ],
    }
  }, [uf.data, geo.data, ano, grupo, usarTaxa])

  const ranking = useMemo(() => {
    if (!pv.data) return null
    const linhas = pv.data
      .filter((r) => r.dimensao === 'uf' && r.grupo === grupo)
      .map((r) => ({
        ...r,
        v: r.taxa_pre && r.taxa_pos ? (r.taxa_pos / r.taxa_pre - 1) * 100 : r.var_pct,
      }))
      .sort((a, b) => (a.v ?? -Infinity) - (b.v ?? -Infinity))
    const max = Math.max(10, ...linhas.map((r) => Math.abs(r.v ?? 0)))
    const opt: EChartsOption = {
      grid: { left: 48, right: 64, top: 8, bottom: 24 },
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const r = linhas.find((l) => l.categoria === (p as { name: string }).name)
          return `<b>${r?.categoria}</b> (${r?.regiao})<br/>Variação: <b>${fmtVar(r?.v)}</b><br/>Taxa: ${fmt1(r?.taxa_pre)} → ${fmt1(r?.taxa_pos)}`
        },
      },
      visualMap: { show: false, min: -max, max, dimension: 0, inRange: { color: DIVERGENTE } },
      xAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${v}%` } },
      yAxis: { type: 'category', data: linhas.map((r) => r.categoria), axisTick: { show: false }, axisLabel: { fontSize: 11 } },
      series: [{ type: 'bar', barMaxWidth: 14, data: linhas.map((r) => (r.v == null ? null : Number(r.v.toFixed(1)))), itemStyle: { borderRadius: 4 } }],
    }
    // Agregado por região (soma das médias anuais por UF)
    const reg = new Map<string, { pre: number; pos: number }>()
    for (const r of linhas) {
      if (r.n_pre == null || r.n_pos == null || !r.regiao) continue
      const a = reg.get(r.regiao) ?? { pre: 0, pos: 0 }
      a.pre += r.n_pre
      a.pos += r.n_pos
      reg.set(r.regiao, a)
    }
    const regioes = [...reg.entries()]
      .map(([nome, a]) => ({ nome, ...a, v: (a.pos / a.pre - 1) * 100 }))
      .sort((a, b) => b.v - a.v)
    return { opt, linhas, regioes }
  }, [pv.data, grupo])

  const per = (p?: [string, string]) => (p ? `${p[0].slice(0, 4)}–${p[1].slice(0, 4)}` : '')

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
          titulo={`${usarTaxa ? 'Taxa por 100 mil' : 'Concessões'} por UF — ${grupo}, ${ano}`}
          subtitulo="Ano = 'até' do filtro de período. Denominador: contribuintes/vínculos por UF."
          nota={
            !temTaxa
              ? 'Sem denominadores (data/reference/denominadores.csv): exibindo valores absolutos.'
              : filtros.metrica === 'indice'
                ? 'Índice não se aplica ao mapa: exibindo taxa por 100 mil.'
                : undefined
          }
          tabela={uf.data ? {
            colunas: ['UF', 'Região', 'Concessões', 'Taxa por 100 mil'],
            linhas: uf.data.filter((r) => r.ano === ano && r.grupo === grupo).map((r) => [r.uf, r.regiao, fmtN(r.n), fmt1(r.taxa_100mil)]),
          } : undefined}
        >
          {geo.erro ? (
            <p className="aviso-inline">
              Malha das UFs não encontrada (<code>public/data/br_uf.geojson</code>). Rode <code>make geo</code> para baixá-la do IBGE.
              Os dados continuam disponíveis em "Ver tabela".
            </p>
          ) : mapa ? (
            <Chart option={mapa} altura={480} rotulo={`Mapa coroplético por UF, ${grupo}, ${ano}`} />
          ) : (
            <p className="carregando">Carregando…</p>
          )}
        </Painel>
        <Painel
          titulo={`Variação ${per(meta.data?.periodo_pre)} → ${per(meta.data?.periodo_pos)} por UF`}
          subtitulo={`Variação da ${temTaxa ? 'taxa média anual por 100 mil' : 'média anual de concessões'}. Vermelho = aumento.`}
          tabela={ranking ? {
            colunas: ['UF', 'Região', 'Taxa pré', 'Taxa pós', 'Variação'],
            linhas: [...ranking.linhas].reverse().map((r) => [r.categoria, r.regiao ?? '', fmt1(r.taxa_pre), fmt1(r.taxa_pos), fmtVar(r.v)]),
          } : undefined}
        >
          {ranking && <Chart option={ranking.opt} altura={560} rotulo="Ranking de variação por UF" />}
        </Painel>
      </div>
      {ranking && (
        <Painel titulo="Por região" subtitulo="Soma das médias anuais das UFs (concessões, não taxa).">
          <table className="coef">
            <thead>
              <tr><th>Região</th><th>Média/ano pré</th><th>Média/ano pós</th><th>Variação</th></tr>
            </thead>
            <tbody>
              {ranking.regioes.map((r) => (
                <tr key={r.nome}><td>{r.nome}</td><td>{fmtInt(r.pre)}</td><td>{fmtInt(r.pos)}</td><td>{fmtVar(r.v)}</td></tr>
              ))}
            </tbody>
          </table>
        </Painel>
      )}
    </>
  )
}
