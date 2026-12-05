interface Props {
  rotulo: string
  valor: string
  detalhe?: string
}

export function Kpi({ rotulo, valor, detalhe }: Props) {
  return (
    <div className="kpi">
      <div className="kpi-rotulo">{rotulo}</div>
      <div className="kpi-valor">{valor}</div>
      {detalhe && <div className="kpi-detalhe">{detalhe}</div>}
    </div>
  )
}
