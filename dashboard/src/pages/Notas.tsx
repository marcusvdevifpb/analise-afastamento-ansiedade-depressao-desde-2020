import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { Chart } from '../components/Chart'
import { Painel } from '../components/Painel'
import { eixoX, GRADE, marcarFaltantes, setFaltantes, tooltipMensal } from '../components/series'
import { competencias, fmt1, fmtInt, fmtMes, fmtVar } from '../data/format'
import { COR_GRUPO } from '../data/palette'
import type { Evento, Meta, Qualidade, Validacao } from '../data/types'
import { useJson } from '../data/useData'

export function Notas() {
  const meta = useJson<Meta>('meta.json')
  const qualidade = useJson<Qualidade[]>('qualidade.json')
  const eventos = useJson<Evento[]>('eventos.json')
  const validacao = useJson<Validacao[]>('validacao.json')

  const eixo = useMemo(() => competencias(2013, 2025), [])
  const faltantes = useMemo(() => setFaltantes(qualidade.data), [qualidade.data])
  const listaFaltantes = (qualidade.data ?? []).filter((q) => q.faltante).map((q) => fmtMes(q.competencia))

  const opt = useMemo<EChartsOption | null>(() => {
    if (!qualidade.data) return null
    const m = new Map(qualidade.data.map((q) => [q.competencia, q]))
    return {
      grid: GRADE,
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis', formatter: tooltipMensal((v) => `${fmt1(v)}%`, faltantes) },
      xAxis: eixoX(eixo),
      yAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${v}%` } },
      series: [
        { name: '% CID ignorado', type: 'line', color: COR_GRUPO['CID ignorado'], data: eixo.map((c) => m.get(c)?.pct_cid_ignorado ?? null), markArea: marcarFaltantes(qualidade.data, eixo) },
        { name: '% ramo ignorado', type: 'line', color: COR_GRUPO['Outras causas'], data: eixo.map((c) => m.get(c)?.pct_ramo_ignorado ?? null) },
      ],
    }
  }, [qualidade.data, eixo, faltantes])

  return (
    <div className="notas">
      <Painel titulo="Qualidade dos dados por mês" subtitulo="Uma variação brusca indica artefato de registro, não mudança real.">
        {opt && <Chart option={opt} altura={280} rotulo="Percentual de CID e ramo ignorados por mês" />}
      </Painel>

      <div className="grade-2">
        <section className="painel texto">
          <h3>Fontes</h3>
          <ul>
            <li><b>Microdados de benefícios concedidos</b>: Portal de Dados Abertos do INSS (três conjuntos: 2012–2018, mar/2019–2023 e Plano de Dados Abertos jun/2023 em diante).</li>
            <li><b>Validação</b>: Informe de Previdência Social de jul/2025 (dados SINTESE, espécies 31, 32, 91 e 92).</li>
            <li><b>Denominadores</b>: contribuintes ou vínculos por UF (AEPS/RAIS).</li>
            <li><b>Malha</b>: API de malhas do IBGE.</li>
          </ul>
          <h3>Regras</h3>
          <ul>
            <li>Espécies analisadas: 31 (incapacidade temporária previdenciária) e 91 (acidentária).</li>
            <li>Grupos de CID pelos 3 primeiros caracteres: Ansiedade = F41; Depressão = F32/F33; demais F; controles M e S/T; CID vazio = ignorado.</li>
            <li>Base dos índices: <b>{meta.data?.base_indice_rotulo}</b>, os 12 meses imediatamente anteriores à pandemia.</li>
            <li>Pré × pós: média mensal × 12, para que os meses faltantes não contem como zero.</li>
            <li><b>Supressão</b>: {meta.data?.regra_supressao}. No tooltip aparece "&lt; 10". Somas que incluem células suprimidas são limites inferiores.</li>
          </ul>
        </section>
        <section className="painel texto">
          <h3>Limitações</h3>
          <ul>
            <li><b>Meses sem dados</b>: {listaFaltantes.join(', ') || 'nenhum'}. Aparecem como faixa cinza. (A lacuna dez/2018–fev/2019 citada em versões anteriores não existe: o portal publica esses meses.)</li>
            <li><b>Validação 2021</b>: o pipeline conta ~6% a mais que o Informe, concentrado em mar–abr/2021. Hipótese a confirmar: antecipações sem perícia renovadas em 2021 (Lei 14.131/2021) contadas de forma diferente no SINTESE. 2022–2024 batem exatamente.</li>
            <li><b>Quedas pontuais reais</b>: greve do INSS em 2015 (jul–set) e abr/2022; pico em meados de 2020 pela antecipação com atestado.</li>
            <li><b>CID ignorado</b>: varia no tempo, sobretudo na antecipação sem perícia (2020), e pode criar tendências artificiais.</li>
            <li><b>Ramo de atividade</b>: classificação ampla (não é CNAE), com muitos "Ignorado".</li>
            <li><b>Mudanças administrativas</b> (2020, 2022, Atestmed 2023) alteram o volume de todas as causas. As razões F/controle são mais informativas que os absolutos.</li>
            <li><b>Concessões ≠ pessoas</b>: a mesma pessoa pode ter vários benefícios.</li>
            <li>Os números da imprensa (ex.: ~472 mil em 2024) vêm de extrações do Ministério com outros critérios.</li>
            <li>Os modelos (ITS, STL) são <b>descritivos e exploratórios, não causais</b>.</li>
          </ul>
        </section>
      </div>

      <div className="grade-2">
        <Painel titulo="Validação contra o Informe de jul/2025" subtitulo="Diferenças acima de 5% precisam ser investigadas e explicadas.">
          <table className="coef">
            <thead>
              <tr><th>Ano</th><th>Recorte</th><th>Pipeline</th><th>Informe</th><th>Diferença</th></tr>
            </thead>
            <tbody>
              {(validacao.data ?? []).map((v) => (
                <tr key={`${v.ano}${v.recorte}`} className={v.dif_pct == null || Math.abs(v.dif_pct) > 5 ? 'alerta' : ''}>
                  <td>{v.ano}{v.meses_pipeline != null && v.meses_pipeline < 12 ? ` (${v.meses_pipeline} meses)` : ''}</td><td>{v.recorte}</td><td>{fmtInt(v.n_pipeline)}</td><td>{fmtInt(v.n_referencia)}</td><td>{fmtVar(v.dif_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Painel>
        <Painel titulo="Linha do tempo administrativa">
          <table className="coef">
            <thead>
              <tr><th>Data</th><th>Evento</th><th>Status</th></tr>
            </thead>
            <tbody>
              {(eventos.data ?? []).map((e) => (
                <tr key={e.data + e.evento}>
                  <td>{fmtMes(e.data)}</td>
                  <td>{e.evento}<br /><span className="sub">{e.efeito_esperado}</span></td>
                  <td>{e.confirmado ? '✓ conferido' : '⚠ conferir no texto legal'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Painel>
      </div>

      <p className="rodape">
        Gerado em {meta.data ? new Date(meta.data.gerado_em).toLocaleString('pt-BR') : '—'} · pipeline v{meta.data?.versao_pipeline}
        {meta.data?.sintetico ? ' · DADOS SINTÉTICOS' : ''}
      </p>
    </div>
  )
}
