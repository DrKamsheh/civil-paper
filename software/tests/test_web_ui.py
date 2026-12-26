"""Browser tests of the web calculator's display and buttons (docs/index.html).

Skipped where node, Playwright or a browser is missing (as in the public CI).
"""
import json
import os
import shutil
import subprocess

import pytest

IDX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "index.html")
DRIVER = r"""
let pw; try { pw = require('playwright'); } catch (e) { console.log('SKIP no playwright'); process.exit(0); }
(async () => {
  let b; try { b = await pw.chromium.launch(); } catch (e) { console.log('SKIP no browser'); process.exit(0); }
  const url = 'file://' + process.argv[1], R = { errors: [], labels: {}, research: [] };
  const open = async (hash, width = 1280) => {
    const p = await b.newPage({ viewport: { width, height: 900 } });
    p.on('pageerror', e => R.errors.push(e.message));
    await p.addInitScript(() => Object.defineProperty(navigator, 'clipboard',
      { value: { writeText: async t => { window.copied = t; } }, configurable: true }));
    await p.goto(url + hash); return p;
  };
  const jobs = [
    async () => {                                       // headings show the values used
      const p = await open('#x=9.25&y=7.75&dl=3.25&ll=3&fcu=33.35');
      R.title = await p.textContent('#ctitle'); R.aria = await p.getAttribute('#chart', 'aria-label');
      await p.click('#tbtn'); R.caption = await p.textContent('#tblcap');
      const q = await open(''); R.title0 = await q.textContent('#ctitle');
    },
    async () => {                                       // Share: double click, then during the demo
      const p = await open('#x=9&y=7&dl=4&ll=4&fcu=40');
      await p.click('#sharebtn'); await p.waitForTimeout(200); await p.click('#sharebtn');
      R.copied = await p.textContent('#sharebtn .lbl');
      await p.waitForTimeout(2000); R.shareLabel = await p.textContent('#sharebtn .lbl');
      await p.click('#demobtn'); await p.waitForTimeout(100); await p.click('#sharebtn');
      R.demoShare = await p.evaluate(() => window.copied.split('#')[1]);
    },
    async () => {                                       // Stop, then Demo again at once
      const p = await open('');
      await p.evaluate(() => { const d = document.getElementById('demobtn'); d.click(); d.click(); d.click(); });
      await p.waitForTimeout(600);
      R.captionHidden = await p.evaluate(() => document.getElementById('democap').hidden);
      await p.click('#demobtn'); await p.waitForTimeout(500);
      R.captionAfterStop = await p.evaluate(() => document.getElementById('democap').hidden);
    },
    async () => {                                       // research mode: marker and last curve point
      for (const h of ['#x=8&y=8&dl=3&ll=6&fcu=35', '#x=8&y=12.37&dl=3&ll=3&fcu=35']) {
        const p = await open(h); await p.check('#research');
        const c = await p.locator('#chart').boundingBox();
        await p.mouse.move(c.x + c.width - 17, c.y + 80);
        R.research.push(await p.evaluate(() => ({
          rate: document.getElementById('rate').textContent,
          marker: (document.querySelector('.qlab') || {}).textContent,
          tip: document.getElementById('tt').textContent, ll3: curveCache[1].pts.at(-1) })));
      }
    },
    ...[330, 521, 600, 700, 768, 900, 1024, 1100, 1180, 1181, 1280, 1600].map(w => async () => {
      const p = await open('', w);                      // input labels stay clear of the number boxes
      R.labels[w] = await p.evaluate(() => Math.max(...[...document.querySelectorAll('.ctl')].map(c => {
        const box = c.querySelector('input[type=number]').getBoundingClientRect().left;
        return Math.max(...[...c.querySelectorAll('label span')].filter(s => s.offsetWidth)
          .map(s => s.getBoundingClientRect().right)) - box; })));
    })];
  await Promise.all(jobs.map(j => j()));
  console.log(JSON.stringify(R)); await b.close();
})().catch(e => { console.error(e); process.exit(1); });
"""


@pytest.fixture(scope="module")
def ui():
    node = shutil.which("node")
    if not node or not os.path.exists(IDX):
        pytest.skip("node or docs/index.html not available")
    env = dict(os.environ)
    try:
        groot = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        groot = ""
    env["NODE_PATH"] = os.pathsep.join(p for p in (env.get("NODE_PATH", ""), groot) if p)
    r = subprocess.run([node, "-e", DRIVER, os.path.abspath(IDX)], capture_output=True, text=True,
                       env=env, timeout=120)
    if r.stdout.startswith("SKIP"):
        pytest.skip(r.stdout.strip())
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def test_no_script_errors(ui):
    assert ui["errors"] == []


def test_headings_do_not_round_the_inputs(ui):
    for text in (ui["title"], ui["caption"], ui["aria"]):
        assert "9.25" in text and "3.25" in text, text
    assert "7.75" in ui["title"] and "33.35" in ui["title"]
    assert "X = 9.0 m" in ui["title0"]


def test_share_label_recovers_and_demo_shares_the_readers_query(ui):
    assert (ui["copied"], ui["shareLabel"]) == ("Copied", "Share")
    assert ui["demoShare"] == "x=9&y=7&dl=4&ll=4&fcu=40"


def test_demo_caption_survives_a_quick_restart(ui):
    assert ui["captionHidden"] is False and ui["captionAfterStop"] is True


def test_research_marker_and_tooltip(ui):
    for m in ui["research"]:
        assert m["marker"] == m["rate"]
    m = ui["research"][1]
    assert "12.37" in m["tip"] and m["ll3"][0] == 12.37
    assert f'{m["ll3"][1]:.2f}' == m["rate"] and m["rate"] in m["tip"]


def test_input_labels_clear_the_number_boxes(ui):
    assert all(overlap <= 0 for overlap in ui["labels"].values()), ui["labels"]
