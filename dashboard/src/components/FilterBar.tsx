import { ANO_MAX, ANO_MIN, TODOS_GRUPOS, type Filtros } from '../data/filters'
import { COR_GRUPO } from '../data/palette'
import type { Grupo } from '../data/types'

interface Props {
  filtros: Filtros
  atualizar: (p: Partial<Filtros>) => void
}

const anos = Array.from({ length: ANO_MAX - ANO_MIN + 1 }, (_, i) => ANO_MIN + i)

export function FilterBar({ filtros, atualizar }: Props) {
  const alternarGrupo = (g: Grupo) => {
    const tem = filtros.grupos.includes(g)
    if (tem && filtros.grupos.length === 1) return // ao menos um grupo
    atualizar({ grupos: tem ? filtros.grupos.filter((x) => x !== g) : [...filtros.grupos, g] })
  }
  return (
    <div className="filtros" role="group" aria-label="Filtros globais">
      <label>
        De
        <select value={filtros.anoIni} onChange={(e) => {
          const v = Number(e.target.value)
          atualizar({ anoIni: v, anoFim: Math.max(v, filtros.anoFim) })
        }}>
          {anos.map((a) => <option key={a}>{a}</option>)}
        </select>
      </label>
      <label>
        até
        <select value={filtros.anoFim} onChange={(e) => {
          const v = Number(e.target.value)
          atualizar({ anoFim: v, anoIni: Math.min(v, filtros.anoIni) })
        }}>
          {anos.map((a) => <option key={a}>{a}</option>)}
        </select>
      </label>
      <label>
        Espécie
        <select value={filtros.especie} onChange={(e) => atualizar({ especie: e.target.value as Filtros['especie'] })}>
          <option value="ambas">31 + 91</option>
          <option value="31">31 — previdenciário</option>
          <option value="91">91 — acidentário</option>
        </select>
      </label>
      <label>
        Métrica
        <select value={filtros.metrica} onChange={(e) => atualizar({ metrica: e.target.value as Filtros['metrica'] })}>
          <option value="absoluto">Absoluto</option>
          <option value="indice">Índice (base pré-pandemia = 100)</option>
          <option value="taxa">Taxa por 100 mil</option>
        </select>
      </label>
      <div className="chips" aria-label="Grupos de CID">
        {TODOS_GRUPOS.map((g) => {
          const ativo = filtros.grupos.includes(g)
          return (
            <button
              key={g}
              className={`chip ${ativo ? 'ativo' : ''}`}
              aria-pressed={ativo}
              onClick={() => alternarGrupo(g)}
            >
              <span className="bolinha" style={{ background: COR_GRUPO[g] }} />
              {g}
            </button>
          )
        })}
      </div>
    </div>
  )
}
