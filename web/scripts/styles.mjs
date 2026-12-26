// Illustrative local montages, never evidence of a successful Jianying import.
import { chromium } from 'playwright-core'
import { spawn, execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { once } from 'node:events'
import { fileURLToPath } from 'node:url'

process.chdir(fileURLToPath(new URL('../../', import.meta.url)))
const dir = 'web/public/previews/'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage()
  await page.evaluate(
    async ({ images, recording }) => {
      const canvas = document.createElement('canvas')
      canvas.width = 960
      canvas.height = 540
      const ctx = canvas.getContext('2d')
      const backgrounds = await Promise.all(
        images.map(async (data) => {
          const img = new Image()
          img.src = 'data:image/jpeg;base64,' + data
          await img.decode()
          return img
        }),
      )
      const src = document.createElement('video')
      src.muted = true
      src.src = 'data:video/mp4;base64,' + recording
      await new Promise((resolve) => (src.onloadeddata = resolve))
      function text(s, y, size, color = '#fff', x = 480) {
        ctx.font = '650 ' + size + 'px "PingFang SC", sans-serif'
        ctx.textAlign = 'center'
        ctx.fillStyle = color
        ctx.strokeStyle = '#10151d'
        ctx.lineWidth = 5
        ctx.lineJoin = 'round'
        ctx.strokeText(s, x, y)
        ctx.fillText(s, x, y)
      }
      window.render = async ([id, i]) => {
        ctx.save()
        if (id === 'F001') {
          src.currentTime = ((i < 60 ? 60 : 185) + i + 0.5) / 30
          await new Promise((resolve) => (src.onseeked = resolve))
          ctx.drawImage(src, 0, 0, 960, 540)
          ctx.globalAlpha = Math.min(1, (i % 60) / 18)
          text(i < 60 ? '选择配色' : '导出高清图片', 102, 34)
          ctx.globalAlpha = 1
          text(i < 60 ? '点选「落日」，看暖色效果' : '最后，点击「导出」', 469, 34)
          if (i >= 61) {
            const t = Math.min(1, (i - 61) / 24)
            ctx.beginPath()
            ctx.arc(659 + 79 * t, 255 + 76 * t, 114, 0, Math.PI * 2)
            ctx.clip()
            ctx.drawImage(src, -659 - 79 * t, -255 - 76 * t, 1920, 1080)
            ctx.lineWidth = 3
            ctx.strokeStyle = 'white'
            ctx.stroke()
          }
        } else if (id === 'F002') {
          ctx.drawImage(backgrounds[2], -i * 0.12, 0, 976, 549)
          if (i < 60) text('30 fps 的画面，一秒有多少帧？', 460, 43)
          else {
            const scale = i < 68 ? 0.65 + 0.055 * (i - 60) : Math.max(1, 1.09 - 0.0225 * (i - 68))
            text('一秒有 30 帧', 440, Math.round(55 * scale), '#ffda52')
          }
        } else {
          ctx.drawImage(backgrounds[i < 70 ? 0 : 1], 0, 0, 960, 540)
          if (i < 70) {
            ctx.globalAlpha = Math.min(1, i / 18, (70 - i) / 18)
            ctx.font = '500 66px "Songti SC",serif'
            ctx.fillStyle = '#213244'
            ctx.fillText('潮　生', 103, 202)
          }
          ctx.fillStyle = 'black'
          ctx.globalAlpha = 1
          ctx.fillRect(0, 0, 960, 65)
          ctx.fillRect(0, 475, 960, 65)
        }
        ctx.restore()
        return canvas.toDataURL('image/jpeg', 0.94).split(',')[1]
      }
    },
    {
      images: ['dawn', 'sail', 'wave'].map((k) => readFileSync(dir + k + '.jpg', 'base64')),
      recording: readFileSync('examples/tutorial/media/palette.mp4', 'base64'),
    },
  )
  for (const id of ['F001', 'F002', 'F003']) {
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
        '-pix_fmt',
        'yuv420p',
        '-crf',
        '19',
        '-movflags',
        '+faststart',
        dir + id + '.mp4',
      ],
      { stdio: ['pipe', 'inherit', 'inherit'] },
    )
    const finished = once(ffmpeg, 'close')
    for (let i = 0; i < 120; i++) {
      const image = await page.evaluate((args) => window.render(args), [id, i])
      if (!ffmpeg.stdin.write(Buffer.from(image, 'base64'))) await once(ffmpeg.stdin, 'drain')
    }
    ffmpeg.stdin.end()
    if ((await finished)[0]) throw Error(id)
    execFileSync('ffmpeg', [
      '-v',
      'error',
      '-y',
      '-ss',
      id === 'F003' ? '1' : '3.3',
      '-i',
      dir + id + '.mp4',
      '-frames:v',
      '1',
      '-q:v',
      '2',
      dir + id + '.jpg',
    ])
  }
} finally {
  await browser.close()
}
