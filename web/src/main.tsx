import { useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Blend,
  BookOpen,
  Boxes,
  Captions,
  ChevronDown,
  CircleHelp,
  FolderOpen,
  Heart,
  LayoutGrid,
  LetterText,
  Search,
  Sparkles,
  TextCursorInput,
  X,
} from 'lucide-react'
import {
  allSlots,
  desc,
  effective,
  isLocal,
  parseScore,
  presets,
  resources,
  slots,
  starter,
  store,
  stored,
  version,
  withChoice,
  type Choice,
  type Library,
  type Preset,
  type Resource,
  type Score,
  type Slot,
} from './model'
import { Detail, Dialog, Media, Tile } from './Preview'
import { Plan } from './Plan'
import { Scores } from './Library'
import './styles.css'

const categories = [
  { key: 'all', name: '全部资源', icon: LayoutGrid },
  { key: 'styles', name: '风格套装', icon: Boxes },
  { key: 'likes', name: '我的收藏', icon: Heart },
  { key: 'caption', name: '字幕样式', icon: Captions },
  { key: 'animation', name: '文字动画', icon: TextCursorInput },
  { key: 'font', name: '标题字体', icon: LetterText },
  { key: 'transition', name: '转场', icon: Blend },
  { key: 'effect', name: '画面特效', icon: Sparkles },
]
const statuses = { verified: '已验证', failed: '未生效', unverified: '待验证' }
function App() {
  const [library, setLibrary] = useState(() => stored<Library>('library', { scores: [] }))
  const [score, setScore] = useState<Score>(() => {
    const last = library.scores.find((s) => s.name === library.defaultName)
    return last ?? starter
  })
  const [likes, setLikes] = useState(() => stored<string[]>('favorites', []))
  const [note, setNote] = useState('')
  const [mobile, setMobile] = useState(false)
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('all')
  const [style, setStyle] = useState('')
  const [status, setStatus] = useState('')
  const [detail, setDetail] = useState<Resource>()
  const [switchTo, setSwitchTo] = useState<Preset>()
  const [dialog, setDialog] = useState('')
  const [toast, setToast] = useState('')
  const timer = useRef<number>(0)
  const selected = effective(score)
  const styles = category === 'styles'
  const current = categories.find((c) => c.key === category)!
  const search = query.trim().toLowerCase()
  const visible = resources.filter(
    (r) =>
      (category === 'all' || category === r.category || (category === 'likes' && likes.includes(r.id))) &&
      (!style || r.tags.includes(style)) &&
      (!status || status === r.verification.status) &&
      [r.name, ...r.tags, ...r.suitable_for, r.id].join(' ').toLowerCase().includes(search),
  )
  const hero =
    category === 'all' && !status && !style && !search ? visible.find((r) => r.id === 'FX002') : undefined
  const packs = presets.filter((p) => [p.name, ...p.rules].join(' ').includes(search))
  const issue = (() => {
    try {
      parseScore(score)
    } catch (e) {
      return (e as Error).message
    }
  })()
  function notify(msg: string) {
    setToast(msg)
    clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setToast(''), 3200)
  }
  function update(key: Slot, c?: Choice) {
    setScore((s) => withChoice(s, key, c))
  }
  function navigate(key: string) {
    setCategory(key)
    setStatus('')
    setStyle('')
    setQuery('')
    setMobile(false)
    document.querySelector('main')?.scrollTo(0, 0)
  }
  function usePack(p: Preset) {
    setScore({ ...score, base_preset: p.id })
    setSwitchTo(undefined)
    notify('已应用' + p.name + '，保留单项选择')
  }
  function tile(r: Resource) {
    return (
      <Tile
        key={r.id}
        r={r}
        selected={selected}
        featured={r === hero}
        open={() => setDetail(r)}
        update={update}
        favorite={likes.includes(r.id)}
        toggleFavorite={() => {
          const next = likes.includes(r.id) ? likes.filter((id) => id !== r.id) : [...likes, r.id]
          store('favorites', next)
          setLikes(next)
        }}
      />
    )
  }
  return (
    <>
      <header className="top">
        <button className="brand" onClick={() => navigate('all')}>
          <img src="./mark.svg" alt="" />
          剪谱<span>CutScore</span>
        </button>
        <label className="search">
          <Search />
          <input
            type="search"
            placeholder="搜索效果、用途或场景"
            aria-label="搜索"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              document.querySelector('main')?.scrollTo(0, 0)
            }}
          />
        </label>
        <button className="library-btn" onClick={() => setDialog('library')}>
          <FolderOpen />
          <span>我的剪谱</span>
        </button>
        <button className="icon" aria-label="使用说明" onClick={() => setDialog('help')}>
          <CircleHelp />
        </button>
      </header>
      <div className="workspace">
        <aside className="side">
          <nav>
            {categories.map(({ key, name, icon: Icon }, i) => (
              <div key={key}>
                {i === 3 && <h3>资源分类</h3>}
                <button className={category === key ? 'on' : ''} onClick={() => navigate(key)}>
                  <Icon />
                  {name}
                  {i < 3 && <small>{[resources.length, presets.length, likes.length][i]}</small>}
                </button>
              </div>
            ))}
          </nav>
          <div className="side-bottom">
            <button onClick={() => setDialog('help')}>
              <BookOpen />
              使用指南
            </button>
            <small>
              资源目录 v{version}　{isLocal ? '本地版' : '网页版'}
            </small>
          </div>
        </aside>
        <main>
          <div className="main-head">
            <h1>
              {search ? '搜索结果' : current.name}
              <small>{styles ? packs.length : visible.length}</small>
            </h1>
            {!styles && (
              <div className="filters">
                <label>
                  <select aria-label="风格筛选" value={style} onChange={(e) => setStyle(e.target.value)}>
                    <option value="">全部风格</option>
                    {presets.map((p) => (
                      <option key={p.id}>{p.name}</option>
                    ))}
                  </select>
                  <ChevronDown />
                </label>
                <label>
                  <select aria-label="验证状态" value={status} onChange={(e) => setStatus(e.target.value)}>
                    <option value="">验证状态</option>
                    {Object.entries(statuses).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  <ChevronDown />
                </label>
              </div>
            )}
          </div>
          {issue && <p className="warning">{issue}。请在「我的剪谱」中检查默认剪谱。</p>}
          {styles ? (
            <div className="packs">
              {packs.map((p) => (
                <article key={p.id}>
                  <div className="art">
                    <Media id={p.id} />
                    <span className="credit">本地合成</span>
                  </div>
                  <div>
                    <h2>{p.name}</h2>
                    {p.rules.map((rule) => (
                      <p key={rule}>{rule}</p>
                    ))}
                    <button className="outline" onClick={() => setSwitchTo(p)}>
                      查看并应用
                    </button>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <>
              {hero && tile(hero)}
              <div className="grid">{visible.filter((r) => r !== hero).map(tile)}</div>
            </>
          )}
          {!(styles ? packs : visible).length && (
            <div className="empty">
              <h2>{category === 'likes' && !likes.length ? '还没有收藏' : '没有匹配的资源'}</h2>
              <button className="outline" onClick={() => navigate('all')}>
                查看全部资源
              </button>
            </div>
          )}
        </main>
        <Plan
          score={score}
          setScore={setScore}
          update={update}
          note={note}
          setNote={setNote}
          notify={notify}
          save={() => setDialog('save')}
          open={setDetail}
          showStyles={() => navigate('styles')}
          mobile={mobile}
          setMobile={setMobile}
        />
      </div>
      {detail && <Detail r={detail} selected={selected} update={update} close={() => setDetail(undefined)} />}
      {switchTo && (
        <Dialog title={'应用' + switchTo.name} close={() => setSwitchTo(undefined)}>
          <p>保留单项选择，未设置的项目跟随新套装。</p>
          <div className="diff">
            <strong>用途</strong>
            <strong>当前</strong>
            <strong>套装建议</strong>
            <strong>应用后</strong>
          </div>
          {allSlots
            .filter((k) => selected[k] || switchTo.selection[k])
            .map((k) => {
              const c = score.selection[k] ?? switchTo.selection[k]
              return (
                <div className="diff" key={k}>
                  <span>{slots[k]}</span>
                  <span>{desc(selected[k])}</span>
                  <span>{desc(switchTo.selection[k])}</span>
                  <span className={score.selection[k] ? 'accent' : ''}>
                    {desc(c)} {score.selection[k] ? '· 保留' : ''}
                  </span>
                </div>
              )
            })}
          <button className="primary" onClick={() => usePack(switchTo)}>
            确认应用
          </button>
        </Dialog>
      )}
      {(dialog === 'library' || dialog === 'save') && (
        <Scores
          library={library}
          current={score}
          saving={dialog === 'save'}
          notify={notify}
          setLibrary={(l) => {
            store('library', l)
            setLibrary(l)
          }}
          apply={(s) => {
            setScore(s)
            if (dialog === 'library') setNote('')
          }}
          close={() => setDialog('')}
        />
      )}
      {dialog === 'help' && (
        <Dialog title="从剪谱到剪映" close={() => setDialog('')}>
          <p>先悬停或点按播放。点名称可放大、对照原片，或编辑参数。绿色勾表示已选中，再点一次即可禁用。</p>
          <p>
            想换套装，先看差异。选择「自动」允许 Agent
            不用该效果；「恢复继承」跟随基础风格。清空后可从零开始。
          </p>
          <p>
            填写本次要求，复制给装有 jianying-otio 的 Agent，同时附上素材。拿到 OTIOZ
            后，在剪映专业版首页选择「导入外部剪映草稿」。
          </p>
          <p>
            剪谱只保存长期设置。
            {isLocal
              ? '写入共享目录后，可让同一台电脑上的 Skill 按名称读取。'
              : '需要跨设备复用时，请导出 JSON。'}
          </p>
        </Dialog>
      )}
      {toast && (
        <div className="toast" role="status">
          {toast}
          <button onClick={() => setToast('')}>
            <X />
          </button>
        </div>
      )}
    </>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
