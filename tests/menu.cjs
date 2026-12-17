// Run while python lab.py is serving on the same machine.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');

async function run() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 800}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('response', r => { if (!r.ok()) errors.push(r.status() + ' ' + r.url()); });
    const base = 'http://127.0.0.1:' + (process.env.ATOMATHIC_PORT || '8765');
    await page.goto(base + '/#chemistry/rings');
    const toggle = page.locator('.expToggle');
    const input = page.getByRole('combobox', {name: 'Поиск по всем опытам'});
    const options = page.locator('#expList [role=option]');
    await toggle.click();
    assert.equal(await options.count(), 28);
    await input.fill('фибоначчи');
    await input.press('Enter');
    await page.waitForSelector('#fibSettings:visible');
    await page.keyboard.press('/');
    assert.equal(await options.count(), 46);
    await input.fill('geometry/logic/tape/');
    assert.equal(await options.count(), 12);
    await input.fill('счетчик');
    await input.press('Enter');
    await page.waitForSelector('#slCounter:visible');
    await page.goBack();
    await page.waitForSelector('#fibSettings:visible');
    await toggle.click();
    await input.fill('no-such-experiment');
    assert.equal(await options.count(), 0);
    await input.press('Enter');
    await input.press('Escape');
    assert(await toggle.evaluate(el => el === document.activeElement));
    await toggle.click();
    await input.fill('geometry/logic/');
    await input.press('ArrowDown');
    await input.press('Enter');
    await page.waitForSelector('#syncSettings:visible');
    await page.reload();
    await page.waitForSelector('#syncSettings:visible');

    // The phase-memory experiment and the clock-free comparison use different APIs.
    await toggle.click();
    await input.fill('фазовая память');
    const memory = page.waitForResponse(r => r.url().endsWith('/api/phases'));
    await options.first().click();
    assert.ok((await (await memory).json()).phases.length);
    await toggle.click();
    await input.fill('без часов');
    await options.first().click();
    await page.waitForSelector('#causalPhaseResult:not(:empty)');
    assert.equal(await page.locator('#phaseRows tr').count(), 8);
    await page.selectOption('#phaseTime', 'even');
    assert.match(await page.locator('#causalPhaseResult').innerText(), /различаются 0\./);

    // The search result, tape selector and URL should point to the same experiment.
    await toggle.click();
    await input.fill('R824');
    assert.equal(await options.count(), 1);
    await input.press('Enter');
    await page.waitForSelector('#meanControls:visible');
    await page.waitForSelector('#tapeScene .meanBoard:visible');
    assert.equal(await page.inputValue('#tapeMode'), 'mean');
    assert.equal(new URL(page.url()).hash, '#geometry/logic/tape/mean');
    await page.selectOption('#tapeMode', 'residues');
    await page.waitForSelector('#tapeScene .residueBoard:visible');
    assert.equal(new URL(page.url()).hash, '#geometry/logic/tape/residues');
    assert.equal(await toggle.locator('strong').innerText(), 'След умножения');
    await page.reload();
    await page.waitForSelector('#tapeScene .residueBoard:visible');
    assert.equal(await page.inputValue('#tapeMode'), 'residues');

    for (const width of [320, 375, 720, 880, 1024, 1440]) {
      await page.setViewportSize({width, height: 720});
      for (const [query, selector] of [
        ['rings', '#slRings'], ['пробелов', '#slClean'], ['фибоначчи', '#fibSettings'],
      ]) {
        await toggle.click();
        await input.fill(query);
        const box = await page.locator('#expPanel').boundingBox();
        assert(box.x >= 0 && box.x + box.width <= width && box.y + box.height <= 721);
        await options.first().click();
        await page.waitForSelector(selector + ':visible');
        const overflow = await page.evaluate(() => {
          const buttons = document.querySelectorAll('.segments button, nav a, .expToggle');
          return [...buttons].filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 2)
            .map(el => el.textContent);
        });
        assert.deepEqual(overflow, [], query + ' at ' + width);
      }
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
