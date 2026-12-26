// Extract silent evidence excerpts. Local caption proofs are rendered separately.
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

process.chdir(fileURLToPath(new URL('../../', import.meta.url)))
const { resources } = JSON.parse(readFileSync('resources/catalog.json'))
const dir = 'web/public/previews/'
const run = (...args) => execFileSync('ffmpeg', ['-v', 'error', '-y', ...args])
const encode = ['-an', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
const cover = {
  A001: 1.45,
  A002: 0.48,
  A003: 1.65,
  A004: 0.75,
  TR001: 0.85,
  TR003: 0.84,
  TR002: 1.06,
  FX002: 1.42,
}

function excerpt(id, { file, start_s, end_s }) {
  run(
    '-ss',
    String(start_s),
    '-i',
    file,
    '-t',
    String(end_s - start_s),
    '-vf',
    'scale=960:540',
    ...encode,
    dir + id + '.mp4',
  )
  run(
    '-ss',
    String(cover[id] ?? (end_s - start_s) / 2),
    '-i',
    dir + id + '.mp4',
    '-frames:v',
    '1',
    '-q:v',
    '2',
    dir + id + '.jpg',
  )
}

for (const r of resources) {
  if (r.implementation === 'style') continue
  excerpt(r.id, r.preview)
  r.comparisons?.forEach((p, i) => excerpt(r.id + '-' + i, p))
}
for (const bg of ['sail', 'dawn', 'wave']) {
  run('-i', 'examples/media/' + bg + '.png', '-vf', 'scale=960:540', '-q:v', '2', dir + bg + '.jpg')
}
const clips = JSON.parse(readFileSync('examples/native12.json')).tracks[0].clips
for (const r of resources.filter((r) => r.category === 'transition')) {
  const cut = r.preview.start_s
  run(
    '-loop',
    '1',
    '-framerate',
    '30',
    '-t',
    '1',
    '-i',
    'examples/' + clips[cut - 1].file,
    '-loop',
    '1',
    '-framerate',
    '30',
    '-t',
    '1',
    '-i',
    'examples/' + clips[cut + 1].file,
    '-filter_complex',
    '[0:v][1:v]concat=n=2:v=1:a=0,scale=960:540',
    ...encode,
    dir + r.id + '-before.mp4',
  )
}
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 960, height: 540 } })
  for (const r of resources.filter((r) => r.implementation === 'style')) {
    const s = r.recipe.style
    const image = readFileSync(dir + 'wave.jpg').toString('base64')
    const bg = s.background
    const background = bg ? bg.color + Math.round(bg.opacity * 255).toString(16) : 'transparent'
    const stroke = s.border ? s.border.width * 80 + 'px ' + s.border.color : '0'
    await page.setContent(`<style>body{margin:0;background:url(data:image/jpeg;base64,${image})}
      span{position:absolute;top:${(1 - r.recipe.edit.clip.transform.y) * 50}%;left:50%;
      transform:translate(-50%,-50%);color:${s.text_color};padding:6px 18px 8px;
      background:${background};border-radius:8px;paint-order:stroke fill;-webkit-text-stroke:${stroke};
      font:650 ${s.font_size * 6}px/1.18 "PingFang SC",sans-serif;white-space:nowrap}</style>
      <span>风起时，我们扬帆出发</span>`)
    await page.screenshot({ path: r.preview.file, quality: 94 })
  }
} finally {
  await browser.close()
}
