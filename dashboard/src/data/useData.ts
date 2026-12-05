import { useEffect, useState } from 'react'

// Cache em memória por arquivo: cada JSON é baixado uma única vez por sessão.
const cache = new Map<string, Promise<unknown>>()

function carregar<T>(arquivo: string): Promise<T> {
  let p = cache.get(arquivo)
  if (!p) {
    // caminho relativo para funcionar no build estático (base './')
    p = fetch(`./data/${arquivo}`).then((r) => {
      if (!r.ok) throw new Error(`${arquivo}: HTTP ${r.status}`)
      return r.json()
    })
    cache.set(arquivo, p)
    p.catch(() => cache.delete(arquivo))
  }
  return p as Promise<T>
}

export interface Estado<T> {
  data: T | undefined
  erro: string | undefined
  carregando: boolean
}

export function useJson<T>(arquivo: string): Estado<T> {
  const [estado, setEstado] = useState<Estado<T>>({ data: undefined, erro: undefined, carregando: true })
  useEffect(() => {
    let vivo = true
    carregar<T>(arquivo)
      .then((data) => vivo && setEstado({ data, erro: undefined, carregando: false }))
      .catch((e: Error) => vivo && setEstado({ data: undefined, erro: e.message, carregando: false }))
    return () => {
      vivo = false
    }
  }, [arquivo])
  return estado
}
