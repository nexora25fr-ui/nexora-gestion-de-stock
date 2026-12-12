// Imprime les manuels en PDF (Chromium, Playwright) : node _pdf.js
const { chromium } = require('playwright');
const path = require('path');
const pied = (titre) => `<div style="width:100%;font-family:Arial,sans-serif;font-size:7.5px;color:#56756a;padding:0 12mm;display:flex;
  justify-content:space-between"><span>${titre}</span><span>page <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  for (const [src, dst, titre] of [
    ['_manuel_utilisation_pdf.html', '../Manuel_utilisation_NEXORA_Stock.pdf', "NEXORA Stock — Manuel d'utilisation · version 1.1.0"],
    ['_manuel_procedure.html', '../Manuel_procedure_NEXORA_Stock.pdf', 'NEXORA Stock — Manuel de procédure · CONFIDENTIEL — réservé à NEXORA']]) {
    await p.goto('file://' + path.resolve(__dirname, src));
    await p.pdf({ path: path.resolve(__dirname, dst), format: 'A4', printBackground: true, displayHeaderFooter: true,
      headerTemplate: '<div></div>', footerTemplate: pied(titre), margin: { top: '14mm', bottom: '16mm', left: '14mm', right: '14mm' } });
    console.log(dst);
  }
  await b.close();
})();
