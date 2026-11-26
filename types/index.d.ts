// Kontrakt modu c-rude: typy panelu /nadavky a stav, který drží hooks module.
// Musí být samostatný (žádné importy); hooks/logika.ts typy odsud převezme.

export type Cil = 'projekt' | 'vsude'
export type Osa = 'sprostost' | 'ironie' | 'humor'
export type Radek = 'nalada' | Osa | 'konverzace' | 'reakce' | 'hlas'

export type Hodnoty = {
  nalada: string
  sprostost: number
  ironie: number
  humor: number
  konverzace: string
  reakce: string
  hlas: string
}

export type Profil = { sprostost: number; ironie: number; humor: number; konverzace: string }

export type StavCile = {
  nalada: Profil & { nazev: string }
  zdroje: Record<string, string>
  reakce: string
  zdroj_reakce: string
  hlas: string
  zdroj_hlasu: string
}

/** Výstup `python3 scripts/panel.py stav`. */
export type Stav = {
  projekt: StavCile
  vsude: StavCile
  vrstva_projektu: Record<string, string>
  ma_projekt: boolean
  ma_data: boolean
  profily: Record<string, Profil>
  popisky: Record<string, Record<string, string>>
  podle_nalady: string
  maxima: Record<Osa, number>
  konverzace: string[]
  reakce_moznosti: string[]
  hlas_moznosti: string[]
}

/** Stav panelu v hooks modulu (hooks/register.tsx). */
export type PanelStav = {
  stav: Stav | null
  cil: Cil
  hodnoty: Hodnoty | null
  ukazka: string | null
  chyba: string | null
  neulozeno: boolean
  data: string | null
  projekt: string
  globalni: string
}

declare module 'claude-code' {
  interface PluginState {
    'c-rude': { panel: Shaped<PanelStav> }
  }
}
