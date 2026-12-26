import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {chromium} from 'playwright'

const source = process.argv[2]
if (!source) throw new Error('Pass an offline Trading Street HTML file')
const url = pathToFileURL(source)
url.search = new URLSearchParams({ seed:'72', tier:'practice', fast:'1' })
const browser = await chromium.launch()
try {
    const page = await browser.newPage({reducedMotion:'reduce', offline:true})
    page.setDefaultTimeout(5000)
    const openBook = async () => {
        await page.goto(url.href)
        await page.locator('[data-ga-ui=start]:enabled').click()
        await page.locator('[data-ga-action=allocate-balanced]').click()
    }
    await openBook()
    const book = await page.evaluate(() => {
        const rules = window.GAME_RULES
        const {cash,spec} = window.__GA__.snapshot()
        return {
            seed:Number(new URL(location.href).searchParams.get('seed')),
            tier:document.querySelector('[data-tier][aria-pressed=true]').dataset.tier,
            cash, quantity:rules.SHARES, limit:spec.limitBudget, close:rules.CLOSE,
            offers:rules.orderBook(spec).map(row=>[row.price, row.qty]),
            orders:[],
        }
    })
    for (const id of ['order-limit','order-market','order-wait']) {
        if (book.orders.length) await openBook()
        await page.locator(`[data-ga-action="${id}"]`).click()
        book.orders.push(await page.evaluate(() => {
            const {cash,result:{action,fill,delta,points,maxPoints}} = window.__GA__.snapshot()
            return {id:action, filled:fill.filled, spent:fill.spent, delta, cash, points, maxPoints}
        }))
    }
    if (process.argv.includes('--check')) {
        const expected = await readFile(new URL('./street-snapshot.json', import.meta.url), 'utf8')
        assert.deepEqual(book, JSON.parse(expected))
    }
    console.log(JSON.stringify(book, null, 2))
} finally {
    await browser.close()
}
