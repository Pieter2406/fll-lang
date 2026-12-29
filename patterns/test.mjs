// Runs the "## Test" of every pattern on its own JavaScript example, and checks that each file has all its parts.
//   node patterns/test.mjs
import { readdirSync, readFileSync } from 'node:fs'
import { deepStrictEqual } from 'node:assert'

const dir = new URL('.', import.meta.url)
let failed = 0
const files = readdirSync(dir).filter((f) => f.endsWith('.md') && f !== 'README.md')
for (const f of files) {
  const text = readFileSync(new URL(f, dir), 'utf8')
  const block = (lang) => text.match(new RegExp('```' + lang + '\\n([\\s\\S]*?)\\n```'))?.[1]
  try {
    for (const part of ['What must hold', 'Steps', 'Checks', 'JavaScript', 'Test']) if (!text.includes(`\n## ${part}\n`)) throw new Error(`no "${part}"`)
    if (/^status: construct$/m.test(text)) for (const part of ['Python', 'Racket']) if (!text.includes(`\n## ${part}\n`)) throw new Error(`no "${part}"`)
    if (!/^status: construct$/m.test(text) && !text.includes('\n## Ask\n')) throw new Error('no "Ask"')
    if (text.match(/^id: (.*)$/m)[1] + '.md' !== f) throw new Error('the id is not the name of the file')
    let ran = 0
    new Function('equal', block('js test').replace('CODE', () => block('js')))((a, b) => { ran++; deepStrictEqual(a, b) })
    if (!ran) throw new Error('nothing was checked')
  } catch (e) { failed++; console.log(`${f}: ${e.message}`) }
}
console.log(`${files.length} patterns, ${failed} failed`)
process.exit(failed ? 1 : 0)
