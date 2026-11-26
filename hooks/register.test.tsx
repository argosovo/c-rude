import { expect, test } from 'claude-code/testing'

import { STAV } from './stav-fixture'

const PANE = {
  plugin: 'c-rude',
  component: 'Pane',
  requestId: 'c-rude',
  props: {
    title: 'c-rude · nastavení',
    isFocused: true,
    bodyColumns: 80,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 14 },
    view: {},
  },
} as const

// Projekt s vlastním nastavením a s daty pluginu (výchozí cíl je pak „projekt“).
const STAV_PROJEKT = { ...STAV, ma_data: true, ma_projekt: true }

type Zaznam = { nastaveni: { key: string; value: unknown }[]; procesy: string[][] }
type Volby = {
  stav?: unknown
  panelPy?: (argv: string[]) => { exitCode: number; stdout: string }
  radky?: { key: string; value: unknown; isLocked?: boolean }[]
  odmitni?: string
}

// Nic pod pluginem neběží: tyhle hooky stojí za engine (procesy, nastavení, panel).
function prostredi(on: any, z: Zaznam, v: Volby = {}) {
  on('command.register', () => ({ value: { command: 'nadavky' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.close', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('session.root', () => ({ value: '/jinde' }))
  on('process.hookEnv', () => ({ value: { CLAUDE_PLUGIN_DATA: '/data', CLAUDE_PROJECT_DIR: '/p' } }))
  on('config.list', () => ({
    value: v.radky ?? [{ key: 'c-rude.nalada', value: 'klasika – vulgárně při chybách', isLocked: false }],
  }))
  on('config.set', (_: unknown, e: { key: string; value: unknown }) => {
    if (v.odmitni) return { deny: v.odmitni }
    z.nastaveni.push({ key: e.key, value: e.value })
    return { value: e.value }
  })
  on('process.run', (_: unknown, e: { argv: string[] }) => {
    z.procesy.push([...e.argv])
    const vystup = v.panelPy?.(e.argv) ?? {
      exitCode: 0,
      stdout: JSON.stringify(e.argv.includes('ukazka') ? { text: 'Kurva, ukázka.' } : (v.stav ?? STAV)),
    }
    return { value: { ...vystup, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
}

async function spust($: any) {
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'nadavky' })
}

async function otevri($: any) {
  await spust($)
  return $.ui.mount({ ...PANE, surface: 'terminal' })
}

const novy = (): Zaznam => ({ nastaveni: [], procesy: [] })

test('příkaz /nadavky otevře panel s metry a tlačítky; data a projekt z hookEnv', async ($, on) => {
  const z = novy()
  prostredi(on, z)
  await spust($)
  const stav = z.procesy[0] ?? []
  expect(stav.slice(1, 3)).toEqual([expect.stringMatching(/scripts\/panel\.py$/), 'stav'])
  expect(stav).toContain('nalada=klasika – vulgárně při chybách')
  expect(stav.slice(stav.indexOf('--data'), stav.indexOf('--data') + 2)).toEqual(['--data', '/data'])
  expect(stav.slice(stav.indexOf('--projekt'), stav.indexOf('--projekt') + 2)).toEqual(['--projekt', '/p'])
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    for (const key of ['uloz', 'zavrit', 'cil', 'metry']) expect(await ui.find({ key })).toBeDefined()
    await ui.unmount()
  }
})

test('uložení „všude“ zapíše jen změněné řádky', async ($, on) => {
  const z = novy()
  prostredi(on, z)
  const ui = await otevri($)
  await ui.press({ key: 'uloz' })
  expect(z.nastaveni.map(n => n.key)).toEqual([
    'c-rude.sprostost', 'c-rude.ironie', 'c-rude.humor', 'c-rude.konverzace', 'c-rude.reakce', 'c-rude.hlas',
  ])
  await ui.unmount()
})

test('odmítnuté nastavení se ukáže jako chyba', async ($, on) => {
  const z = novy()
  prostredi(on, z, { odmitni: 'spravováno organizací' })
  const ui = await otevri($)
  await ui.press({ key: 'uloz' })
  expect(await ui.find({ type: 'Text', text: /spravováno organizací/ })).toBeDefined()
  await ui.unmount()
})

test('zamčené nastavení se nepřepíše a ukáže se proč', async ($, on) => {
  const z2 = novy()
  const zamcene = { key: 'c-rude.nalada', value: 'klasika – vulgárně při chybách', isLocked: true }
  prostredi(on, z2, { radky: [zamcene] })
  const ui = await otevri($)
  await ui.key({ key: 'right', in: 'metry' })
  await ui.press({ key: 'uloz' })
  expect(z2.nastaveni).toEqual([])
  expect(await ui.find({ type: 'Text', text: /zamčené/ })).toBeDefined()
  await ui.unmount()
})

test('šipka změní náladu, písmena v panelu ukládají a zavírají', async ($, on) => {
  const z = novy()
  prostredi(on, z)
  const ui = await otevri($)
  await ui.key({ key: 'right', in: 'metry' })
  expect(await ui.find({ type: 'Text', text: /neuloženo/ })).toBeDefined()
  await ui.key({ key: 'u', in: 'metry' })
  expect(z.nastaveni[0]).toEqual({ key: 'c-rude.nalada', value: 'kamarad – ironie a humor, nadávky jen při chybách' })
  await ui.unmount()
})

test('klik na název nebo popisek jen vybere řádek, mění jen ‹ › a metr, pravé tlačítko nic', async ($, on) => {
  const z = novy()
  prostredi(on, z)
  const ui = await otevri($)
  await ui.pointer({ type: 'down', x: 4, y: 0, button: 'left', in: 'metry' })      // název Nálada
  await ui.pointer({ type: 'down', x: 45, y: 0, button: 'left', in: 'metry' })     // popisek
  await ui.pointer({ type: 'down', x: 20, y: 2, button: 'right', in: 'metry' })    // pravé tlačítko
  expect(await ui.find({ type: 'Text', text: /neuloženo/ })).toBeUndefined()
  await ui.pointer({ type: 'down', x: 13 + 9, y: 1, button: 'left', in: 'metry' }) // konec pruhu úrovně 2
  await ui.press({ key: 'uloz' })
  expect(z.nastaveni).toContainEqual({ key: 'c-rude.sprostost', value: '▮▮▯▯ 2 – peprná (do prdele, ty vole)' })
  await ui.unmount()
})

test('uložení pro projekt, přepnutí cíle zahodí úpravy, „zpět“ smaže projekt', async ($, on) => {
  const z = novy()
  prostredi(on, z, { stav: STAV_PROJEKT })
  const ui = await otevri($)
  await ui.press({ key: 'uloz' })
  const uloz = z.procesy.find(a => a.includes('uloz-projekt')) ?? []
  expect(uloz.slice(uloz.indexOf('--data'), uloz.indexOf('--data') + 2)).toEqual(['--data', '/data'])
  expect(uloz.slice(uloz.indexOf('--projekt'), uloz.indexOf('--projekt') + 2)).toEqual(['--projekt', '/p'])
  expect(JSON.parse(uloz[uloz.length - 1] ?? '{}')).toMatchObject({ nalada: 'klasika' })

  await ui.key({ key: 'right', in: 'metry' })
  await ui.press({ key: 'cil' })
  expect(await ui.find({ type: 'Text', text: /neuloženo/ })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: /přebíjí/ })).toBeDefined()

  await ui.press({ key: 'cil' })
  await ui.press({ key: 'zpet' })
  expect(z.procesy.some(a => a.includes('uloz-projekt') && a[a.length - 1] === '{}')).toBe(true)
  await ui.unmount()
})

test('chyba panel.py se ukáže a nic nespadne', async ($, on) => {
  const z = novy()
  prostredi(on, z, { panelPy: () => ({ exitCode: 1, stdout: JSON.stringify({ chyba: 'python3 nenalezen' }) }) })
  const ui = await otevri($)
  expect(await ui.find({ type: 'Text', text: /python3 nenalezen/ })).toBeDefined()
  await ui.unmount()
})

test('úzký terminál nespadne', async ($, on) => {
  const z = novy()
  prostredi(on, z)
  await spust($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal', props: { ...PANE.props, bodyColumns: 50 } })
  expect(await ui.find({ key: 'uloz' })).toBeDefined()
  await ui.unmount()
})
