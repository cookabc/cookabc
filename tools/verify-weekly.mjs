import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright'

const load = async name => JSON.parse(await readFile(new URL(name, import.meta.url), 'utf8'))
const settings = await load('./capture-layout.json')
const issues = await load('./weekly-snapshot.json')
const live = 'https://' + settings.sites.kachi
const site = new URL(process.argv[2] ?? live)
assert.ok(site.origin === live || ['localhost', '127.0.0.1'].includes(site.hostname))
const browser = await chromium.launch()
try {
    for (const language of ['en', 'zh']) {
        const page = await browser.newPage({viewport: language === 'zh' ? settings.phone : settings.desktop})
        page.setDefaultTimeout(12000)
        await page.addInitScript(lang => localStorage.setItem('kachi-lang',lang),language === 'zh' ? 'zh-CN':'en-US')
        const errors = []
        page.on('pageerror', error => errors.push(error.message))
        await page.goto(site.origin + '/#weekly')
        await page.locator('.kw-banner').waitFor()
        const current = await page.locator('[data-issue]').getAttribute('data-issue')
        assert.ok(issues.some(row => row.slug === current))
        for (const issue of issues) {
            const link = site.origin + '/#weekly/' + issue.slug
            await page.goto(link)
            const root = page.locator('[data-issue="' + issue.slug + '"]')
            await root.waitFor()
            assert.equal(await root.locator('h1').innerText(),issue[language])
            assert.equal(await root.locator('[data-weekly-clue]').innerText(), issue.starter.clue)
            const choices = root.locator('.kw-options button')
            for (const [i,term] of issue.terms.entries()) assert.ok((await choices.nth(i).innerText()).includes(term))
            await choices.nth(issue.starter.answer).click()
            assert.ok((await root.locator('[data-hit=true]').innerText()).includes(issue.terms[issue.starter.answer]))
            assert.ok((await root.locator('.kw-note').innerText()).includes(issue.starter[language]))
            await page.goto(link + '/practice')
            await root.locator('.kw-question').filter({hasText:'1 / 2'}).waitFor()
            assert.notEqual(await root.locator('[data-weekly-clue]').innerText(),issue.starter.clue)
            assert.equal(await root.locator('.kw-options button').count(), 2)
        }
        assert.deepEqual(errors,[])
        console.log(language, current, issues.length, 'starter cards and practice links verified')
        await page.close()
    }
} finally {
    await browser.close()
}
