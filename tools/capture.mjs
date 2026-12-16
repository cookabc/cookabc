// Capture the two featured public products.
// Kachi is captured from its live site; Kachi 交易街 from its built offline
// export (set KACHI_GAME_URL). Output goes to .capture/ (gitignored);
// tools/render.py frames it into assets/.
import { mkdir } from 'node:fs/promises'
import { chromium } from 'playwright'

const OUT = new URL('../.capture/', import.meta.url).pathname
await mkdir(OUT, { recursive: true })

const KACHI_URL = process.env.KACHI_URL || 'https://kachi-game.vercel.app/'
const GAME_URL = process.env.KACHI_GAME_URL
if (!GAME_URL) {
    throw new Error(
        'Set KACHI_GAME_URL to the built Kachi 交易街 entry, e.g. file:///path/to/kachi-game/exports/kachi-investor.html',
    )
}

const desktop = {
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
    locale: 'en-US',
    colorScheme: 'light',
}
const phone = {
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
    locale: 'en-US',
    colorScheme: 'light',
}

const browser = await chromium.launch()
const settle = (page, ms = 3500) => page.waitForTimeout(ms)

async function open(options, url) {
    const context = await browser.newContext(options)
    const page = await context.newPage()
    await page.goto(url, { waitUntil: 'networkidle' })
    await settle(page)
    return { context, page }
}

// Kachi: home on desktop, with the one-time welcome note dismissed.
{
    const { context, page } = await open(desktop, KACHI_URL)
    const welcome = page.getByRole('button', { name: 'Got it', exact: true })
    if (await welcome.count()) await welcome.first().click()
    await settle(page, 1500)
    await page.screenshot({ path: `${OUT}kachi-desktop.png` })
    await context.close()
}

// Kachi: the first twin teach card on a phone.
{
    const { context, page } = await open(phone, KACHI_URL)
    await page.locator('.today .btn').click()
    await page.locator('.twin').first().waitFor()
    await settle(page, 2000)
    await page.screenshot({ path: `${OUT}kachi-phone.png` })
    await context.close()
}

// Kachi 交易街: station 1 on desktop, played from the built offline game.
{
    const url = new URL(GAME_URL)
    url.searchParams.set('tier', 'standard')
    const context = await browser.newContext({
        ...desktop,
        locale: 'zh-CN',
        reducedMotion: 'reduce',
    })
    const page = await context.newPage()
    await page.goto(url.href)
    await page.waitForFunction(() => window.__GA__ && document.body.classList.contains('painted'))
    await settle(page, 600)
    await page.click('[data-ga-ui="start"]:enabled')
    await page.locator('.ticket').first().waitFor()
    await settle(page, 700)
    await page.screenshot({ path: `${OUT}kachi-game-desktop.png` })
    await context.close()
}

// Kachi 交易街: the opening sheet on a phone, before choosing a tier.
{
    const url = new URL(GAME_URL)
    url.searchParams.set('tier', 'standard')
    const context = await browser.newContext({
        ...phone,
        locale: 'zh-CN',
        reducedMotion: 'reduce',
    })
    const page = await context.newPage()
    await page.goto(url.href)
    await page.waitForFunction(() => window.__GA__ && document.body.classList.contains('painted'))
    await settle(page, 600)
    await page.screenshot({ path: `${OUT}kachi-game-phone.png` })
    await context.close()
}

await browser.close()
console.log(`captured into ${OUT}`)
