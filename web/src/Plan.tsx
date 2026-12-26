import { useState } from 'react'
import {
  Blend,
  Captions,
  ChevronDown,
  Copy,
  Download,
  FolderInput,
  Highlighter,
  LetterText,
  ListMusic,
  PencilLine,
  RotateCcw,
  Save,
  ScanSearch,
  Sparkles,
  Sticker,
  SwatchBook,
  TextCursorInput,
  X,
} from 'lucide-react'
import {
  active,
  allSlots,
  blank,
  desc,
  download,
  effective,
  fixed,
  isLocal,
  message,
  presetFor,
  resources,
  share,
  slots,
  type Choice,
  type Resource,
  type Score,
  type Slot,
} from './model'
import { Adjust, Dialog } from './Preview'

const icons = {
  caption: Captions,
  title_in: TextCursorInput,
  focus: ScanSearch,
  transition: Blend,
  filter: SwatchBook,
  emphasis: Highlighter,
  emphasis_in: Sparkles,
  title_out: TextCursorInput,
  font: LetterText,
  effect: Sparkles,
  sticker: Sticker,
}

type Props = {
  score: Score
  setScore: (s: Score) => void
  update: (key: Slot, c?: Choice) => void
  note: string
  setNote: (s: string) => void
  notify: (s: string) => void
  save: () => void
  open: (r: Resource) => void
  showStyles: () => void
  mobile: boolean
  setMobile: (value: boolean) => void
}

export function Plan({
  score,
  setScore,
  update,
  note,
  setNote,
  notify,
  save,
  open,
  showStyles,
  mobile,
  setMobile,
}: Props) {
  const selected = effective(score)
  const [manual, setManual] = useState('')
  const [settings, setSettings] = useState(false)
  const count = allSlots.filter((k) => active(selected[k])).length
  const base = presetFor(score)
  const extras = allSlots.slice(5)
  function row(slot: Slot) {
    const c = selected[slot]
    const r = active(c)
    const Icon = icons[slot]
    const explicit = score.selection[slot]
    const inherited = !explicit && !!base?.selection[slot]
    const filter = slot === 'filter'
    const options = resources.filter(
      (x) => x.slots.includes(slot) && x.verification.status !== 'failed' && !x.retired,
    )
    return (
      <div className="choice" key={slot}>
        <div className="choice-line">
          <Icon />
          <span>{slots[slot]}</span>
          {r && (
            <button className="edit-choice" onClick={() => open(r)} title={'查看或编辑 ' + r.name}>
              {r.name}
            </button>
          )}
          {filter ? (
            <>
              <span className="secondary">{desc(c) ?? '自动'}</span>
              <button
                role="switch"
                aria-label="允许滤镜"
                aria-checked={c?.mode !== 'off'}
                className="switch"
                onClick={() => update(slot, { mode: c?.mode === 'off' ? 'auto' : 'off' })}
              >
                <span />
              </button>
              {explicit && (
                <button
                  className="tiny"
                  aria-label="滤镜恢复继承"
                  title="恢复继承"
                  onClick={() => update(slot)}
                >
                  <RotateCcw />
                </button>
              )}
            </>
          ) : (
            <div className="choose">
              {!r && <span>{desc(c)}</span>}
              {inherited && <small>继承</small>}
              <ChevronDown />
              <select
                aria-label={slots[slot] + '选择'}
                value={!explicit ? 'inherit' : explicit.mode === 'fixed' ? explicit.id : explicit.mode}
                onChange={(e) => {
                  const v = e.target.value
                  update(
                    slot,
                    v === 'inherit' ? undefined : v === 'auto' || v === 'off' ? { mode: v } : fixed(v),
                  )
                }}
              >
                <option value="inherit">
                  恢复继承{base ? ' · ' + desc(base.selection[slot]) : ' · 未设置'}
                </option>
                <option value="auto">自动</option>
                <option value="off">不使用</option>
                {options.map((x) => (
                  <option key={x.id} value={x.id}>
                    指定 · {x.name}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
        {slot === 'focus' && r && (
          <Adjust r={r} only="size" choice={c} change={(choice) => update(slot, choice)} />
        )}
      </div>
    )
  }
  async function copy() {
    let text: string
    try {
      text = message(score, note)
    } catch (e) {
      notify((e as Error).message)
      return
    }
    try {
      await navigator.clipboard.writeText(text)
      notify('已复制方案和本次要求，可粘贴给 Agent')
    } catch {
      setManual(text)
    }
  }
  return (
    <>
      {mobile && <div className="scrim" onClick={() => setMobile(false)} />}
      <aside className={'plan ' + (mobile ? 'show' : '')} aria-label="我的剪辑方案">
        <header>
          <h2>我的剪辑方案</h2>
          <button
            className="muted reset"
            onClick={() => {
              setScore(blank)
              setNote('')
            }}
          >
            <RotateCcw />
            清空
          </button>
          <button className="mobile-only icon" aria-label="收起方案" onClick={() => setMobile(false)}>
            <X />
          </button>
        </header>
        <div className="plan-scroll">
          <div className="plan-title">
            <button onClick={() => setSettings(true)}>
              {score.name}
              <PencilLine />
            </button>
            <button className="muted" onClick={showStyles}>
              {base ? '基础风格 · ' + base.name : '选择基础风格'}
              <ChevronDown />
            </button>
          </div>
          {allSlots.slice(0, 5).map(row)}
          <details className="extras">
            <summary>
              更多设置{' '}
              {extras.some((k) => active(selected[k]))
                ? ' · ' + extras.filter((k) => active(selected[k])).length
                : ''}
              <ChevronDown />
            </summary>
            {extras.map(row)}
          </details>
          <label className="request">
            本次要求 <small>不保存到剪谱</small>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="例如：点击「导出」前，对准按钮停留 1 秒。"
            />
          </label>
        </div>
        <footer>
          <button className="primary" onClick={copy}>
            <Copy />
            复制给 Agent
          </button>
          <div className="actions">
            <button className="outline" onClick={save}>
              <Save />
              保存为剪谱
            </button>
            <button
              className="outline"
              onClick={() => {
                try {
                  download(score)
                } catch (e) {
                  notify((e as Error).message)
                }
              }}
            >
              <Download />
              导出 JSON
            </button>
          </div>
          {isLocal && (
            <button
              className="outline"
              onClick={() =>
                share(score)
                  .then(notify)
                  .catch((e) => notify(e.message))
              }
            >
              <FolderInput />
              写入共享目录
            </button>
          )}
        </footer>
      </aside>
      <footer className="mobile-bar">
        <button onClick={() => setMobile(true)}>
          <ListMusic />
          已选 {count} 项
        </button>
        <button className="primary" onClick={copy}>
          <Copy />
          复制给 Agent
        </button>
      </footer>
      {manual && (
        <Dialog title="手动复制给 Agent" close={() => setManual('')}>
          <p>浏览器未允许写入剪贴板。选中全文后复制即可。</p>
          <textarea
            className="manual"
            readOnly
            aria-label="完整方案"
            value={manual}
            onFocus={(e) => e.target.select()}
          />
          <button
            className="primary"
            onClick={(e) => (e.currentTarget.previousElementSibling as HTMLTextAreaElement).select()}
          >
            选中全文
          </button>
        </Dialog>
      )}
      {settings && (
        <Dialog title="编辑剪谱" close={() => setSettings(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const data = new FormData(e.currentTarget)
              const name = String(data.get('name')).trim()
              if (!name) return
              setScore({
                ...score,
                name,
                rules: String(data.get('rules'))
                  .split('\n')
                  .map((v) => v.trim())
                  .filter(Boolean),
              })
              setSettings(false)
            }}
          >
            <label>
              剪谱名称
              <input name="name" required maxLength={80} defaultValue={score.name} />
            </label>
            <label>
              长期规则 · 每行一条
              <textarea
                name="rules"
                defaultValue={score.rules?.join('\n')}
                placeholder="例如：只在章节切换时使用转场"
              />
            </label>
            {base?.rules.map((s) => (
              <p key={s} className="muted">
                {s}
              </p>
            ))}
            <button className="primary">应用修改</button>
          </form>
        </Dialog>
      )}
    </>
  )
}
