// The adapter for a product that is built as loop/CONTRACT.md says: node apptest/product.mjs <product folder>
// It also shows how small an adapter is when an app keeps things the way its spec tells them. The agreement: README.md.
import { readdirSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { isDeepStrictEqual as same } from 'node:util'

const folder = resolve(process.argv[2], 'commands')
const commands = readdirSync(folder).filter(f => f.endsWith('.mjs')).map(f => f.slice(0, -4))

async function play(t) {
  const state = structuredClone(t.given), events = []
  let made = 0
  const world = {
    state, now: t.now, actor: t.actor, settings: t.settings, lists: t.lists ?? {},
    functions: Object.fromEntries(Object.entries(t.functions ?? {}).map(([name, f]) =>
      [name, (...args) => structuredClone((f.answers.find(([xs]) => same(xs, args)) ?? [args, f.else])[1])])),
    newId: () => `made${++made}`,
    emit: (event, data = {}) => { events.push({ event, with: structuredClone(data) }) },
  }
  const code = (await import(pathToFileURL(join(folder, `${t.when.command}.mjs`)))).default
  const refused = [...new Set(code(world, structuredClone(t.when.inputs)) ?? [])]
  return refused.length ? { refused, state, events } : { state, events }
}

for await (const line of createInterface({ input: process.stdin })) {
  const ask = JSON.parse(line)
  const answer = ask.hello ? { commands, reasons: 'all' } : await play(ask.play).catch(e => ({ crashed: String(e.message) }))
  console.log(JSON.stringify(answer))
}
