import catalog from '../../resources/catalog.json'
import initial from '../../examples/tutorial/starter.json'
import schema from '../../schemas/score.schema.json'
import Ajv from 'ajv/dist/2020'

export const slots = catalog.slots
export type Slot = keyof typeof slots
export type Fixed = { mode: 'fixed'; id: string; params?: Record<string, number> }
export type Choice = Fixed | { mode: 'auto' | 'off' }
export type Selection = Partial<Record<Slot, Choice>>
export type Score = {
  schema_version: number
  catalog_version: string
  name: string
  base_preset?: string
  selection: Selection
  rules?: string[]
}
export type Preview = { file: string; source: string; start_s: number; end_s: number; label?: string }
export type Preset = Score & { id: string; rules: string[]; preview: Preview }
type Parameter = { label: string; default: number; unit: string; min: number; max: number; step: number }
export type Resource = {
  id: string
  name: string
  category: string
  implementation: string
  slots: Slot[]
  tags: string[]
  suitable_for: string[]
  avoid_for: string[]
  recommended_duration_s: number
  preview: Preview
  comparisons?: Preview[]
  verification: { status: string; client: string | null; os: string | null; note: string }
  membership: string
  retired?: boolean
  params: Record<string, Parameter>
}
export const presets = Object.values(
  import.meta.glob<Preset>('../../presets/built-in/*.json', { eager: true, import: 'default' }),
)
export const resources = catalog.resources as unknown as Resource[]
export const lookup = new Map(resources.map((r) => [r.id, r]))
export const allSlots = Object.keys(slots) as Slot[]
export const starter = initial as Score
export const blank: Score = { ...starter, name: '未命名剪谱', selection: {} }
export const version = catalog.catalog_version
export const presetFor = (score: Score) => presets.find((p) => p.id === score.base_preset)
export function effective(score: Score): Selection {
  const merged = { ...presetFor(score)?.selection }
  for (const slot of allSlots) {
    const base = merged[slot]
    const current = score.selection[slot]
    if (!current) continue
    merged[slot] =
      current.mode === 'fixed' && base?.mode === 'fixed' && base.id === current.id
        ? { ...current, params: { ...base.params, ...current.params } }
        : current
  }
  return merged
}
export const active = (choice?: Choice) => (choice?.mode === 'fixed' ? lookup.get(choice.id) : undefined)
export const valueOf = (r: Resource, choice: Choice | undefined, key: string) =>
  (choice?.mode === 'fixed' && choice.id === r.id ? choice.params?.[key] : undefined) ?? r.params[key].default
export const sourceName: Record<string, string> = {
  client_export: '剪映直接导出',
  manual: '手动修正',
  local: '本地合成',
}
export const desc = (c?: Choice) =>
  !c ? '未设置' : c.mode === 'off' ? '不使用' : c.mode === 'auto' ? '自动' : active(c)?.name
export const asset = (id: string, ext = 'jpg') => import.meta.env.BASE_URL + 'previews/' + id + '.' + ext
export const fixed = (id: string): Fixed => ({ mode: 'fixed', id })
export function withChoice(score: Score, slot: Slot, choice?: Choice) {
  const selection = { ...score.selection }
  if (choice) selection[slot] = choice
  else delete selection[slot]
  return { ...score, selection }
}

const validate = new Ajv().compile<Score>(schema)
export function parseScore(value: unknown): Score {
  if (!validate(value)) {
    if (validate.errors?.some((e) => e.instancePath === '/schema_version'))
      throw Error('结构版本不兼容，请更新网页或导入版本 1')
    const e = validate.errors?.[0]
    throw Error(
      `剪谱格式错误：请检查 ${e?.instancePath || '名称、版本及选择'}${e?.keyword === 'required' ? ' 缺少 ' + e.params.missingProperty : ''}`,
    )
  }
  if (value.catalog_version !== version) throw Error('资源目录版本不兼容，请更新目录或导入版本 ' + version)
  if (value.base_preset && !presetFor(value)) throw Error('找不到套装 ' + value.base_preset + '，请重新选择')
  for (const slot of allSlots) {
    const c = value.selection[slot]
    if (c?.mode !== 'fixed') continue
    const r = lookup.get(c.id)
    const label = slots[slot] + ' ' + c.id + '：'
    if (!r) throw Error(label + '未知 ID，请核对目录或重新选择')
    if (r.retired) throw Error(label + '已下架，请替换或跳过')
    if (r.verification.status === 'failed') throw Error(label + r.verification.note + ' 请替换或跳过。')
    if (!r.slots.includes(slot)) throw Error(label + '类别不符，请重新选择')
    for (const [k, v] of Object.entries(c.params ?? {})) {
      const p = r.params[k]
      if (!Object.hasOwn(r.params, k)) throw Error(label + '请移除未知参数 ' + k)
      if (v < p.min || v > p.max) throw Error(label + k + ' 需在 ' + p.min + ' 至 ' + p.max + ' 之间')
    }
  }
  return value
}

export function message(score: Score, note: string) {
  parseScore(score)
  const base = presetFor(score)
  const selected = effective(score)
  const lines = [
    '请用 $jianying-otio 剪辑随附素材，交付可编辑的 OTIOZ、源清单、字幕和引用素材。',
    `方案：${score.name}；结构：${score.schema_version}；资源目录：${score.catalog_version}。`,
  ]
  if (base) lines.push(`基础风格：${base.name}（${base.id}）。`)
  for (const key of allSlots) {
    const c = selected[key]
    if (!c) continue
    const r = active(c)
    const params = r ? Object.keys(r.params).map((k) => k + '=' + valueOf(r, c, k)) : []
    lines.push(slots[key] + '：' + (r ? r.name + '（' + [r.id, ...params].join('，') + '）' : desc(c)) + '。')
  }
  lines.push(
    ...(score.rules ?? []),
    ...(base?.rules ?? []),
    '剪谱 JSON：' + JSON.stringify(score),
    '本次补充：' + note.trim(),
  )
  return lines.join('\n')
}

export function download(score: Score) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(parseScore(score), null, 2) + '\n'], { type: 'application/json' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = score.name + '.json'
  link.click()
  URL.revokeObjectURL(url)
}
export function stored<T>(key: string, fallback: T): T {
  const data = localStorage.getItem('cutscore:' + key)
  return data ? JSON.parse(data) : fallback
}
export function store(key: string, value: unknown) {
  localStorage.setItem('cutscore:' + key, JSON.stringify(value))
}
export type Library = { scores: Score[]; defaultName?: string }
export const isLocal = location.hostname === '127.0.0.1' && location.search === '?local'
export async function share(score: Score, replace = false): Promise<string> {
  const res = await fetch('/api/scores', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ score: parseScore(score), replace }),
  })
  const msg = await res.text()
  if (res.status === 409 && !replace && confirm(msg)) return share(score, true)
  if (!res.ok) throw Error(res.status === 409 ? '未替换共享目录中的剪谱' : msg)
  return msg
}
