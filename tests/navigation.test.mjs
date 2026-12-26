import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import { chromium } from 'playwright'

test('both languages expose two responsive keyboard-operable challenge links', async t => {
    const browser = await chromium.launch()
    t.after(() => browser.close())
    for (const file of ['README.md', 'README.zh-CN.md']) {
        const source = await readFile(new URL('../' + file, import.meta.url), 'utf8')
        for (const width of [320, 390, 920]) {
            const page = await browser.newPage({ viewport: { width, height: 660 }, reducedMotion: 'reduce' })
            await page.route('http://profile.test/**', async route => {
                const { pathname } = new URL(route.request().url())
                if (pathname.startsWith('/assets/')) {
                    await route.fulfill({ path: new URL('..' + pathname, import.meta.url).pathname })
                } else if (pathname === '/') {
                    await route.fulfill({
                        contentType: 'text/html',
                        body: '<style>body{padding:18px}img{max-width:100%}</style>' + source,
                    })
                } else await route.abort()
            })
            await page.goto('http://profile.test/')
            const links = page.locator('a[href^="#"]')
            assert.equal(await links.count(), 2)
            for (const scheme of ['light', 'dark']) {
                await page.emulateMedia({ colorScheme: scheme })
                for (const [index, hash] of ['#kachi', '#kachi-game'].entries()) {
                    const anchor = links.nth(index)
                    const img = anchor.locator('img')
                    const variant = (width <= 600 ? '-mobile' : '') + '-' + scheme + '.svg'
                    await page.waitForFunction(({ hash, variant }) => {
                        const image = document.querySelector('a[href="' + hash + '"] img')
                        return image?.currentSrc.endsWith(variant) && image.naturalWidth
                    }, { hash, variant }, { timeout: 4000 })
                    assert.ok((await img.boundingBox()).height >= 44)
                    assert.ok(await img.getAttribute('alt'))
                    await anchor.press('Enter')
                    assert.equal(new URL(page.url()).hash, hash)
                    assert.ok(await page.locator('a[name="' + hash.slice(1) + '"]').count())
                }
            }
            const boxes = await links.locator('img').evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().y))
            assert.equal(boxes[0], boxes[1])
            await page.close()
        }
    }
})
