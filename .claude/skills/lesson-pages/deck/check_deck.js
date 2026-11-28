// فحص العرض قبل تسليمه: لقطة لكل شريحة (مع إظهار كل الخطوات)، ولوحة مصغّرة تجمعها، وقائمة الشرائح التي يخرج نصّها عن اللوحة.
//   node check_deck.js "<العرض>.html" <مجلد اللقطات>
// يحتاج Playwright (مثبّت في بيئة كلود كود السحابية). ثم انظر إلى <مجلد اللقطات>/sheet.png وإلى الشرائح المذكورة.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [file, outDir = 'deck_check'] = process.argv.slice(2);
  if (!file) { console.log('الاستعمال: node check_deck.js <العرض.html> [مجلد]'); process.exit(1); }
  fs.mkdirSync(outDir, { recursive: true });
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1600, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.resolve(file), { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
  const n = await p.evaluate(() => DECK.n); const over = [], shots = [];
  for (let i = 0; i < n; i++) {
    await p.evaluate(i => DECK.go(i, true), i); await p.waitForTimeout(380);
    const bad = await p.evaluate(() => {
      const s = document.querySelector('.slide.on');
      return [...s.querySelectorAll('*')].filter(e => !e.closest('.tnote,.top,.bar,.stripe')).some(e => {
        const q = e.getBoundingClientRect(); if (!q.width || !q.height) return false;
        return q.bottom > 886 || q.right > 1590 || q.left < 10 || q.top < 64 && !e.closest('.cover');
      });
    });
    if (bad) over.push(i + 1);
    const f = path.join(outDir, `s${String(i + 1).padStart(2, '0')}.png`); await p.screenshot({ path: f }); shots.push(f);
  }
  // لوحة مصغّرة: ٤ شرائح في الصف
  const cols = 4, w = 400, h = 225, rows = Math.ceil(n / cols);
  await p.setViewportSize({ width: cols * w, height: rows * h });
  await p.setContent('<body style="margin:0;display:grid;grid-template-columns:repeat(' + cols + ',' + w + 'px)">' +
    shots.map((f, i) => `<div style="position:relative"><img src="data:image/png;base64,${fs.readFileSync(f).toString('base64')}" style="width:${w}px;height:${h}px;display:block"><b style="position:absolute;top:4px;left:6px;background:#000;color:#fff;padding:0 6px;font:14px sans-serif">${i + 1}</b></div>`).join('') + '</body>');
  await p.screenshot({ path: path.join(outDir, 'sheet.png'), fullPage: true });
  await b.close();
  console.log(`شرائح: ${n} · لوحة: ${path.join(outDir, 'sheet.png')}`);
  console.log(over.length ? `⚠ نصّ يخرج عن اللوحة في الشرائح: ${over.join('، ')} — اختصر أو قسّم الشريحة` : '✔ لا نصّ خارج اللوحة');
  if (errs.length) console.log('⚠ أخطاء في الصفحة: ' + errs.join(' | '));
})();
