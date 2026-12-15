// Müller prospektus (PDF) feldolgozása a böngészőben, pdf.js-szel.
// Használat: a dam.prod.ecom.mueller.de egy tetszőleges oldalán (pl. /robots.txt) futtatva,
// a PDF-ek címével: await mullerFlyers([url1, url2]) -> {items, deals}
async function mullerFlyers(urls) {
  const pdfjs = await import('https://cdn.jsdelivr.net/npm/pdfjs-dist@4.4.168/build/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.4.168/build/pdf.worker.min.mjs';
  const items = [], deals = [];
  const iso = (d, m, y) => `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const num = s => parseFloat(String(s).replace(/\./g, '').replace(',', '.'));
  for (const url of urls) {
    const doc = await pdfjs.getDocument({ data: await (await fetch(url)).arrayBuffer() }).promise;
    let vf = null, vt = null;
    for (let p = 1; p <= doc.numPages; p++) {
      const pg = await doc.getPage(p), vp = pg.getViewport({ scale: 1 });
      const T = (await pg.getTextContent()).items.filter(i => i.str.trim()).map(i => ({
        s: i.str.trim(), x: i.transform[4], y: vp.height - i.transform[5],
        z: Math.round(Math.hypot(i.transform[2], i.transform[3]) * 10) / 10
      }));
      const all = T.map(t => t.s).join(' ');
      // érvényesség: "2026.12.14-TŐL 12.20-IG" vagy "2026.12.14-től 2026.12.20-ig"
      let m = all.match(/(20\d\d)\.(\d\d)\.(\d\d)-T[ŐO]L\s+(?:(20\d\d)\.)?(\d\d)\.(\d\d)-IG/i);
      let pvf = vf, pvt = vt;
      if (m) { pvf = iso(+m[3], +m[2], +m[1]); pvt = iso(+m[6], +m[5], +(m[4] || m[1])); if (!vf) { vf = pvf; vt = pvt; } }
      const heads = T.filter(t => t.z >= 15.5 && t.z <= 16.5 && /[A-ZÁÉÍÓÖŐÚÜŰ]{4}/.test(t.s) && !/\d{4}\./.test(t.s)).sort((a, b) => a.y - b.y);
      const headAt = y => { let h = ''; for (const t of heads) if (t.y <= y + 5) h = t.s; return h; };
      // árak: szám + "Ft" ugyanabban a sorban
      const prices = [];
      for (const t of T) {
        if (!/^\d{1,3}(\.\d{3})*$/.test(t.s) || t.z < 9) continue;
        const ft = T.find(u => u.s === 'Ft' && Math.abs(u.y - t.y) < 2 && u.x > t.x && u.x - t.x < 45);
        if (ft) prices.push({ v: num(t.s), x: t.x, y: t.y, z: t.z, big: t.z >= 11 });
      }
      const news = prices.filter(q => q.big), olds = prices.filter(q => !q.big);
      // szövegblokkok (7-8 pontos tételek) összekapcsolása
      const small = T.filter(t => t.z >= 6.9 && t.z <= 8.2 && t.s !== 'KEDVEZMÉNY');
      const w = t => t.s.length * t.z * 0.5;
      const par = small.map((_, i) => i), f = i => par[i] === i ? i : (par[i] = f(par[i]));
      for (let i = 0; i < small.length; i++) for (let j = i + 1; j < small.length; j++) {
        const a = small[i], b = small[j];
        if (Math.abs(a.y - b.y) > 10.5) continue;
        const gap = Math.max(a.x, b.x) - Math.min(a.x + w(a), b.x + w(b));
        if (gap <= (Math.abs(a.y - b.y) < 2 ? 4 : -2) || (Math.abs(a.x - b.x) <= 4)) par[f(i)] = f(j);
      }
      const groups = {};
      small.forEach((t, i) => (groups[f(i)] = groups[f(i)] || []).push(t));
      const blocks = Object.values(groups).map(g => {
        g.sort((a, b) => a.y - b.y || a.x - b.x);
        const lines = [];
        for (const t of g) { const l = lines.find(l => Math.abs(l.y - t.y) < 2); if (l) l.t.push(t); else lines.push({ y: t.y, t: [t] }); }
        lines.forEach(l => { l.t.sort((a, b) => a.x - b.x); l.s = l.t.map(t => t.s).join(' ').replace(/\s+([,.])/g, '$1').replace(/\s*-\s+/g, '-'); l.z = Math.max(...l.t.map(t => t.z)); });
        return { lines, x0: Math.min(...g.map(t => t.x)), y0: Math.min(...g.map(t => t.y)), y1: Math.max(...g.map(t => t.y)), text: lines.map(l => l.s).join(' ') };
      });
      for (const b of blocks.filter(b => /kedvezm/i.test(b.text))) {
        // a nagy szám a blokk mellett: "25 % kedvezmény minden LENOR öblítőre!*"
        const t = b.text.replace(/\s+%/g, '%').replace(/\*+/g, '').replace(/!$/, '').trim();
        if (/\d+%\s*kedvezm/i.test(t)) deals.push({ t, vf: pvf, vt: pvt, sec: headAt(b.y0) });
      }
      // ár -> legközelebbi termékblokk (mohó, egyedi párosítás)
      const prod = blocks.filter(b => !/kedvezm/i.test(b.text) && /[a-zá-ű]{3}/i.test(b.text));
      const cand = [];
      news.forEach((n, i) => prod.forEach((b, j) => {
        let d = Math.hypot(b.x0 - n.x, b.y0 - n.y);
        if (b.y1 < n.y - 20) d *= 3;
        if (d < 170) cand.push({ i, j, d });
      }));
      cand.sort((a, b) => a.d - b.d);
      const usedN = new Set(), usedB = new Set();
      for (const c of cand) {
        if (usedN.has(c.i) || usedB.has(c.j)) continue;
        usedN.add(c.i); usedB.add(c.j);
        const n = news[c.i], b = prod[c.j];
        const o = olds.filter(o => o.y < n.y && n.y - o.y < 22 && Math.abs(o.x - n.x) < 16).sort((a, b) => (n.y - a.y) - (n.y - b.y))[0];
        const name = [], conds = []; let q = '', u = '';
        for (const l of b.lines) {
          const s = l.s.trim();
          if (/Ft\s*\/\s*\d*\s*(g|kg|ml|l|db|m)\b/i.test(s) || /Ft\s*\/\s*1\s*db/i.test(s)) { u = u || s.replace(/\s+/g, ' '); continue; }
          if (/^(\d+\s*[x×]\s*)?\d+([.,]\d+)?\s*(-|–)?\s*(\d+([.,]\d+)?)?\s*(g|kg|ml|l|db|m|darabos)\.?$/i.test(s)) { q = q ? q + ', ' + s : s; continue; }
          if (/^\d+\)$/.test(s)) continue;
          if (/visszaváltási díj|^többféle|árnyalatban$|^\d+\) /.test(s)) { conds.push(s.replace(/^\d+\)\s*/, '')); continue; }
          name.push(s);
        }
        let nm = name.join(' ').replace(/\s+/g, ' ').replace(/\s*\d\)\s*/g, ' ').trim();
        if (!nm) continue;
        items.push({ n: nm, q, p: n.v, o: o && o.v > n.v ? o.v : null, u, k: conds.join(', '), vf: pvf, vt: pvt, sec: headAt(n.y), pg: p, src: url });
      }
    }
  }
  return { items, deals, pdfs: urls.map(u => decodeURIComponent(u.split('/').pop()).replace(/^[0-9a-f]{32}-/, '')) };
}

// A teljes eredmény JSON-ként a lap szövegébe kerül (get_page_text-tel kiolvasható):
async function mullerDump(urls) {
  const r = await mullerFlyers(urls);
  document.title = 'muller';
  document.body.innerHTML = '<article><pre id=x></pre></article>';
  document.getElementById('x').textContent = JSON.stringify(r);
  return r.items.length + ' termék, ' + r.deals.length + ' kedvezmény';
}
