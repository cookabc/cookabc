import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { createServer } from 'node:http'
import { copyFile, mkdir, mkdtemp, readdir, readFile, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { test } from 'node:test'
import { promisify } from 'node:util'
import { fileURLToPath } from 'node:url'

test('a failed last view preserves every existing capture', async t => {
    const root = await mkdtemp(fileURLToPath(new URL('../.capture.stage-test-', import.meta.url)))
    t.after(() => rm(root, { recursive: true, force: true }))
    await mkdir(join(root, 'tools'))
    const script = join(root, 'tools/capture.mjs')
    await copyFile(new URL('../tools/capture.mjs', import.meta.url), script)
    await copyFile(new URL('../tools/capture-layout.json', import.meta.url), join(root, 'tools/capture-layout.json'))
    let fail = false
    let requests = 0
    let dashStarts = 0
    let wrongRoute = false
    const server = createServer((req, res) => {
        if (req.url === '/played') {
            dashStarts++
            res.writeHead(204)
            res.end()
            return
        }
        const game = req.url.startsWith('/game')
        if (game) requests++
        res.writeHead(game && fail && requests === 4 ? 503 : 200, { 'Content-Type': 'text/html' })
        res.write('<meta name="viewport" content="width=device-width, initial-scale=1">')
        if (fail) res.write('<style>body {background: red}</style>')
        res.end(game ? `<body class="painted"><script>window.__GA__={}</script>
            <button data-ga-ui="start" onclick="document.querySelector('.ticket').hidden=false">Start</button>
            <p class="ticket" hidden>Ticket</p>` : `<div class="today"><button class="btn"
            onclick="document.querySelector('.twin').hidden=false">Learn</button></div><p class="twin" hidden>Twin</p>
            <a data-dash href="${wrongRoute ? '#wrong' : '#press-dash'}">Press Dash</a>
            <button data-pace="calm">Practice</button>
            <button data-dash-start onclick="fetch('/played').then(()=>document.querySelector('h2').hidden=false)">Start</button>
            <h2 data-dash-clue hidden>In context</h2>`)
    })
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
    t.after(() => server.close())
    const base = 'http://127.0.0.1:' + server.address().port
    const run = () => promisify(execFile)(process.execPath, [script], {
        env: { ...process.env, KACHI_URL: base, KACHI_GAME_URL: base + '/game' }, timeout: 45000
    })
    const folder = join(root, '.capture')
    await run()
    const files = await readdir(folder)
    assert.equal(files.length, 4)
    const read = () => Promise.all(files.map(name => readFile(join(folder, name))))
    const original = await read()
    original.forEach((bytes, i) => assert.deepEqual([bytes.readUInt32BE(16), bytes.readUInt32BE(20)],
        files[i].endsWith('-phone.png') ? [780, 1688] : [2880, 1800]))
    assert.equal(requests, 2)
    assert.equal(dashStarts, 1)
    wrongRoute = true
    await assert.rejects(run(), /Unexpected Press Dash route/)
    assert.deepEqual(await read(), original)
    assert.equal(requests, 2)
    wrongRoute = false
    fail = true
    await assert.rejects(run(), /kachi-game-desktop: HTTP 503/)
    assert.deepEqual(await read(), original)
    await run()
    const updated = await read()
    updated.forEach((bytes, i) => assert.ok(!bytes.equals(original[i])))
    assert.deepEqual((await readdir(root)).sort(), ['.capture', 'tools'])
})
