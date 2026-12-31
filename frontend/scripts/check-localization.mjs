import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'
import ts from 'typescript'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const modules = new Map()
function load(name) {
  if (modules.has(name)) return modules.get(name)
  const source = fs.readFileSync(path.join(root, 'src', `${name}.ts`), 'utf8')
  const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } })
  const exports = {}
  vm.runInNewContext(outputText, { exports, require: (id) => load(id.replace('./', '')) })
  modules.set(name, exports)
  return exports
}
const { japanese } = load('ja')
const { translate, useCopy } = load('i18n')
const fields = (text) => [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort()
for (const [en, ja] of Object.entries(japanese)) {
  assert.ok(ja.trim(), `Empty translation: ${en}`)
  assert.deepEqual(fields(ja), fields(en), `Interpolation mismatch: ${en}`)
}
assert.equal(translate('ja', 'Round {year}', { year: 2030 }), '2030年ラウンド')
assert.equal(translate('en', 'Round {year}', { year: 2030 }), 'Round 2030')
assert.equal(translate('ja', 'Assign {name} to a table', { name: 'Mira {count}' }), 'Mira {count}さんをテーブルに割り当てる')
assert.equal(translate('ja', 'Unknown server message'), 'Unknown server message')
assert.equal(translate('en', 'Session is full.'), 'Session is full.')
assert.equal(translate('ja', 'Session is full.'), 'ルームは満員です。')
assert.equal(useCopy('ja')('createSession'), 'セッション作成')
assert.equal(useCopy('en')('createSession'), 'Create session')

let calls = 0
for (const file of ['App.tsx', 'LocaleProvider.tsx']) {
  const source = fs.readFileSync(path.join(root, 'src', file), 'utf8')
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
  function visit(node) {
    if (ts.isCallExpression(node) && node.expression.getText(tree) === 'tr' && ts.isStringLiteral(node.arguments[0])) {
      const key = node.arguments[0].text
      assert.ok(Object.hasOwn(japanese, key), `Missing Japanese copy: ${key}`)
      calls++
    }
    if (ts.isJsxText(node) && /[A-Za-z]{2}/.test(node.text)) {
      assert.ok(['Fleet Futures', 'English', 'MtCO2e'].includes(node.text.trim()), `Unlocalized JSX: ${node.text.trim()}`)
    }
    ts.forEachChild(node, visit)
  }
  visit(tree)
}
console.log(`Localization checks passed: ${Object.keys(japanese).length} translations, ${calls} literal call sites, matching interpolation fields.`)
