const pw = require('playwright-core'),
  path = require('path'),
  url = require('url'),
  assert = require('assert');
(async () => {
  const browser = await pw.chromium.launch({
    channel: 'chrome',
    headless: true
  })
  try {
    const p = await browser.newPage({
      viewport: {
        width: 1440,
        height: 950
      }
    })
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    p.setDefaultTimeout(12000)
    await p.route('**/*', r => r.request().url().startsWith('file:') || r.request().url().startsWith('http://127.0.0.1:') ? r.continue() : r.abort())
    const live = process.argv[2]
    await p.goto(live || url.pathToFileURL(path.resolve('index.html')).href)
    if (live) await p.waitForSelector('#runAgent')
    const shot = async n => {
      if (process.env.PP_SCREENSHOTS) await p.screenshot({
        path: path.resolve(process.env.PP_SCREENSHOTS, 'test3-' + n + '.png')
      })
    }
    await shot('desk')
    assert.equal(await p.locator('.queue').count(), 10)
    await p.locator('[data-record="E12"]').first().click();
    assert(await p.locator('.detail').count())
    await p.locator('[data-opt="0"]').click()
    assert((await p.locator('#what').innerText()).includes('Simulation only'))
    const [download] = await Promise.all([p.waitForEvent('download'), p.click('#export')])
    const data = JSON.parse(require('fs').readFileSync(await download.path(), 'utf8'))
    assert(data.hypothetical && data.finding.state === 3)
    await p.locator('#date').focus();
    await p.keyboard.press('Home');
    assert((await p.locator('.hero .chip').innerText()) === 'Insufficient')
    await p.click('#reset');
    assert((await p.locator('.hero .chip').innerText()) === 'Conflict')
    for (let i = 0; i < 10; i++) {
      await p.click('[data-case="' + i + '"]')
      assert((await p.locator('.record').count()) > 0)
    }
    if (live) {
      await p.click('#runAgent')
      await p.waitForFunction(() => document.querySelector('#agent').textContent.includes('Live result'), null, {
        timeout: 50000
      })
      console.log('Agent', await p.locator('#agent').innerText())
    }
    await p.click('[data-tab="ledger"]');
    await shot('ledger')
    assert((await p.locator('#totals').innerText()).includes('$240.00'))
    await p.click('[data-day="6"]');
    assert((await p.locator('#totals').innerText()).includes('offset'))
    await p.click('details summary');
    await p.fill('#events', '1,N1,CAPTURE,C1,INV-91,USD,12000,-')
    await p.click('#applyLedger');
    assert((await p.locator('#totals').innerText()).includes('No duplicate visible'))
    await p.selectOption('#scenario', '3');
    assert((await p.locator('#totals').innerText()).includes('Manual'))
    await p.click('[data-tab="models"]');
    await shot('lab')
    await p.click('#next');
    await p.selectOption('#chooseModel', '3')
    if (live) {
      await p.fill('#note', 'The customer received the package yesterday')
      await p.click('#infer');
      await p.waitForSelector('#probs .score')
      await p.click('#exampleDoc');
      await p.waitForSelector('#matches .notice')
      assert((await p.locator('#matches').innerText()).includes('concierge'))
    } else await p.selectOption('#savedNote', '3')
    assert((await p.locator('#probs .score').count()) === 3)
    await p.click('[data-tab="audit"]');
    await shot('audit')
    await p.click('[data-case="3"]');
    assert((await p.locator('#what').innerText()).includes('2.'))
    await p.setViewportSize({
      width: 390,
      height: 844
    })
    for (let t of ['review', 'ledger', 'models', 'audit']) {
      await p.click('[data-tab="' + t + '"]')
      const overflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      console.log(t, 'overflow', overflow)
      if (t === 'review') await shot('phone')
      assert(overflow < 2)
    }
    await p.click('[data-tab="review"]');
    await p.click('.classic');
    assert((await p.title()).includes('2.0'))
    assert.deepStrictEqual(errors, [])
    console.log('All UI checks passed')
  } finally {
    await browser.close()
  }
})().catch(e => {
  console.error(e);
  process.exitCode = 1
})
