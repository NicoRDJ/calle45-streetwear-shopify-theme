// Draws the screen prints (white on transparent, recoloured in Blender): node tools/prints.js
const { chromium } = require('playwright');
const path = require('path');
// Body canvas: 1000 × 1200 px covers 5 × 6 garment units.
const svg = (w, h, body) => `<link href="https://fonts.googleapis.com/css2?family=Anton&family=IBM+Plex+Mono:wght@600&display=swap" rel="stylesheet">
<body style="margin:0"><svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="#fff" style="display:block;font-family:Anton">${body}</svg></body>`;
const mono = 'font-family="IBM Plex Mono" font-weight="600"';
const PRINTS = {
  'hoodie-front': [1000, 1200, `<g transform="translate(690 300)"><text text-anchor="middle" font-size="112">C/45</text><text y="46" text-anchor="middle" font-size="28" ${mono} letter-spacing="6">MEDELLÍN</text></g>`],
  'hoodie-back': [1000, 1200, `<path id="arc" d="M170 630a330 250 0 0 1 660 0" fill="none"/><text font-size="118" letter-spacing="6"><textPath href="#arc" startOffset="50%" text-anchor="middle">CALLE ARRIBA</textPath></text>
    <text x="500" y="890" text-anchor="middle" font-size="340">45</text><rect x="190" y="925" width="620" height="12"/><text x="500" y="988" text-anchor="middle" font-size="34" ${mono} letter-spacing="5">6.2442° N · 75.5812° W</text>`],
  'tee-front': [1000, 1200, `<circle cx="500" cy="500" r="230" fill="none" stroke="#fff" stroke-width="18"/><g stroke="#fff" stroke-width="18">${[0, 1, 2, 3, 4].map((i) => `<path d="M${285 + i * 8} ${540 + i * 40}h${430 - i * 16}"/>`).join('')}</g>
    <text x="500" y="485" text-anchor="middle" font-size="150">ESQUINA</text><text x="500" y="820" text-anchor="middle" font-size="34" ${mono} letter-spacing="10">CALLE 45 · DROP 01</text>`],
  'tote-front': [1000, 1200, `<text x="500" y="520" text-anchor="middle" font-size="290">C/45</text><rect x="170" y="570" width="660" height="14"/><text x="500" y="680" text-anchor="middle" font-size="90" letter-spacing="14">MERCADO</text>
    <text x="500" y="750" text-anchor="middle" font-size="34" ${mono} letter-spacing="8">HECHO EN MEDELLÍN</text>`],
};
(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const page = await browser.newPage();
  for (const [name, [w, h, body]] of Object.entries(PRINTS)) {
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(svg(w, h, body), { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(__dirname, `print-${name}.png`), omitBackground: true });
  }
  await browser.close();
})();
