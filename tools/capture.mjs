import { access, mkdtemp, readdir, readFile, rename, rm } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'
import { chromium } from 'playwright'

const OUT = fileURLToPath(new URL('../.capture', import.meta.url))

const layout = JSON.parse(await readFile(new URL('./capture-layout.json', import.meta.url), 'utf8'))
const KACHI_URL = process.env.KACHI_URL || `https://${layout.sites.kachi}/`
const GAME_URL = process.env.KACHI_GAME_URL || `https://${layout.sites['kachi-game']}/`
const defaults = { deviceScaleFactor: layout.deviceScaleFactor, colorScheme: 'light' }
const desktop = { ...defaults, viewport: layout.desktop }
const phone = { ...defaults, viewport: layout.phone, isMobile: true, hasTouch: true }

const views = [
    ['kachi-desktop', desktop],
    ['kachi-phone', phone],
    ['kachi-game-phone', phone],
    ['kachi-game-desktop', desktop],
]

async function capture(browser, folder, name, options) {
    const game = name.startsWith('kachi-game')
    const url = new URL(game ? GAME_URL : KACHI_URL)
    if (game) url.searchParams.set('tier', 'standard')
    const page = await browser.newPage({ ...options, locale: game ? 'zh-CN' : 'en-US', reducedMotion: 'reduce' })
    try {
        const response = await page.goto(url.href, { waitUntil: 'domcontentloaded' })
        if (response && !response.ok()) throw new Error(`${name}: HTTP ${response.status()}`)
        if (game) {
            await page.waitForFunction(() => window.__GA__ && document.body.classList.contains('painted'))
            const start = page.locator('[data-ga-ui="start"]:enabled')
            await start.waitFor()
            if (options === desktop) {
                await start.click()
                await page.locator('.ticket').first().waitFor()
            }
        } else {
            const today = page.locator('.today .btn')
            await today.waitFor()
            const race = page.locator('[data-dash]')
            await race.waitFor()
            const welcome = page.getByRole('button', { name: 'Got it', exact: true }).first()
            if (await welcome.isVisible()) await welcome.click()
            if (options === phone) {
                await race.click()
                if (new URL(page.url()).hash !== '#press-dash') throw new Error('Unexpected Press Dash route')
                await page.locator('[data-pace="calm"]').click()
                await page.locator('[data-dash-start]').click()
                await page.locator('[data-dash-clue]').waitFor()
            }
        }
        await page.waitForFunction(() => document.fonts.status === 'loaded' &&
            [...document.images].every(img => img.complete || !img.getClientRects().length ||
                img.getBoundingClientRect().top >= innerHeight || img.getBoundingClientRect().bottom <= 0),
            null, { timeout: 15000 })
        await page.evaluate(async () => {
            await document.fonts.ready
            const visible = [...document.images].filter(img => img.getClientRects().length &&
                img.getBoundingClientRect().top < innerHeight && img.getBoundingClientRect().bottom > 0)
            await Promise.all(visible.map(img => img.decode()))
        })
        await page.screenshot({ path: join(folder, name + '.png'), animations: 'disabled', timeout: 15000 })
    } finally {
        await page.close()
    }
}

async function exists(path) {
    try { await access(path); return true }
    catch (error) {
        if (error.code === 'ENOENT') return false
        throw error
    }
}

const previous = OUT + '.previous'
if (await exists(previous)) throw new Error('Inspect the previous capture before retrying: ' + previous)
const stage = await mkdtemp(OUT + '.stage-')
try {
    const browser = await chromium.launch()
    try {
        for (const [name, options] of views) await capture(browser, stage, name, options)
    } finally {
        await browser.close()
    }
    const hadPrevious = await exists(OUT)
    if (hadPrevious) {
        const names = views.map(([name]) => name + '.png')
        const extra = (await readdir(OUT)).filter(file => !names.includes(file))
        if (extra.length) throw new Error('Unexpected files in capture folder: ' + extra.join(', '))
        await rename(OUT, previous)
    }
    try { await rename(stage, OUT) }
    catch (error) {
        if (hadPrevious) await rename(previous, OUT)
        throw error
    }
    if (hadPrevious) await rm(previous, { recursive: true })
    console.log(`captured ${views.length} views into ${OUT}`)
} finally {
    await rm(stage, { recursive: true, force: true })
}
