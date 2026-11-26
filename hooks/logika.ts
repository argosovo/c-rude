// Čistá logika panelu /nadavky: bez API Claude Code, aby šla testovat samostatně.
// Nálady, popisky ani pravidla tu nejsou napevno – všechno je ve `Stav`, který
// vrací `python3 scripts/panel.py stav` (jediný zdroj pravdy).

export type Cil = 'projekt' | 'vsude'
export type Osa = 'sprostost' | 'ironie' | 'humor'
export type Radek = 'nalada' | Osa | 'konverzace' | 'reakce'
export const RADKY: readonly Radek[] = ['nalada', 'sprostost', 'ironie', 'humor', 'konverzace', 'reakce']
export const OSY: readonly Osa[] = ['sprostost', 'ironie', 'humor']
export const SIRKA_METRU = 20

export type Hodnoty = {
  nalada: string
  sprostost: number
  ironie: number
  humor: number
  konverzace: string
  reakce: string
}

export type Profil = { sprostost: number; ironie: number; humor: number; konverzace: string }

export type StavCile = {
  nalada: Profil & { nazev: string }
  zdroje: Record<string, string>
  reakce: string
  zdroj_reakce: string
}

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
}

export function zHodnot(stav: Stav, cil: Cil): Hodnoty {
  const c = stav[cil]
  return {
    nalada: c.nalada.nazev,
    sprostost: c.nalada.sprostost,
    ironie: c.nalada.ironie,
    humor: c.nalada.humor,
    konverzace: c.nalada.konverzace,
    reakce: c.reakce,
  }
}

function dalsi(seznam: readonly string[], aktualni: string, smer: -1 | 1): string {
  if (seznam.length === 0) return aktualni
  const i = seznam.indexOf(aktualni)
  const j = i < 0 ? 0 : (i + smer + seznam.length) % seznam.length
  return seznam[j] ?? aktualni
}

function sProfilem(h: Hodnoty, nalada: string, stav: Stav): Hodnoty {
  const p = stav.profily[nalada]
  return p ? { ...h, nalada, ...p } : { ...h, nalada }
}

export function zmen(h: Hodnoty, radek: Radek, smer: -1 | 1, stav: Stav): Hodnoty {
  switch (radek) {
    case 'nalada':
      return sProfilem(h, dalsi(Object.keys(stav.profily), h.nalada, smer), stav)
    case 'konverzace':
      return { ...h, konverzace: dalsi(stav.konverzace, h.konverzace, smer) }
    case 'reakce':
      return { ...h, reakce: dalsi(stav.reakce_moznosti, h.reakce, smer) }
    default:
      return nastavUroven(h, radek, h[radek] + smer, stav)
  }
}

export function nastavUroven(h: Hodnoty, osa: Osa, uroven: number, stav: Stav): Hodnoty {
  const maximum = stav.maxima[osa]
  return { ...h, [osa]: Math.max(0, Math.min(maximum, Math.round(uroven))) }
}

export function urovenZKliku(x: number, maximum: number, sirka: number = SIRKA_METRU): number {
  const uroven = Math.floor((x * (maximum + 1)) / sirka)
  return Math.max(0, Math.min(maximum, uroven))
}

export function metr(uroven: number, maximum: number, sirka: number = SIRKA_METRU): string {
  const plne = maximum > 0 ? Math.round((sirka * uroven) / maximum) : 0
  return '█'.repeat(plne) + '░'.repeat(sirka - plne)
}

export function upraveno(h: Hodnoty, stav: Stav, radek: Radek): boolean {
  const p = stav.profily[h.nalada]
  if (!p || radek === 'nalada' || radek === 'reakce') return false
  return h[radek] !== p[radek]
}

export function popisekBezMetru(stav: Stav, klic: Radek, hodnota: string | number): string {
  const popisek = stav.popisky[klic]?.[String(hodnota)]
  if (!popisek) return String(hodnota)
  const i = popisek.indexOf(' – ')
  return i < 0 ? popisek : popisek.slice(i + 3)
}

/** Vrstva projektu: nálada, osy jen tam, kde se liší od profilu, a reakce. */
export function proProjekt(h: Hodnoty, stav: Stav): Record<string, string> {
  const vrstva: Record<string, string> = { nalada: h.nalada }
  for (const radek of [...OSY, 'konverzace'] as const) {
    if (upraveno(h, stav, radek)) vrstva[radek] = String(h[radek])
  }
  vrstva.reakce = h.reakce
  return vrstva
}

/** Řádky nastavení pluginu (`c-rude.<pole>`) s hodnotami jako v menu. */
export function proVsude(h: Hodnoty, stav: Stav): { key: string; value: string }[] {
  const popisek = (klic: string, hodnota: string | number) => stav.popisky[klic]?.[String(hodnota)] ?? String(hodnota)
  const radky = [{ key: 'c-rude.nalada', value: popisek('nalada', h.nalada) }]
  for (const radek of [...OSY, 'konverzace'] as const) {
    radky.push({
      key: `c-rude.${radek}`,
      value: upraveno(h, stav, radek) ? popisek(radek, h[radek]) : stav.podle_nalady,
    })
  }
  radky.push({ key: 'c-rude.reakce', value: popisek('reakce', h.reakce) })
  return radky
}

/** Nastavení pluginu z `$.config.list()` jako `--globalni` pro panel.py. */
export function globalniZRadku(radky: readonly { key: string; value: unknown }[]): string {
  return radky
    .filter(r => r.key.startsWith('c-rude.') && typeof r.value === 'string')
    .map(r => `${r.key.slice('c-rude.'.length)}=${r.value as string}`)
    .join(';')
}

/**
 * Data pluginu z kořene pluginu: …/plugins/cache/<marketplace>/<plugin>/<verze>
 * → …/plugins/data/<plugin>-<marketplace>. Jinak (vývoj přes --plugin-dir) null.
 */
export function datovaSlozka(root: string): string | null {
  const m = /^(.*)\/plugins\/cache\/([^/]+)\/([^/]+)\/[^/]+\/?$/.exec(root)
  if (!m) return null
  const [, zaklad, marketplace, plugin] = m
  return `${zaklad}/plugins/data/${plugin}-${marketplace}`
}
