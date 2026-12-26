import Ajv from 'ajv/dist/2020.js'
import assert from 'node:assert/strict'
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

process.chdir(fileURLToPath(new URL('../../', import.meta.url)))
const read = (path) => JSON.parse(readFileSync(path, 'utf8'))
const ajv = new Ajv({ strictRequired: false })
const schema = {}
for (const name of ['resource', 'score', 'builtin', 'catalog']) {
  schema[name] = ajv.compile(read('schemas/' + name + '.schema.json'))
}
function check(type, value) {
  const valid = schema[type](value)
  assert(valid, type + ': ' + ajv.errorsText(schema[type].errors))
}
const catalog = read('resources/catalog.json')
const folder = 'presets/built-in/'
const presets = readdirSync(folder)
  .filter((f) => f.endsWith('.json'))
  .sort()
  .map((f) => read(folder + f))
check('catalog', catalog)
assert.deepEqual(
  read('skills/jianying-otio/references/essentials.json'),
  catalog,
  '请运行 python3 tools/sync.py',
)
assert.deepEqual(read('skills/jianying-otio/references/presets.json'), presets, '套装未同步')
const native = catalog.resources.filter((r) => r.implementation === 'native')
assert.equal(native.length, 12)
assert.equal(native.filter((r) => r.direct_rendered).length, 11)
assert.equal(native.find((r) => !r.direct_rendered).comparisons[0].source, 'manual')
const entries = new Map(catalog.resources.map((r) => [r.id, r]))
assert.equal(entries.size, catalog.resources.length)
assert.deepEqual(
  Object.keys(catalog.slots).sort(),
  Object.keys(schema.score.schema.$defs.selection.properties).sort(),
)
function checkPreview(p, id) {
  // Client timestamps reference the original export. The site ships silent excerpts.
  assert(p.end_s > p.start_s, p.file)
  if (p.source === 'local') assert(existsSync(p.file), p.file)
  for (const ext of p.file.endsWith('.jpg') ? ['jpg'] : ['mp4', 'jpg']) {
    const file = 'web/public/previews/' + id + '.' + ext
    assert(existsSync(file), file)
  }
}
for (const r of catalog.resources) {
  checkPreview(r.preview, r.id)
  r.comparisons?.forEach((p, i) => checkPreview(p, r.id + '-' + i))
  if (r.category === 'transition') assert(existsSync('web/public/previews/' + r.id + '-before.mp4'), r.id)
  if (r.implementation === 'native') assert.equal(r.direct_rendered, r.verification.status === 'verified')
  if (r.implementation === 'composite') {
    const base = entries.get(r.recipe.base_id)
    assert(base.direct_rendered && base.keyframe_params && base.plan_alias)
    for (const key of Object.keys(r.params)) assert(key in base.keyframe_params, key)
  }
  for (const p of Object.values(r.params)) assert(p.min <= p.default && p.default <= p.max)
}
for (const image of ['dawn', 'sail', 'wave']) assert(existsSync('web/public/previews/' + image + '.jpg'), image)
const example = read('examples/tutorial/score.json')
assert(presets.some((p) => p.id === example.base_preset))
const starter = read('examples/tutorial/starter.json')
check('score', starter)
check('score', example)
assert(!schema.score({ ...example, hold_s: 1 }))
assert(!schema.score({ ...example, selection: { focus: { mode: 'auto', id: 'FX002' } } }))
assert(!schema.score({ ...example, selection: { caption: { mode: 'fixed' } } }))
assert(!('emphasis' in example.selection))
assert.equal(new Set(presets.map((p) => p.id)).size, presets.length)
for (const preset of presets) {
  check('builtin', preset)
  checkPreview(preset.preview, preset.id)
}
for (const score of [...presets, example, starter]) {
  assert.equal(score.catalog_version, catalog.catalog_version)
  for (const [slot, choice] of Object.entries(score.selection)) {
    if (choice.mode !== 'fixed') continue
    const r = entries.get(choice.id)
    assert(r?.slots.includes(slot) && !r.retired && r.direct_rendered !== false, slot)
    for (const [key, value] of Object.entries(choice.params ?? {})) {
      const p = r.params[key]
      assert(p && p.min <= value && value <= p.max, key)
    }
  }
}
console.log(
  `目录 ${catalog.catalog_version} · ${entries.size} 项资源 · ${presets.length} 套风格 · 随包数据一致`,
)
