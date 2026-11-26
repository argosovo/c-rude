import type { ClientModule } from 'claude-code'

import { OSY, RADKY, SIRKA_METRU, metr, nastavUroven, popisekBezMetru, upraveno, urovenZKliku, zmen } from './logika'
import type { Hodnoty, Osa, Radek, Stav } from './logika'

// Plocha panelu /nadavky: kreslí řádky s metry, čte šipky a klik myší a každou
// změnu posílá hooks modulu (register.tsx), který drží pravdu a vrací nové props.

type Props = { stav: Stav; hodnoty: Hodnoty; ukazka: string | null }
type Lokalni = { vybrany: number }

const NAZVY: Record<Radek, string> = {
  nalada: 'Nálada', sprostost: 'Sprostost', ironie: 'Ironie', humor: 'Humor', konverzace: 'Konverzace', reakce: 'Reakce',
  hlas: 'Hlas',
}
const SIRKA_NAZVU = 11
const ODSAZENI = 2 + SIRKA_NAZVU // „› “ + název: tady začíná metr nebo ‹ hodnota ›

// Písmena v ploše (po kliknutí do ní dostává klávesnici ona, ne tlačítka panelu).
const PISMENA: Record<string, string> = { u: 'uloz', return: 'uloz', q: 'zavrit', c: 'cil', z: 'zpet' }

const jeOsa = (radek: Radek): radek is Osa => (OSY as readonly string[]).includes(radek)

const Panel: ClientModule<Props, Lokalni> = (props, surface) => {
  const { Box, Text } = surface.elements
  const { stav, hodnoty } = props
  const vybrany = surface.state?.vybrany ?? 0
  const posli = (h: Hodnoty) => surface.post({ typ: 'zmena', hodnoty: h })

  surface.onKey(e => {
    const prikaz = PISMENA[e.key]
    if (prikaz) surface.post({ typ: prikaz })
    else if (e.key === 'up') surface.setState({ vybrany: Math.max(0, vybrany - 1) })
    else if (e.key === 'down') surface.setState({ vybrany: Math.min(RADKY.length - 1, vybrany + 1) })
    else if (e.key === 'left' || e.key === 'right') {
      const radek = RADKY[vybrany]
      if (radek) posli(zmen(hodnoty, radek, e.key === 'left' ? -1 : 1, stav))
    }
  })

  // Klik vybere řádek (a dá ploše klávesnici). Hodnotu mění jen klik do metru
  // nebo přímo na ‹ či ›, ne na název nebo popisek, a jen levým tlačítkem.
  surface.onPointer(e => {
    if (e.type !== 'down' || (e.button !== undefined && e.button !== 'left')) return
    const radek = RADKY[e.y]
    if (!radek) return
    if (e.y !== vybrany) surface.setState({ vybrany: e.y })
    const x = e.x - ODSAZENI
    if (x < 0) return
    if (jeOsa(radek)) {
      if (x < SIRKA_METRU) posli(nastavUroven(hodnoty, radek, urovenZKliku(x, stav.maxima[radek]), stav))
    } else if (x === 0) {
      posli(zmen(hodnoty, radek, -1, stav))
    } else if (x === `‹ ${hodnoty[radek]} `.length) {
      posli(zmen(hodnoty, radek, 1, stav))
    }
  })

  return (
    <Box flexDirection="column">
      {RADKY.map((radek, i) => {
        const hodnota = hodnoty[radek]
        const stred = jeOsa(radek)
          ? `${metr(hodnoty[radek], stav.maxima[radek])} ${hodnota}`
          : `‹ ${hodnota} ›`.padEnd(SIRKA_METRU + 2)
        const hvezda = upraveno(hodnoty, stav, radek) ? ' *' : ''
        const text = `${i === vybrany ? '›' : ' '} ${NAZVY[radek].padEnd(SIRKA_NAZVU)}${stred}  ${popisekBezMetru(stav, radek, hodnota)}${hvezda}`
        return (
          <Text bold={i === vybrany} wrap="truncate-end">
            {text}
          </Text>
        )
      })}
      <Text dimColor wrap="truncate-end">
        {props.ukazka ? `Ukázka: „${props.ukazka}“` : 'Ukázka: (bez nadávek)'}
      </Text>
    </Box>
  )
}

export default Panel
