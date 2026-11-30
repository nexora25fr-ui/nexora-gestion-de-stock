// Imprime les documents HTML en PDF (Chromium) : node _pdf.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  for (const [src, dst] of [['catalogue_prix_stock.html', 'Catalogue_prix_NEXORA_Stock.pdf'], ['politique_prix_stock.html', 'Politique_prix_NEXORA_Stock_CONFIDENTIEL.pdf']]) {
    await p.goto('file://' + path.resolve(__dirname, src));
    await p.pdf({ path: path.resolve(__dirname, dst), format: 'A4', printBackground: true, preferCSSPageSize: true });
    console.log(dst);
  }
  await b.close();
})();
