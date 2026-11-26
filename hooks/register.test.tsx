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

type Zaznam = { nastaveni: { key: string; value: unknown }[]; procesy: string[][] }

// Nic pod pluginem neběží: tyhle hooky stojí za engine (procesy, nastavení, panel).
function prostredi(on: any, z: Zaznam, panelPy?: (argv: string[]) => { exitCode: number; stdout: string }) {
  on('command.register', () => ({ value: { command: 'nadavky' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.close', () => ({ value: undefined }))
  on('ui.toast', () => ({ value: undefined }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('session.root', () => ({ value: '/p' }))
  on('config.list', () => ({ value: [{ key: 'c-rude.nalada', value: 'klasika – vulgárně při chybách' }] }))
  on('config.set', (_: unknown, e: { key: string; value: unknown }) => {
    z.nastaveni.push({ key: e.key, value: e.value })
    return { value: e.value }
  })
  on('process.run', (_: unknown, e: { argv: string[] }) => {
    z.procesy.push([...e.argv])
    const vystup = panelPy?.(e.argv) ?? {
      exitCode: 0,
      stdout: JSON.stringify(e.argv.includes('ukazka') ? { text: 'Kurva, ukázka.' } : STAV),
    }
    return { value: { ...vystup, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
}

async function otevri($: any) {
  await $.session.start({ cwd: '/p', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'nadavky' })
}

test('příkaz /nadavky otevře panel s metry a tlačítky', async ($, on) => {
  const z: Zaznam = { nastaveni: [], procesy: [] }
  prostredi(on, z)
  await otevri($)
  expect(z.procesy[0]?.slice(1, 3)).toEqual([expect.stringMatching(/scripts\/panel\.py$/), 'stav'])
  expect(z.procesy[0]).toContain('nalada=klasika – vulgárně při chybách')
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    for (const key of ['uloz', 'zavrit', 'cil', 'metry']) expect(await ui.find({ key })).toBeDefined()
    await ui.unmount()
  }
})

test('uložení „všude“ zapíše šest řádků nastavení pluginu', async ($, on) => {
  const z: Zaznam = { nastaveni: [], procesy: [] }
  prostredi(on, z)
  await otevri($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'uloz' })
  expect(z.nastaveni.map(n => n.key)).toEqual([
    'c-rude.nalada', 'c-rude.sprostost', 'c-rude.ironie', 'c-rude.humor', 'c-rude.konverzace', 'c-rude.reakce',
  ])
  expect(z.nastaveni[0]?.value).toBe('klasika – vulgárně při chybách')
  await ui.unmount()
})

test('šipka v panelu změní náladu a označí neuložené', async ($, on) => {
  const z: Zaznam = { nastaveni: [], procesy: [] }
  prostredi(on, z)
  await otevri($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.key({ key: 'right', in: 'metry' })
  expect(await ui.find({ type: 'Text', text: /neuloženo/ })).toBeDefined()
  await ui.press({ key: 'uloz' })
  expect(z.nastaveni[0]?.value).toBe('kamarad – ironie a humor, nadávky jen při chybách')
  await ui.unmount()
})

test('chyba panel.py se ukáže a nic nespadne', async ($, on) => {
  const z: Zaznam = { nastaveni: [], procesy: [] }
  prostredi(on, z, () => ({ exitCode: 1, stdout: JSON.stringify({ chyba: 'python3 nenalezen' }) }))
  await otevri($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: /python3 nenalezen/ })).toBeDefined()
  await ui.unmount()
})

test('úzký terminál nespadne', async ($, on) => {
  const z: Zaznam = { nastaveni: [], procesy: [] }
  prostredi(on, z)
  await otevri($)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal', props: { ...PANE.props, bodyColumns: 50 } })
  expect(await ui.find({ key: 'uloz' })).toBeDefined()
  await ui.unmount()
})
