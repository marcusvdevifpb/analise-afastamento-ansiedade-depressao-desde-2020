import { useState, type ReactNode } from 'react'

export interface Tabela {
  colunas: string[]
  linhas: (string | number)[][]
}

interface Props {
  titulo: string
  subtitulo?: ReactNode
  nota?: ReactNode
  tabela?: Tabela
  children: ReactNode
}

/** Cartão de gráfico com alternância "ver tabela" (alternativa acessível ao gráfico). */
export function Painel({ titulo, subtitulo, nota, tabela, children }: Props) {
  const [verTabela, setVerTabela] = useState(false)
  return (
    <section className="painel">
      <header className="painel-cab">
        <div>
          <h3>{titulo}</h3>
          {subtitulo && <p className="sub">{subtitulo}</p>}
        </div>
        {tabela && (
          <button className="botao-link" onClick={() => setVerTabela((v) => !v)}>
            {verTabela ? 'Ver gráfico' : 'Ver tabela'}
          </button>
        )}
      </header>
      {verTabela && tabela ? (
        <div className="tabela-wrap">
          <table>
            <thead>
              <tr>{tabela.colunas.map((c) => <th key={c}>{c}</th>)}</tr>
            </thead>
            <tbody>
              {tabela.linhas.map((l, i) => (
                <tr key={i}>{l.map((v, j) => <td key={j}>{v}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        children
      )}
      {nota && <p className="nota">{nota}</p>}
    </section>
  )
}
