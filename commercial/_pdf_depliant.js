// Dépliant NEXORA Stock : PDF pour l'imprimeur (303 × 216 mm, fonds perdus 3 mm) et aperçus PNG avec repères.
// node _pdf_depliant.js   (après python depliant.py)
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + path.resolve(__dirname, 'depliant.html'), { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: path.resolve(__dirname, 'Depliant_NEXORA_Stock_IMPRIMEUR.pdf'), printBackground: true, preferCSSPageSize: true });
  // aperçus : 303 × 216 mm à 150 dpi, avec traits de coupe (rose) et de pli (bleu)
  const q = await b.newPage({ viewport: { width: 1145, height: 817 }, deviceScaleFactor: 1.5 });
  await q.goto('file://' + path.resolve(__dirname, 'depliant_guides.html'), { waitUntil: 'networkidle' });
  await q.evaluate(() => document.fonts.ready);
  const pages = await q.$$('section.page');
  for (const [i, nom] of [[0, 'Depliant_apercu_1_exterieur.png'], [1, 'Depliant_apercu_2_interieur.png']]) {
    await pages[i].screenshot({ path: path.resolve(__dirname, nom) });
  }
  // secours pour l'imprimeur : chaque face en 300 dpi, fonds perdus compris, sans repères (node _pdf_depliant.js --hd DOSSIER)
  const i = process.argv.indexOf('--hd');
  if (i > 0) {
    const h = await b.newPage({ viewport: { width: 1145, height: 817 }, deviceScaleFactor: 300 / 96 });
    await h.goto('file://' + path.resolve(__dirname, 'depliant.html'), { waitUntil: 'networkidle' });
    await h.evaluate(() => document.fonts.ready);
    const faces = await h.$$('section.page');
    for (const [k, nom] of [[0, 'Depliant_300dpi_1_exterieur.png'], [1, 'Depliant_300dpi_2_interieur.png']]) {
      await faces[k].screenshot({ path: path.join(process.argv[i + 1], nom) });
    }
  }
  console.log('Depliant_NEXORA_Stock_IMPRIMEUR.pdf + 2 aperçus');
  await b.close();
})();
