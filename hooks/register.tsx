import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { PanelStav } from '../types'
import { globalniZRadku, proProjekt, proVsude, zHodnot } from './logika'
import type { Cil, Hodnoty, Stav } from '../types'

// Mod c-rude: panel s metry /nadavky. Nadávání samo běží v Python hoocích
// (hooks/hooks.json → "hooks"); tenhle modul je jen nadstavba. Nálady, popisky
// a ukládání projektu počítá scripts/panel.py, tady se jen kreslí a volá.

const PRIKAZ = 'nadavky'
const PANE = 'c-rude'
const TITULEK = 'c-rude · nastavení'

const POCATEK: PanelStav = {
  stav: null, cil: 'vsude', hodnoty: null, ukazka: null, chyba: null,
  neulozeno: false, data: null, projekt: '', globalni: '',
}
// Při změně tvaru PanelStav změň tag: odmítne, co uložila starší verze.
const panel = atom({ plugin: 'c-rude', key: 'panel' } as const, POCATEK, { shape: 'panel-1' })

type Vysledek = { ok: true; json: Record<string, unknown> } | { ok: false; chyba: string }

async function python($: EngineInterface, args: string[]): Promise<Vysledek> {
  try {
    const r = await $.process.run(['python3', `${$.plugin.root}/scripts/panel.py`, ...args])
    let json: unknown = null
    try {
      json = JSON.parse(r.stdout)
    } catch {
      json = null
    }
    if (json && typeof json === 'object' && typeof (json as { chyba?: unknown }).chyba === 'string') {
      return { ok: false, chyba: (json as { chyba: string }).chyba }
    }
    if (r.exitCode !== 0 || !json || typeof json !== 'object') {
      const text = (r.stderr || r.stdout || `panel.py skončil s kódem ${r.exitCode}`).trim()
      return { ok: false, chyba: text.slice(0, 300) }
    }
    return { ok: true, json: json as Record<string, unknown> }
  } catch (e) {
    return { ok: false, chyba: `Nejde spustit python3: ${String(e)}` }
  }
}

async function ukazka($: EngineInterface, h: Hodnoty): Promise<string | null> {
  const r = await python($, ['ukazka', String(h.sprostost), String(h.humor)])
  return r.ok && typeof r.json.text === 'string' ? r.json.text : null
}

async function chyba($: EngineInterface, text: string): Promise<void> {
  await update($, panel, p => ({ ...p, chyba: text }))
}

/** Načte stav z panel.py. Cíl: zadaný, jinak projekt (když má vlastní nastavení), jinak všude. */
async function nacti($: EngineInterface, cil?: Cil): Promise<void> {
  const globalni = globalniZRadku(await $.config.list())
  // Data pluginu a projekt přesně tak, jak je dostávají Python hooky.
  let env: Record<string, string> = {}
  try {
    env = await $.process.hookEnv()
  } catch {
    env = {}
  }
  const data = env.CLAUDE_PLUGIN_DATA || null
  const projekt = env.CLAUDE_PROJECT_DIR || (await $.session.root())
  const r = await python($, ['stav', '--globalni', globalni, ...(data ? ['--data', data] : []), '--projekt', projekt])
  if (!r.ok) return chyba($, r.chyba)
  const stav = r.json as unknown as Stav
  const vybrany: Cil = !stav.ma_data ? 'vsude' : (cil ?? (stav.ma_projekt ? 'projekt' : 'vsude'))
  const hodnoty = zHodnot(stav, vybrany)
  await update($, panel, () => ({
    stav, cil: vybrany, hodnoty, ukazka: null, chyba: null, neulozeno: false, data, projekt, globalni,
  }))
  const u = await ukazka($, hodnoty)
  await update($, panel, p => ({ ...p, ukazka: u }))
}

/** Uloží „všude“ jen řádky, které se mění (každá změna nastavení může plugin znovu načíst). */
async function ulozVsude($: EngineInterface, p: PanelStav): Promise<boolean> {
  if (!p.stav || !p.hodnoty) return false
  const soucasne = new Map((await $.config.list()).map(r => [r.key, r]))
  const zmeny = proVsude(p.hodnoty, p.stav).filter(r => soucasne.get(r.key)?.value !== r.value)
  if (zmeny.length === 0) {
    $.ui.toast('c-rude: není co uložit')
    return true
  }
  const zamcene = zmeny.filter(r => soucasne.get(r.key)?.isLocked)
  if (zamcene.length > 0) {
    await chyba($, `Nastavení ${zamcene.map(r => r.key).join(', ')} je zamčené (spravuje ho někdo jiný).`)
    return false
  }
  for (const radek of zmeny) {
    const v = await $.config.set(radek)
    if (v.deny !== undefined) {
      await chyba($, `Nastavení ${radek.key} se nepodařilo uložit: ${v.deny}`)
      return false
    }
  }
  $.ui.toast('c-rude: uloženo všude')
  return true
}

async function uloz($: EngineInterface): Promise<void> {
  const p = await read($, panel)
  if (!p.stav || !p.hodnoty) return
  try {
    if (p.cil === 'projekt' && p.data) {
      const vrstva = JSON.stringify(proProjekt(p.hodnoty, p.stav))
      const r = await python($, ['uloz-projekt', '--data', p.data, '--projekt', p.projekt, '--globalni', p.globalni, vrstva])
      if (!r.ok) return chyba($, r.chyba)
      $.ui.toast('c-rude: uloženo pro tenhle projekt')
    } else if (!(await ulozVsude($, p))) {
      return
    }
    await nacti($, p.cil)
  } catch (e) {
    await chyba($, `Uložení se nepovedlo: ${String(e)}`)
  }
}

async function zpet($: EngineInterface): Promise<void> {
  const p = await read($, panel)
  if (!p.data || p.cil !== 'projekt') return
  try {
    const r = await python($, ['uloz-projekt', '--data', p.data, '--projekt', p.projekt, '{}'])
    if (!r.ok) return chyba($, r.chyba)
    $.ui.toast('c-rude: projekt zpět na výchozí')
    await nacti($, 'projekt')
  } catch (e) {
    await chyba($, `Nepovedlo se: ${String(e)}`)
  }
}

/** Přepne cíl a znovu načte jeho hodnoty; neuložené změny se zahodí. */
async function prepniCil($: EngineInterface): Promise<void> {
  const p = await read($, panel)
  if (!p.data) return
  try {
    await nacti($, p.cil === 'projekt' ? 'vsude' : 'projekt')
  } catch (e) {
    await chyba($, `Nepovedlo se: ${String(e)}`)
  }
}

async function zavrit($: EngineInterface): Promise<void> {
  await $.ui.close({ id: PANE })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: PRIKAZ,
      description: 'Panel s metry c-rude: nálada, sprostost, ironie, humor, reakce',
    })
    return next(e)
  })

  on('command.run', { command: PRIKAZ }, async $ => {
    try {
      await nacti($)
      await $.ui.open({ id: PANE, title: TITULEK, focus: true })
      return { text: 'Panel c-rude je otevřený: klikni do něj a šipkami nastav, u uloží, q zavře.' }
    } catch (e) {
      return { text: `Panel c-rude se nepodařilo otevřít: ${String(e)}` }
    }
  })

  on('ui.message', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const zprava = e.data as { typ?: unknown; hodnoty?: Hodnoty } | null
    if (zprava?.typ === 'uloz') return void (await uloz($)), {}
    if (zprava?.typ === 'zavrit') return void (await zavrit($)), {}
    if (zprava?.typ === 'cil') return void (await prepniCil($)), {}
    if (zprava?.typ === 'zpet') return void (await zpet($)), {}
    if (!zprava || zprava.typ !== 'zmena' || !zprava.hodnoty) return {}
    const nove = zprava.hodnoty
    const pred = await read($, panel)
    await update($, panel, p => ({ ...p, hodnoty: nove, neulozeno: true }))
    if (!pred.hodnoty || pred.hodnoty.sprostost !== nove.sprostost || pred.hodnoty.humor !== nove.humor) {
      const u = await ukazka($, nove)
      await update($, panel, p => ({ ...p, ukazka: u }))
    }
    const p = await read($, panel)
    return { props: { stav: p.stav, hodnoty: p.hodnoty, ukazka: p.ukazka } }
  })

  on('config.describe', async ($, e, next) => {
    const r = await next(e)
    if (!e.key.startsWith('c-rude.')) return r
    const popis = r.description ? `${r.description} · ` : ''
    return { ...r, description: `${popis}Panel s metry: /nadavky` }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const prvky = $.ui.resolve(e)
    const { Box, Text, Button } = prvky
    const Client = 'Client' in prvky ? prvky.Client : undefined
    const p = await read($, panel)
    const tlacitkoZavrit = <Button key="zavrit" hotkey="q" label="Zavřít" onPress={() => void zavrit($)} />

    if (!p.stav || !p.hodnoty) {
      return (
        <Box flexDirection="column">
          <Text>{p.chyba ? `c-rude: ${p.chyba}` : 'Načítám…'}</Text>
          {tlacitkoZavrit}
        </Box>
      )
    }

    const cilText = p.cil === 'projekt' ? 'tenhle projekt' : 'všude'
    return (
      <Box flexDirection="column">
        <Box gap={2}>
          <Text bold>{`${TITULEK}${p.neulozeno ? ' • neuloženo' : ''}`}</Text>
          <Button
            key="cil"
            plain
            hotkey="c"
            dimColor={!p.data}
            label={`ukládám: ‹ ${cilText} ›`}
            onPress={() => void prepniCil($)}
          />
        </Box>
        {Client ? (
          <Client key="metry" module="./panel.tsx" props={{ stav: p.stav, hodnoty: p.hodnoty, ukazka: p.ukazka }} />
        ) : (
          <Text>Panel s metry umí jen terminál a desktop.</Text>
        )}
        <Box gap={2}>
          <Button key="uloz" hotkey="u" label="Uložit" onPress={() => void uloz($)} />
          {p.cil === 'projekt' && (
            <Button key="zpet" hotkey="z" label="Zpět na výchozí" onPress={() => void zpet($)} />
          )}
          {tlacitkoZavrit}
        </Box>
        {!p.data && <Text dimColor>Bez dat pluginu jde ukládat jen „všude“.</Text>}
        {p.cil === 'vsude' && p.stav.ma_projekt && (
          <Text dimColor>Pozor: tenhle projekt má vlastní nastavení, které „všude“ přebíjí (c přepne na projekt).</Text>
        )}
        {p.chyba && <Text bold>{`Chyba: ${p.chyba}`}</Text>}
        <Text dimColor>Klikni na název řádku, pak ↑↓ řádek · ←→ hodnota · u uložit · q zavřít · c cíl</Text>
      </Box>
    )
  })
}
