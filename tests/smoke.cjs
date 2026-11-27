const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const url = process.env.APP_URL || pathToFileURL(path.join(__dirname, '../index.html')).href;

(async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {}),
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {})
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1100 }, reducedMotion: 'reduce' });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    if (process.env.SCREENSHOT_DIR) await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, 'event-hub-desktop.png'), fullPage: true });

    assert.equal(await page.locator('.kpi-value').first().innerText(), '200');
    assert.equal(await page.locator('.kpi-value').nth(1).innerText(), '186');
    assert.equal(await page.locator('#nav-event-count').innerText(), '200');
    await page.locator('[data-page="events"]').click();
    await page.locator('#event-search').fill('Olivia Bennett');
    assert.equal(await page.locator('#monitor-rows tr').count(), 4);
    await page.locator('[data-action="clear-filters"]').first().click();
    await page.getByRole('button', { name: 'Page 2', exact: true }).click();
    assert.ok((await page.locator('#monitor-pagination').innerText()).includes('11–20'));
    await page.locator('[data-event-tab="Failed"]').click();
    assert.equal(await page.locator('#monitor-rows tr').count(), 6);
    await page.locator('#monitor-rows [data-event]').first().click();
    assert.equal(await page.locator('.workflow-step.failed').count(), 1);
    await page.locator('[data-retry]').click();
    await page.waitForFunction(() => document.querySelector('.drawer .status-badge')?.textContent === 'Processed');
    await page.locator('[data-action="close-overlay"]').first().click();

    await page.locator('[data-page="dashboard"]').click();
    await page.locator('[data-action="simulate"]').click();
    await page.locator('#simulate-type').selectOption('Employee Transfer');
    await page.locator('#simulate-value').fill('Customer Demo Project');
    await page.locator('button[form="simulate-form"]').click();
    assert.equal(await page.locator('.kpi-value').first().innerText(), '201');
    await page.waitForFunction(() => document.querySelector('.recent-card tbody tr:first-child .status-badge')?.textContent === 'Processed');
    await page.locator('[data-page="employees"]').click();
    assert.equal(await page.locator('#mdf-project').inputValue(), 'Customer Demo Project');
    assert.equal(await page.locator('#employee-select option').count(), 50);
    await page.locator('#mdf-project').fill('Saved MDF Project');
    await page.locator('#mdf-form button[type="submit"]').click();
    assert.equal(await page.locator('#mdf-project').inputValue(), 'Saved MDF Project');

    await page.locator('[data-page="integration"]').click();
    await page.locator('[data-subscription="Promotion"]').click();
    assert.equal(await page.locator('[data-subscription="Promotion"]').getAttribute('aria-checked'), 'false');
    await page.locator('[data-action="test-api"]').click();
    await page.waitForFunction(() => !document.querySelector('[data-action="test-api"]').disabled);
    await page.locator('[data-action="oauth"]').first().click();
    assert.equal(await page.locator('#oauth-auth').inputValue(), 'OAuth2SAMLBearerAssertion');
    await page.locator('[data-action="close-overlay"]').first().click();
    await page.locator('[data-page="dashboard"]').click();
    await page.locator('[data-action="simulate"]').click();
    assert.equal(await page.locator('#simulate-type option').nth(1).isDisabled(), true);
    await page.locator('[data-action="close-overlay"]').first().click();

    await page.locator('#user-menu-button').click();
    await page.locator('[data-action="roles"]').click();
    await page.locator('input[name="role"][value="Viewer"]').check();
    await page.locator('button[form="role-form"]').click();
    assert.equal(await page.locator('[data-action="simulate"]').isDisabled(), true);
    await page.locator('[data-page="employees"]').click();
    assert.equal(await page.locator('#mdf-project').isDisabled(), true);
    await page.locator('[data-page="integration"]').click();
    assert.equal(await page.locator('[data-subscription]').first().isDisabled(), true);

    await page.locator('[data-page="architecture"]').click();
    await page.locator('.architecture-node').first().waitFor();
    assert.equal(await page.locator('.architecture-node').count(), 6);
    await page.locator('[data-architecture-view="journey"]').click();
    assert.equal(await page.locator('.journey-step').count(), 6);
    await page.locator('[data-architecture-view="wireframe"]').click();
    assert.equal(await page.locator('.wire-shell').count(), 1);
    await page.locator('[data-page="overview"]').click();
    await page.locator('.landing-hero').waitFor();
    assert.equal(await page.locator('.landing-hero').count(), 1);
    await page.locator('#global-search').click();
    await page.locator('#universal-search').fill('EMP-10001');
    assert.ok(await page.locator('.search-result').count() > 0);
    await page.locator('[data-action="close-overlay"]').first().click();

    for (const width of [1440, 1024, 768, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of ['dashboard', 'events', 'employees', 'integration', 'architecture', 'overview']) {
        await page.goto(url + '#' + route);
        const metrics = await page.evaluate(() => ({
          viewport: innerWidth,
          document: document.documentElement.scrollWidth,
          clipped: [...document.querySelectorAll('.chart-card:not(.types-card)')].some(card =>
            card.querySelector('.chart-footer').getBoundingClientRect().bottom > card.getBoundingClientRect().bottom)
        }));
        assert.ok(metrics.document <= metrics.viewport + 1, `${width}px ${route}: page overflow (${metrics.document}px)`);
        assert.equal(metrics.clipped, false, `${width}px ${route}: chart footer clipped`);
      }
      await page.goto(url + '#dashboard');
      if (width === 390) {
        await page.locator('#menu-toggle').click();
        assert.equal(await page.locator('#sidebar').getAttribute('class'), 'sidebar open');
        await page.locator('[data-page="events"]').click();
        await page.waitForURL('**#events');
        assert.equal(await page.locator('#sidebar').getAttribute('class'), 'sidebar');
        await page.goto(url + '#dashboard');
      }
      if (process.env.SCREENSHOT_DIR && [768,390].includes(width)) {
        await page.reload();
        await page.evaluate(() => document.fonts.ready);
        await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, `event-hub-${width}.png`), fullPage: true });
      }
    }
    assert.deepEqual(errors, []);
    console.log('PASS: demo data, search, pagination, retries, simulation, MDF writeback, subscriptions, health checks, OAuth view, role permissions, architecture, journey, wireframes, and mobile navigation.');
    console.log('PASS: all six screens at 1440, 1024, 768, and 390 pixels; no horizontal page overflow, clipped chart footers, or JavaScript errors.');
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
