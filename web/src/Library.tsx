import { useRef, useState } from 'react'
import { CopyPlus, Download, Pencil, Plus, Star, Trash2, Upload } from 'lucide-react'
import { blank, download, parseScore, type Library, type Score } from './model'
import { Dialog } from './Preview'

type Props = {
  library: Library
  setLibrary: (l: Library) => void
  current: Score
  apply: (s: Score) => void
  notify: (text: string) => void
  close: () => void
  saving: boolean
}
type Draft = { score: Score; rename?: string; title: string }

export function Scores({ library, setLibrary, current, apply, notify, close, saving }: Props) {
  const { scores, defaultName } = library
  const [draft, setDraft] = useState<Draft | undefined>(
    saving ? { score: current, title: '保存为剪谱' } : undefined,
  )
  const [name, setName] = useState(current.name)
  const [error, setError] = useState('')
  const upload = useRef<HTMLInputElement>(null)
  const existing = scores.find((s) => s.name === name.trim() && s.name !== draft?.rename)
  function edit(next: Draft) {
    setDraft(next)
    setName(next.score.name)
    setError('')
  }
  function persist(next: Library) {
    try {
      setLibrary(next)
      return true
    } catch {
      setError('浏览器无法保存，请允许本地存储或导出 JSON。')
      return false
    }
  }
  function save() {
    if (!draft) return
    try {
      const score = parseScore({ ...draft.score, name: name.trim() })
      const remaining = scores.filter((s) => s.name !== score.name && s.name !== draft.rename)
      const updatedDefault = draft.rename && draft.rename === defaultName ? score.name : defaultName
      if (persist({ scores: [score, ...remaining], defaultName: updatedDefault })) {
        apply(score)
        close()
        notify('已保存在当前浏览器 · ' + score.name)
      }
    } catch (e) {
      setError((e as Error).message)
    }
  }
  return (
    <Dialog title={draft?.title ?? '我的剪谱'} close={close}>
      <p className="muted">保存在此浏览器，换设备时请导出 JSON。本次要求不会随剪谱保存。</p>
      {error && (
        <p role="alert" className="warning">
          {error}
        </p>
      )}
      {draft ? (
        <>
          <label>
            剪谱名称
            <input
              aria-label="剪谱名称"
              autoFocus
              maxLength={80}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          {existing && <p className="warning">已有同名剪谱，改名可另存，或明确替换原版本。</p>}
          <div className="actions">
            <button
              className="outline"
              onClick={() => {
                setDraft(undefined)
                setError('')
              }}
            >
              返回列表
            </button>
            {existing && (
              <button className="outline" onClick={() => setName(name.trim() + ' 副本')}>
                另存
              </button>
            )}
            <button className="primary" disabled={!name.trim()} onClick={save}>
              {existing ? '确认替换' : '保存并使用'}
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="actions">
            <button
              className="outline"
              onClick={() => {
                apply(blank)
                close()
              }}
            >
              <Plus />
              新建
            </button>
            <button className="outline" onClick={() => upload.current?.click()}>
              <Upload />
              导入 JSON
            </button>
            <input
              type="file"
              hidden
              accept=".json"
              ref={upload}
              onChange={async (e) => {
                const file = e.target.files?.[0]
                if (!file) return
                e.target.value = ''
                try {
                  edit({ score: parseScore(JSON.parse(await file.text())), title: '导入剪谱' })
                } catch (e) {
                  setError(e instanceof SyntaxError ? '请提供有效的 JSON 文件' : (e as Error).message)
                }
              }}
            />
          </div>
          {!scores.length && <p>还没有保存的剪谱。加入效果后点「保存为剪谱」，就能在这里再次使用。</p>}
          {scores.map((s) => (
            <div className="saved" key={s.name}>
              <button
                className="tile-name"
                title="使用并编辑"
                onClick={() => {
                  try {
                    apply(parseScore(s))
                    close()
                  } catch (e) {
                    setError((e as Error).message)
                  }
                }}
              >
                {s.name}
              </button>
              <button
                className={'icon ' + (s.name === defaultName ? 'accent' : '')}
                title={s.name === defaultName ? '取消默认' : '设为默认'}
                onClick={() => persist({ scores, defaultName: s.name === defaultName ? undefined : s.name })}
              >
                <Star />
              </button>
              <button
                className="icon"
                title="重命名"
                onClick={() => edit({ score: s, rename: s.name, title: '重命名剪谱' })}
              >
                <Pencil />
              </button>
              <button
                className="icon"
                title="创建副本"
                onClick={() => edit({ score: { ...s, name: s.name + ' 副本' }, title: '复制剪谱' })}
              >
                <CopyPlus />
              </button>
              <button className="icon" title="导出" onClick={() => download(s)}>
                <Download />
              </button>
              <button
                className="icon"
                title="删除"
                onClick={() => {
                  if (confirm('删除「' + s.name + '」？'))
                    persist({
                      scores: scores.filter((v) => v !== s),
                      defaultName: s.name === defaultName ? undefined : defaultName,
                    })
                }}
              >
                <Trash2 />
              </button>
            </div>
          ))}
        </>
      )}
    </Dialog>
  )
}
