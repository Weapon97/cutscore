// Capture the local page on a frame clock. Never capture the user's desktop.
import { chromium } from 'playwright-core'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'

const root = new URL('../../examples/tutorial/', import.meta.url)
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(new URL('palette.html', root).href)
  const ffmpeg = spawn(
    'ffmpeg',
    [
      '-v',
      'error',
      '-y',
      '-f',
      'image2pipe',
      '-framerate',
      '30',
      '-i',
      '-',
      '-c:v',
      'libx264',
      '-crf',
      '16',
      '-pix_fmt',
      'yuv420p',
      '-movflags',
      '+faststart',
      fileURLToPath(new URL('media/palette.mp4', root)),
    ],
    { stdio: ['pipe', 'inherit', 'inherit'] },
  )
  const end = once(ffmpeg, 'close')
  let position = [825, 541],
    last,
    frame
  for (let i = 0; i < 360; i++) {
    if (i === 150) await page.evaluate(() => nextChapter())
    const target = page.getByRole('button', { name: i < 150 ? '落日' : '导出', exact: true })
    if (i === 0 || i === 150) console.log(await target.boundingBox())
    const [a, b] = i < 150 ? [45, 87] : [226, 284]
    if (i >= a && i <= b) {
      const box = await target.boundingBox()
      const k = 0.5 - 0.5 * Math.cos((Math.PI * (i - a)) / (b - a))
      const [x, y] = i < 150 ? [825, 541] : [1320, 514]
      position = [x + (box.x + box.width * 0.62 - x) * k, y + (box.y + box.height * 0.52 - y) * k].map(
        Math.round,
      )
    }
    if (i === 150) position = [1320, 514]
    if (i === 90 || i === 300) await page.mouse.click(...position)
    const key = [...position, (i >= 90 && i < 97) || (i >= 300 && i < 307)].join()
    if (key !== last) {
      await page.evaluate(
        ([x, y, down]) => {
          cursor.style.cssText = 'left:' + (x - 3) + 'px;top:' + (y - 3) + 'px'
          ring.style.cssText = 'left:' + x + 'px;top:' + y + 'px;display:' + (down ? 'block' : 'none')
        },
        [...position, key.endsWith('true')],
      )
      frame = await page.screenshot()
      last = key
    }
    if (!ffmpeg.stdin.write(frame)) await once(ffmpeg.stdin, 'drain')
  }
  ffmpeg.stdin.end()
  if ((await end)[0]) throw Error('录制失败')
} finally {
  await browser.close()
}
