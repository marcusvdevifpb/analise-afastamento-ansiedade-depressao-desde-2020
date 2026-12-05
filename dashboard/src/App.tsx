import { FilterBar } from './components/FilterBar'
import { useFiltros, type Aba } from './data/filters'
import type { Meta } from './data/types'
import { useJson } from './data/useData'
import { Comparacao } from './pages/Comparacao'
import { Notas } from './pages/Notas'
import { QuemAfetado } from './pages/QuemAfetado'
import { Territorio } from './pages/Territorio'
import { VisaoGeral } from './pages/VisaoGeral'

const ABAS: { id: Aba; rotulo: string; pergunta?: string }[] = [
  { id: 'visao', rotulo: 'Visão geral' },
  { id: 'comparacao', rotulo: 'Comparação de causas', pergunta: 'F cresceu mais que as outras causas após 2020? Quanto se explica por mudanças administrativas?' },
  { id: 'quem', rotulo: 'Quem foi afetado', pergunta: 'Recortes por sexo, faixa etária e ramo de atividade.' },
  { id: 'territorio', rotulo: 'Território', pergunta: 'Recortes por UF e região, em taxa por 100 mil.' },
  { id: 'notas', rotulo: 'Notas metodológicas' },
]

export default function App() {
  const { filtros, atualizar } = useFiltros()
  const meta = useJson<Meta>('meta.json')
  const aba = ABAS.find((a) => a.id === filtros.aba)!

  return (
    <div className="app">
      {meta.data?.sintetico && (
        <div className="faixa-sintetico" role="alert">
          ⚠ DADOS SINTÉTICOS: valores fictícios gerados para desenvolvimento. Não use para conclusões.
        </div>
      )}
      <header className="topo">
        <h1>Afastamentos por ansiedade e depressão no Brasil</h1>
        <p>Benefícios por incapacidade temporária do INSS (espécies 31 e 91), 2013–2025. O que mudou depois de 2020?</p>
      </header>
      <nav className="abas" role="tablist">
        {ABAS.map((a) => (
          <button
            key={a.id}
            role="tab"
            aria-selected={a.id === filtros.aba}
            className={a.id === filtros.aba ? 'ativa' : ''}
            onClick={() => atualizar({ aba: a.id })}
          >
            {a.rotulo}
          </button>
        ))}
      </nav>
      {filtros.aba !== 'notas' && <FilterBar filtros={filtros} atualizar={atualizar} />}
      {aba.pergunta && <p className="pergunta">{aba.pergunta}</p>}
      <main>
        {filtros.aba === 'visao' && <VisaoGeral filtros={filtros} />}
        {filtros.aba === 'comparacao' && <Comparacao filtros={filtros} />}
        {filtros.aba === 'quem' && <QuemAfetado />}
        {filtros.aba === 'territorio' && <Territorio filtros={filtros} />}
        {filtros.aba === 'notas' && <Notas />}
      </main>
    </div>
  )
}
