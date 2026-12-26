// Imprime les manuels en PDF (Chromium, Playwright) : node _pdf.js
// - Manuel d'utilisation : la page se découpe elle-même en feuilles A4 (bandeau et pied compris) ; on attend la fin du découpage.
// - Manuel de procédure : texte continu, pied de page ajouté par Chromium.
const { chromium } = require('playwright');
const path = require('path');
const pied = (titre) => `<div style="width:100%;font-family:Arial,sans-serif;font-size:7.5px;color:#56756a;padding:0 12mm;display:flex;
  justify-content:space-between"><span>${titre}</span><span>page <span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  p.on('console', m => console.log('  [page] ' + m.text()));

  await p.goto('file://' + path.resolve(__dirname, '_manuel_utilisation_pdf.html'));
  await p.waitForFunction(() => document.body.dataset.pret === '1', null, { timeout: 30000 });
  const nb = await p.evaluate(() => document.querySelectorAll('.page').length);
  await p.pdf({ path: path.resolve(__dirname, '../Manuel_utilisation_NEXORA_Stock.pdf'), format: 'A4', printBackground: true,
    preferCSSPageSize: true });
  console.log('../Manuel_utilisation_NEXORA_Stock.pdf (' + nb + ' pages)');

  await p.goto('file://' + path.resolve(__dirname, '_manuel_procedure.html'));
  await p.pdf({ path: path.resolve(__dirname, '../Manuel_procedure_NEXORA_Stock.pdf'), format: 'A4', printBackground: true,
    displayHeaderFooter: true, headerTemplate: '<div></div>',
    footerTemplate: pied('NEXORA Stock — Manuel de procédure · CONFIDENTIEL — réservé à NEXORA'),
    margin: { top: '14mm', bottom: '16mm', left: '14mm', right: '14mm' } });
  console.log('../Manuel_procedure_NEXORA_Stock.pdf');
  await b.close();
})();
