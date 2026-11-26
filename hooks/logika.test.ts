import { expect, test } from 'claude-code/testing'

import {
  globalniZRadku,
  metr,
  popisekBezMetru,
  proProjekt,
  proVsude,
  upraveno,
  urovenZKliku,
  zHodnot,
  zmen,
} from './logika'
import { STAV } from './stav-fixture'

test('metr a klik do metru', async () => {
  expect(metr(2, 4)).toBe('█'.repeat(10) + '░'.repeat(10))
  expect(metr(3, 3)).toBe('█'.repeat(20))
  expect(metr(0, 3)).toBe('░'.repeat(20))
  expect([0, 3, 4, 19].map(x => urovenZKliku(x, 4))).toEqual([0, 1, 1, 4])
  // klik na poslední plnou buňku pruhu dá jeho úroveň
  for (const max of [3, 4]) {
    for (let u = 1; u <= max; u++) expect(urovenZKliku(Math.round((20 * u) / max) - 1, max)).toBe(u)
  }
  expect([0, 5, 19].map(x => urovenZKliku(x, 3))).toEqual([0, 1, 3])
  expect(urovenZKliku(99, 4)).toBe(4)
  expect(urovenZKliku(-3, 4)).toBe(0)
})

test('změna nálady nastaví osy profilu, osa se označí jako upravená', async () => {
  let h = zHodnot(STAV, 'vsude')
  expect(h.nalada).toBe('klasika')
  h = zmen(h, 'nalada', 1, STAV)
  expect(h).toMatchObject({ nalada: 'kamarad', sprostost: 2, ironie: 2, humor: 2, konverzace: 'bez-nadavek' })
  expect(upraveno(h, STAV, 'ironie')).toBe(false)
  h = zmen(h, 'ironie', 1, STAV)
  expect(h.ironie).toBe(3)
  expect(upraveno(h, STAV, 'ironie')).toBe(true)
  expect(zmen(h, 'ironie', 1, STAV).ironie).toBe(3)
  expect(zmen(zHodnot(STAV, 'vsude'), 'nalada', -1, STAV).nalada).toBe('slusny')
  expect(zmen(zHodnot(STAV, 'vsude'), 'reakce', -1, STAV).reakce).toBe('vypnuto')
  expect(zmen(zHodnot(STAV, 'vsude'), 'konverzace', 1, STAV).konverzace).toBe('bez-nadavek')
  expect(zmen(zHodnot(STAV, 'vsude'), 'hlas', 1, STAV).hlas).toBe('nahodny')
  expect(zmen(zHodnot(STAV, 'vsude'), 'hlas', -1, STAV).hlas).toBe('filozof')
  expect(upraveno(zmen(zHodnot(STAV, 'vsude'), 'hlas', 1, STAV), STAV, 'hlas')).toBe(false)
})

test('data k uložení', async () => {
  let h = zmen(zHodnot(STAV, 'vsude'), 'nalada', 1, STAV)
  h = zmen(h, 'ironie', 1, STAV)
  expect(proProjekt(h, STAV)).toEqual({ nalada: 'kamarad', ironie: '3', reakce: 'podle-situace', hlas: 'zadny' })
  const vsude = proVsude(h, STAV)
  expect(vsude).toContainEqual({ key: 'c-rude.ironie', value: '▮▮▮ 3 – jedovatá' })
  expect(vsude).toContainEqual({ key: 'c-rude.sprostost', value: 'podle nálady' })
  expect(vsude).toContainEqual({ key: 'c-rude.nalada', value: 'kamarad – ironie a humor, nadávky jen při chybách' })
  expect(vsude).toContainEqual({ key: 'c-rude.reakce', value: 'podle-situace – kajícník nebo parťák' })
  expect(vsude).toContainEqual({ key: 'c-rude.hlas', value: 'zadny – normální čeština' })
  expect(vsude.length).toBe(7)
})

test('popisky a nastavení pluginu', async () => {
  expect(popisekBezMetru(STAV, 'sprostost', 3)).toBe('sprostá (kurva)')
  expect(popisekBezMetru(STAV, 'nalada', 'hospoda')).toBe('sprostě i v řeči')
  expect(popisekBezMetru(STAV, 'hlas', 'ostrava')).toBe('po ostravsku – kaj, šak, fajne, synku')
  expect(
    globalniZRadku([
      { key: 'c-rude.nalada', value: 'hospoda – sprostě i v řeči' },
      { key: 'theme', value: 'dark' },
      { key: 'c-rude.ironie', value: 'podle nálady' },
    ]),
  ).toBe('nalada=hospoda – sprostě i v řeči;ironie=podle nálady')
})
