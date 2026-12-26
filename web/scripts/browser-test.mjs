/** Exercise the shipped static UI, then hand its real outputs to the offline Skill. */
import { chromium } from 'playwright-core'
import { execFileSync, spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'

process.chdir(fileURLToPath(new URL('../../', import.meta.url)))
mkdirSync('out', { recursive: true })
const output = mkdtempSync('out/acceptance-')
const home = mkdtempSync(join(tmpdir(), 'cutscore-'))
const env = { ...process.env, CUTSCORE_HOME: home }
const source = 'examples/tutorial/'
const take = JSON.parse(readFileSync(source + 'take.json'))
const sample = JSON.parse(readFileSync(source + 'score.json'))
const server = spawn('python3', ['-B', 'tools/local.py'], { env, stdio: ['ignore', 'pipe', 'pipe'] })
let errors = ''
server.stderr.on('data', (d) => {
  errors += d
})
const browser = await chromium.launch({ channel: 'chrome' })
const logs = []
try {
  let url
  for await (const line of createInterface({ input: server.stdout })) {
    if (line.startsWith('http://')) {
      url = line
      break
    }
  }
  assert(url, errors)
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    permissions: ['clipboard-read', 'clipboard-write'],
  })
  page.setDefaultTimeout(5000)
  page.on('pageerror', (e) => logs.push(e.message))
  const button = (name) => page.getByRole('button', { name, exact: true })
  const search = page.getByRole('searchbox')
  const apply = async (name) => {
    await page
      .locator('.packs article')
      .filter({ hasText: name })
      .getByRole('button', { name: '查看并应用' })
      .click()
    const diff = await page.locator('dialog').innerText()
    assert(diff.includes('深底白字 · 保留') && diff.includes('不使用 · 保留'))
    await button('确认应用').click()
  }
  await page.goto(url)
  await page.waitForSelector('.feature')
  await page.screenshot({ path: output + '/desktop.png' })
  for (const word of ['教程', '局部强调', '按钮']) {
    await search.fill(word)
    assert(await button('移动放大镜').first().isVisible())
    assert.equal(await page.locator('.tile').filter({ hasText: '移动放大镜' }).count(), 1)
  }
  await search.clear()
  const video = page.locator('.feature video')
  await video.hover()
  await page.waitForFunction(() => document.querySelector('.feature video').currentTime > 0)
  assert(await video.evaluate((v) => v.loop && v.muted && !v.paused))
  await page.locator('h1').hover()
  assert(await video.evaluate((v) => v.paused))
  await button('收藏 移动放大镜').click()
  await page.locator('.side button').filter({ hasText: '我的收藏' }).click()
  assert.equal(await page.locator('.tile').count(), 1)
  await page.locator('.brand').click()
  await page.getByLabel('验证状态').selectOption('failed')
  await button('叠化').click()
  assert((await page.locator('dialog').innerText()).includes('硬切'))
  await button('补帧后叠化').click()
  await page.waitForFunction(() => document.querySelector('dialog video')?.currentTime > 0)
  assert(await page.getByRole('dialog').getByText(/^手动修正 · /).isVisible())
  await button('关闭').click()
  await page.locator('.brand').click()
  const slider = page.getByRole('slider')
  await slider.fill('0.28')
  assert.match(await page.locator('.spec span').innerText(), /0.28/)
  await page.locator('.request textarea').fill(take.request)
  await button('复制给 Agent').click()
  const read = () => page.evaluate(() => navigator.clipboard.readText())
  const msg = await read()
  assert(msg.includes('size=0.28') && msg.includes(take.request))
  async function download() {
    const pending = page.waitForEvent('download')
    await button('导出 JSON').click()
    return JSON.parse(readFileSync(await (await pending).path()))
  }
  const edited = await download()
  assert.equal(edited.selection.focus.params.size, 0.28)
  assert(!JSON.stringify(edited).includes(take.request))
  await slider.fill('0.2')
  await page.getByRole('switch').click()
  await page.getByRole('switch').click()
  await page.locator('.side button').filter({ hasText: '风格套装' }).click()
  await apply('知识口播')
  await apply('极简科技')
  await page.getByLabel('转场选择').selectOption('auto')
  assert.equal((await download()).selection.transition.mode, 'auto')
  await page.getByLabel('转场选择').selectOption('inherit')
  assert(!('transition' in (await download()).selection))
  await page.getByLabel('转场选择').selectOption('TR002')
  await page.locator('.extras summary').click()
  await page.getByLabel('贴纸选择').selectOption('auto')
  await page.locator('.plan-title button').first().click()
  await page.locator('textarea[name=rules]').fill(sample.rules.join('\n'))
  await button('应用修改').click()
  const score = await download()
  assert.deepEqual(score, sample)
  const file = output + '/score.json'
  writeFileSync(file, JSON.stringify(score, null, 2))
  await button('保存为剪谱').click()
  await button('保存并使用').click()
  await button('我的剪谱').click()
  await page.locator('[title="设为默认"]').click()
  await page.locator('[title="创建副本"]').click()
  await button('保存并使用').click()
  await button('我的剪谱').click()
  const row = page.locator('.saved').filter({ hasText: '副本' })
  await row.locator('[title="重命名"]').click()
  await page.getByLabel('剪谱名称').fill('第二版')
  await button('保存并使用').click()
  await button('我的剪谱').click()
  page.once('dialog', (dialog) => dialog.accept())
  await page.locator('.saved').filter({ hasText: '第二版' }).locator('[title="删除"]').click()
  await page.locator('input[type=file]').setInputFiles(file)
  await button('确认替换').click()
  await page.reload()
  assert.deepEqual(await download(), score)
  assert.equal(await page.locator('.request textarea').inputValue(), '')
  await page.locator('.request textarea').fill(take.request)
  await button('写入共享目录').click()
  await page.getByText('已写入共享目录：' + score.name).waitFor()
  await button('复制给 Agent').click()
  const message = await read()
  writeFileSync(output + '/message.txt', message)
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', { value: undefined }))
  await button('复制给 Agent').click()
  const manual = page.getByLabel('完整方案')
  assert.equal(await manual.inputValue(), message)
  await button('选中全文').click()
  assert(await manual.evaluate((t) => t.selectionEnd === t.value.length && !t.selectionStart))
  await page.close()

  const mobile = await browser.newPage({
    isMobile: true,
    hasTouch: true,
    viewport: { width: 390, height: 844 },
  })
  mobile.setDefaultTimeout(5000)
  await mobile.goto(new URL('/', url).href)
  await mobile.getByLabel('播放 FX002').tap()
  await mobile.waitForFunction(() => document.querySelector('.feature video').currentTime > 0)
  await mobile.getByText('已选 3 项').tap()
  await mobile.getByLabel('收起方案').tap()
  assert(await mobile.locator('.mobile-bar').isVisible())
  assert(!(await mobile.locator('.plan').isVisible()))
  await mobile.screenshot({ path: output + '/mobile.png' })
  await mobile.close()
  assert.deepEqual(logs, [])

  const python = (...args) => execFileSync('python3', ['-B', ...args], { env, encoding: 'utf8' })
  const skill = 'skills/jianying-otio/scripts/score.py'
  const paths = {
    copy: ['--score', output + '/message.txt'],
    json: ['--score', file],
    name: ['--name', score.name],
  }
  for (const [key, inputs] of Object.entries(paths)) {
    const dir = output + '/' + key
    python(
      skill,
      'arrange',
      ...inputs,
      source + 'source.json',
      source + 'scene.json',
      '--take',
      source + 'take.json',
      '-o',
      dir,
    )
    for (const f of ['resolved.json', 'edit.json']) {
      assert.deepEqual(
        JSON.parse(readFileSync(dir + '/' + f)),
        JSON.parse(readFileSync(output + '/copy/' + f)),
      )
    }
    console.log(python('tests/tutorial.py', dir, 'full').trim())
  }
  const next = JSON.parse(python(skill, 'resolve', ...paths.name))
  assert.equal(next.hold_s, null)
  assert.equal(next.request, '')
  console.log('通过 · 桌面、移动、剪谱管理和三路交接：' + output)
} catch (e) {
  for (const page of browser.contexts().flatMap((context) => context.pages())) {
    await page.screenshot({ path: output + '/failure.png' })
  }
  console.error('测试目录：' + output)
  throw e
} finally {
  server.kill()
  await browser.close()
  rmSync(home, { recursive: true, force: true })
}
