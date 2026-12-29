// Plays the tests of a story (checker/README.md, "The tests of a story") on a product built as loop/CONTRACT.md says.
//   node play.mjs <product folder> <tests.json> [--was]     prints one line of JSON per failed test, then a line with the counts
//   --was: play only the tests that the code from before the story should fail
import { readFileSync, existsSync } from 'node:fs'
import { resolve, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { isDeepStrictEqual as same } from 'node:util'

const [folder, file, only] = process.argv.slice(2)
const tests = JSON.parse(readFileSync(file)).filter(t => only !== '--was' || t.was)

const orders = xs => xs.length < 2 ? [xs] : xs.flatMap((x, i) => orders(xs.toSpliced(i, 1)).map(r => [x, ...r]))
const own = (o, k) => o && Object.hasOwn(o, k) ? o[k] : undefined        // an id may be "constructor"
const rename = (v, names) => typeof v === 'string' ? own(names, v) ?? v : Array.isArray(v) ? v.map(x => rename(x, names))
  : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [own(names, k) ?? k, rename(x, names)])) : v
const renamed = (then, names) => ({ ...rename(then, names), open: (then.open ?? []).map(x => x.replace(/(?<= )[^.]*/, id => own(names, id) ?? id)) })     // "Note note2.at"

function wrong(then, given, state, why, events) {
  if (then.rejected) {
    const may = new Set([...then.rejected, ...then.or_also ?? []])
    if (!then.rejected.every(r => why.includes(r)) || !why.every(r => may.has(r))) return `refused as [${why}], must be [${then.rejected}]`
    if (events.length) return 'refused, and yet an event was sent'
    return same(state, given) ? null : 'refused, and yet something changed'
  }
  if (why.length) return `refused as [${why}], must be accepted`
  const open = new Set(then.open ?? [])
  for (const kind of new Set([...Object.keys(given), ...Object.keys(state)])) {
    for (const id of new Set([...Object.keys(given[kind] ?? {}), ...Object.keys(state[kind] ?? {}), ...Object.keys(then.after[kind] ?? {})])) {
      const now = own(state[kind], id)
      if (!now) return `${kind} ${id} is not there`
      const must = { ...own(given[kind], id), ...own(then.after[kind], id) }
      if (!own(given[kind], id) && !own(then.after[kind], id)) return `${kind} ${id} should not be made`
      for (const f of new Set([...Object.keys(must), ...Object.keys(now)]))
        if (!open.has(`${kind} ${id}.${f}`) && !same(now[f] ?? null, must[f] ?? null))
          return `${kind} ${id}.${f} is ${JSON.stringify(now[f])}, must be ${JSON.stringify(must[f])}`
    }
  }
  const left = [...then.events ?? events]
  for (const e of events) {
    const i = left.findIndex(m => m.event === e.event && Object.entries(m.with).every(([k, v]) => same(e.with?.[k] ?? null, v)))
    if (i < 0) return `sent ${JSON.stringify(e)}, must send ${JSON.stringify(then.events)}`
    left.splice(i, 1)
  }
  return left.length ? `did not send ${JSON.stringify(left[0])}` : null
}

async function play(t) {
  const path = resolve(join(folder, 'commands', `${t.when.command}.mjs`))
  if (!existsSync(path)) return `there is no command ${t.when.command}`
  const state = structuredClone(t.given), events = []
  let made = 0, misread = null                               // a function that was asked about a text as it was sent
  const world = {
    state, now: t.now, actor: t.actor, settings: structuredClone(t.settings), lists: structuredClone(t.lists ?? {}),
    functions: Object.fromEntries(Object.entries(t.functions ?? {}).map(([name, f]) =>
      [name, (...args) => {
        misread ??= (t.unread ?? []).some(x => args.some(a => same(a, x))) ? name : null
        return structuredClone((f.answers.find(([xs]) => same(xs, args)) ?? [args, f.else])[1])
      }])),
    newId: () => `made${++made}`,
    emit: (event, data = {}) => { events.push({ event, with: structuredClone(data) }) },
  }
  let why
  try {
    why = (await import(pathToFileURL(path))).default(world, structuredClone(t.when.inputs)) ?? []
  } catch (e) { return `crashed: ${e.message}` }
  if (misread) return `${misread}(…) was asked about ${JSON.stringify(t.unread)}: that is the text as it was sent, before it was trimmed or cut`
  why = [...new Set(why)]
  const made_ids = t.then.new ?? []                 // names the product picks itself: try which is which
  let first = null
  for (const order of orders(made_ids)) {
    const said = wrong(renamed(t.then, Object.fromEntries(order.map((n, i) => [n, `made${i + 1}`]))), t.given, state, why, events)
    if (!said) return null
    first ??= said
  }
  return first
}

let failed = 0
for (const t of tests) {
  const said = await play(t)
  if (said) { failed++; console.log(JSON.stringify({ id: t.id, about: t.about, wrong: said })) }
}
console.log(JSON.stringify({ tests: tests.length, failed }))
process.exitCode = failed ? 1 : 0
