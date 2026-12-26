import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Check, Expand, Heart, Maximize2, Pause, Play, Plus, X } from 'lucide-react'
import {
  active,
  asset,
  fixed,
  slots,
  sourceName,
  valueOf,
  type Choice,
  type Resource,
  type Selection,
  type Slot,
} from './model'

export function Dialog({
  title,
  close,
  children,
  wide = false,
}: {
  title: string
  close: () => void
  children: ReactNode
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      className={wide ? 'wide' : ''}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="dialog-body">
        <header>
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="关闭">
            <X />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  )
}

export function Media({
  id,
  still = false,
  large = false,
}: {
  id: string
  still?: boolean
  large?: boolean
}) {
  const video = useRef<HTMLVideoElement>(null)
  const [playing, setPlaying] = useState(false)
  if (still) return <img className="media" src={asset(id)} alt="" />
  function play() {
    const el = video.current!
    if (!el.getAttribute('src')) el.src = asset(id, 'mp4')
    void el.play().catch(() => setPlaying(false))
  }
  function pause() {
    video.current?.pause()
  }
  return (
    <div
      className="player"
      onPointerEnter={(e) => {
        if (!large && e.pointerType === 'mouse') play()
      }}
      onPointerLeave={(e) => {
        if (!large && e.pointerType === 'mouse') pause()
      }}
    >
      <video
        className="media"
        muted
        loop
        playsInline
        ref={video}
        controls={large}
        preload="none"
        autoPlay={large}
        src={large ? asset(id, 'mp4') : undefined}
        poster={id.endsWith('before') ? undefined : asset(id)}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
      />
      {!large && (
        <button
          className={'play ' + (playing ? 'playing' : '')}
          aria-label={(playing ? '暂停 ' : '播放 ') + id}
          onClick={(e) => {
            e.stopPropagation()
            if (playing) pause()
            else play()
          }}
        >
          {playing ? <Pause /> : <Play />}
        </button>
      )}
    </div>
  )
}

export function Adjust({
  r,
  choice,
  change,
  only,
}: {
  r: Resource
  choice?: Choice
  change: (choice: Choice) => void
  only?: string
}) {
  return (
    <>
      {Object.entries(r.params)
        .filter(([k]) => !only || k === only)
        .map(([key, p]) => {
          const value = valueOf(r, choice, key)
          return (
            <label className="slider" key={key}>
              {p.label}
              <input
                type="range"
                aria-label={r.name + ' · ' + p.label}
                min={p.min}
                max={p.max}
                step={p.step}
                value={value}
                style={{ backgroundSize: ((value - p.min) / (p.max - p.min)) * 100 + '% 100%' }}
                onChange={(e) =>
                  change({
                    mode: 'fixed',
                    id: r.id,
                    params: {
                      ...(choice?.mode === 'fixed' && choice.id === r.id ? choice.params : {}),
                      [key]: Number(e.target.value),
                    },
                  })
                }
              />
              <output>
                {value}
                {p.unit}
              </output>
            </label>
          )
        })}
    </>
  )
}

type Props = {
  r: Resource
  selected: Selection
  update: (slot: Slot, c?: Choice) => void
  open: () => void
  favorite: boolean
  toggleFavorite: () => void
  featured?: boolean
}

export function Tile({ r, selected, update, open, favorite, toggleFavorite, featured }: Props) {
  const taken = r.slots.find((k) => active(selected[k])?.id === r.id)
  const failed = r.verification.status === 'failed' || !!r.retired
  const slot = taken ?? r.slots[0]
  const source = sourceName[r.preview.source]
  const state = r.retired ? '已下架' : failed ? '导出为硬切' : taken ? '已选用' : '加入方案'
  const action = (
    <button
      className={`add ${taken ? 'added' : ''} ${featured ? 'full' : ''}`}
      aria-label={state + ' ' + r.name}
      title={taken ? '移除 ' + r.name : state}
      onClick={() => {
        if (failed) open()
        else update(slot, taken ? { mode: 'off' } : fixed(r.id))
      }}
    >
      {taken ? <Check /> : failed ? <Expand /> : <Plus />}
      {featured && state}
    </button>
  )
  return (
    <article className={featured ? 'feature' : 'tile'}>
      <div className="art" onClick={open}>
        <Media id={r.id} still={r.implementation === 'style'} />
        <span className={'credit ' + (failed ? 'bad' : '')}>{failed ? state : source}</span>
        <button
          className={'like ' + (favorite ? 'liked' : '')}
          aria-label={(favorite ? '取消收藏 ' : '收藏 ') + r.name}
          onClick={(e) => {
            e.stopPropagation()
            toggleFavorite()
          }}
        >
          <Heart />
        </button>
        {featured && (
          <button className="expand" aria-label="放大预览" onClick={open}>
            <Maximize2 />
          </button>
        )}
      </div>
      <div className="tile-info">
        {featured && <span className="kind">组合效果</span>}
        <button className="tile-name" onClick={open}>
          {r.name}
        </button>
        {featured && (
          <>
            <p>{r.suitable_for[0]}</p>
            <div className="spec">
              示例 {r.preview.end_s - r.preview.start_s} 秒
              <span>方案镜径 {valueOf(r, selected[slot], 'size')}</span>
            </div>
          </>
        )}
        <div className="tile-actions">
          {action}
          {featured && (
            <button className="outline" onClick={open}>
              查看详情
            </button>
          )}
        </div>
      </div>
    </article>
  )
}

export function Detail({
  r,
  selected,
  update,
  close,
}: {
  r: Resource
  selected: Selection
  update: Props['update']
  close: () => void
}) {
  const [tab, setTab] = useState('after')
  const [slot, setSlot] = useState(r.slots.find((k) => active(selected[k])?.id === r.id) ?? r.slots[0])
  const [change, setChange] = useState<Choice>()
  const choice = change ?? (active(selected[slot]) === r ? selected[slot]! : fixed(r.id))
  const comparison = r.comparisons?.[Number(tab)]
  const clip = comparison ?? r.preview
  const before = tab === 'before'
  const beforeAssets: Record<string, string> = {
    transition: r.id + '-before',
    caption: 'wave',
    effect: 'sail',
    animation: r.id,
    font: 'dawn',
  }
  const still = before ? r.category !== 'transition' : r.implementation === 'style'
  const id = before ? beforeAssets[r.category] : comparison ? r.id + '-' + tab : r.id
  const failed = r.verification.status === 'failed' || !!r.retired
  return (
    <Dialog title={r.name} close={close} wide>
      <nav className="tabs">
        {[
          ['after', failed ? '直接导出 · 硬切' : '应用后'],
          ['before', '应用前'],
          ...(r.comparisons?.map((p, i) => [String(i), p.label]) ?? []),
        ].map(([key, label]) => (
          <button key={key} className={tab === key ? 'on' : ''} onClick={() => setTab(key!)}>
            {label}
          </button>
        ))}
      </nav>
      <div className="stage">
        <Media key={id} id={id} still={still} large />
      </div>
      <div className="meta">
        {before
          ? r.category === 'animation'
            ? '静态文字对照'
            : '原素材 · 未加效果'
          : sourceName[clip.source] + (still ? '' : ` · ${clip.start_s}–${clip.end_s} 秒`)}
        {' · '}
        {r.verification.status === 'unverified'
          ? '待剪映验证'
          : r.verification.client + ' · ' + r.verification.os}
      </div>
      {r.category === 'font' && <p>上排为默认字体，中排为抖音美好体，下排为优设标题黑。</p>}
      <p>
        {r.suitable_for.join('')} 建议 {r.recommended_duration_s} 秒。避免：{r.avoid_for.join('、')}。
      </p>
      <p className={failed ? 'warning' : 'muted'}>{r.verification.note}</p>
      <div className="meta">
        会员条件：{r.membership === 'unknown' ? '未知' : r.membership}
        {!failed && Object.values(r.params).map((p) => ' · ' + p.label + ' ' + p.min + '–' + p.max + p.unit)}
      </div>
      {!failed && (
        <>
          {r.id === 'FX002' && <p className="muted">移动样片镜径为 0.2。下方调整只写入方案。</p>}
          <Adjust r={r} choice={choice} change={setChange} />
          <div className="actions">
            <select
              aria-label="用途"
              value={slot}
              onChange={(e) => {
                setSlot(e.target.value as Slot)
                setChange(undefined)
              }}
            >
              {r.slots.map((s) => (
                <option value={s} key={s}>
                  {slots[s]}
                </option>
              ))}
            </select>
            <button
              className="primary"
              onClick={() => {
                update(slot, choice)
                close()
              }}
            >
              {active(selected[slot]) === r ? '应用参数' : '加入方案'}
            </button>
          </div>
        </>
      )}
    </Dialog>
  )
}
