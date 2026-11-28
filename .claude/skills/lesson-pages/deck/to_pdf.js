// ملف HTML ← PDF (A4)، مع عدد الصفحات ولقطة لكل صفحة للتحقّق بالنظر.
//   node to_pdf.js "<الملخص>.html" "<الملخص>.pdf" [مجلد اللقطات]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
(async () => {
  const [src, out, shots] = process.argv.slice(2);
  if (!src || !out) { console.log('الاستعمال: node to_pdf.js <ملف.html> <ملف.pdf> [مجلد اللقطات]'); process.exit(1); }
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + path.resolve(src), { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: out, format: 'A4', printBackground: true, preferCSSPageSize: true });
  await b.close();
  let pages = '?';
  try { pages = execFileSync('pdfinfo', [out]).toString().match(/Pages:\s+(\d+)/)[1]; } catch (e) {}
  console.log(`PDF: ${out} · الصفحات: ${pages}`);
  if (shots) {
    fs.mkdirSync(shots, { recursive: true });
    try { execFileSync('pdftoppm', ['-r', '70', '-png', out, path.join(shots, 'p')]); console.log('لقطات: ' + shots); } catch (e) {}
  }
})();
