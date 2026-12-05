// Espelha o esquema dos JSONs em public/data (README §6.5/§6.6).
// `n: null` = célula suprimida (1 ≤ n < 10). Nunca tratar como zero.

export type Grupo =
  | 'Ansiedade'
  | 'Depressão'
  | 'Outros F'
  | 'Musculoesq. (M)'
  | 'Lesões (S/T)'
  | 'CID ignorado'
  | 'Outras causas'

export type Especie = '31' | '91'
export type Sexo = 'Feminino' | 'Masculino' | 'Ignorado'
export type FaixaIdade = '<25' | '25-34' | '35-44' | '45-54' | '55+' | 'Ignorada'

export interface SerieMensal {
  competencia: string // AAAA-MM-01
  grupo: Grupo
  especie: Especie
  n: number | null
}

export interface PerfilSexoIdade {
  ano: number
  grupo: Grupo
  sexo: Sexo
  faixa_idade: FaixaIdade
  n: number | null
}

export interface PerfilRamo {
  ano: number
  grupo: Grupo
  ramo: string
  n: number | null
}

export interface UfLinha {
  ano: number
  grupo: Grupo
  uf: string
  regiao: string
  n: number | null
  taxa_100mil: number | null
}

export interface Qualidade {
  competencia: string
  total: number | null
  pct_cid_ignorado: number | null
  pct_ramo_ignorado: number | null
  fonte_conjunto: string | null
  faltante: boolean
}

export interface Evento {
  data: string
  evento: string
  efeito_esperado: string
  confirmado: boolean
}

export interface Meta {
  gerado_em: string
  periodo_min: string
  periodo_max: string
  versao_pipeline: string
  regra_supressao: string
  base_indice: [string, string]
  base_indice_rotulo: string
  periodo_pre: [string, string]
  periodo_pos: [string, string]
  grupos: Grupo[]
  sintetico?: boolean
}

export interface Indice {
  frequencia: 'anual' | 'mensal_mm12'
  periodo: string // "2021" ou "2021-01-01"
  grupo: Grupo
  indice: number | null
  meses: number
}

export interface Participacao {
  competencia: string
  grupo: 'Ansiedade' | 'Depressão' | 'Capítulo F'
  pct: number
}

export interface ItsCoef {
  termo: string
  rotulo: string
  estimativa: number
  ic95_inf: number
  ic95_sup: number
  p?: number
}

export interface ItsPonto {
  competencia: string
  observado: number | null
  ajustado: number
  contrafactual: number | null
  contrafactual_atestmed: number | null
}

export interface ItsModelo {
  id: string
  rotulo: string
  escala: 'nivel' | 'log_razao'
  coeficientes: ItsCoef[]
  pontos: ItsPonto[]
}

export interface Its {
  intervencoes: Record<string, string>
  metodo: string
  modelos: ItsModelo[]
}

export interface Stl {
  competencia: string
  grupo: Grupo
  observado: number | null
  tendencia: number | null
  sazonal: number
  residuo: number | null
}

export interface PerfilVariacao {
  dimensao: 'sexo_idade' | 'ramo' | 'uf'
  categoria: string
  grupo: Grupo
  n_pre: number | null
  n_pos: number | null
  var_pct: number | null
  taxa_pre: number | null
  taxa_pos: number | null
  sexo?: Sexo
  faixa_idade?: FaixaIdade
  regiao?: string
}

export interface Validacao {
  ano: number
  recorte: string
  n_pipeline: number
  n_referencia: number
  dif_pct: number | null
  meses_pipeline?: number
  fonte_referencia: string
}
