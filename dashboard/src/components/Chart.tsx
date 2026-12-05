import ReactECharts from 'echarts-for-react'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { TINTA } from '../data/palette'

// Tema ECharts único para todo o dashboard.
echarts.registerTheme('pos', {
  backgroundColor: 'transparent',
  textStyle: { fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif', color: TINTA.secundaria },
  title: { textStyle: { color: TINTA.primaria } },
  legend: { textStyle: { color: TINTA.secundaria, fontSize: 13 }, itemWidth: 14, itemHeight: 8 },
  categoryAxis: {
    axisLine: { lineStyle: { color: TINTA.eixo } },
    axisTick: { show: false },
    axisLabel: { color: TINTA.muda, fontSize: 12 },
    splitLine: { show: false },
  },
  valueAxis: {
    axisLine: { show: false },
    axisLabel: { color: TINTA.muda, fontSize: 12 },
    splitLine: { lineStyle: { color: TINTA.grade, width: 1 } },
  },
  timeAxis: {
    axisLine: { lineStyle: { color: TINTA.eixo } },
    axisLabel: { color: TINTA.muda, fontSize: 12 },
    splitLine: { show: false },
  },
  line: { symbol: 'none', lineStyle: { width: 2 } },
  tooltip: {
    backgroundColor: '#ffffff',
    borderColor: 'rgba(11,11,11,0.10)',
    textStyle: { color: TINTA.primaria, fontSize: 13 },
  },
})

interface Props {
  option: EChartsOption
  altura?: number
  rotulo: string // descrição acessível
}

export function Chart({ option, altura = 360, rotulo }: Props) {
  return (
    <div role="img" aria-label={rotulo}>
      <ReactECharts
        echarts={echarts}
        option={option}
        theme="pos"
        notMerge
        lazyUpdate
        style={{ height: altura, width: '100%' }}
        opts={{ renderer: 'svg' }}
      />
    </div>
  )
}

export { echarts }
