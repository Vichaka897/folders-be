// Същото разпознаване като server/fw/match.py – за статичната версия (GitHub Pages).
(function (root) {
  const UNIT_RE = /(\d+(?:[.,]\d+)?)\s*(kg|g|gr|l|cl|ml|st|stuks)\b/;
  const UNIT_RE_G = new RegExp(UNIT_RE.source, 'g');
  const STOP = new Set('de het een en of met van voor per alle soorten la le les et au'.split(' '));
  function norm(s) {
    s = (s || '').normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase();
    s = s.replace(/[®™'’]/g, '').replace(/-/g, ' ');
    return s.replace(/[^a-z0-9.,+% ]+/g, ' ').trim();
  }
  function qty(s) {
    const m = norm(s).match(UNIT_RE);
    if (!m) return null;
    const v = parseFloat(m[1].replace(',', '.')), u = m[2];
    if (u === 'kg') return [v * 1000, 'g'];
    if (u === 'g' || u === 'gr') return [v, 'g'];
    if (u === 'l') return [v * 1000, 'ml'];
    if (u === 'cl') return [v * 10, 'ml'];
    if (u === 'ml') return [v, 'ml'];
    return [v, 'st'];
  }
  function words(s) {
    return norm(s).replace(UNIT_RE_G, ' ').split(/[\s.,]+/).filter(w => w.length > 1 && !STOP.has(w) && !/^(\d+x?|x\d*)$/.test(w));  // 24x, 6x… = verpakking
  }
  function lcs(a, b) {
    if (!a.length || !b.length) return 0;
    let prev = new Array(b.length + 1).fill(0);
    for (let i = 1; i <= a.length; i++) {
      const cur = [0];
      for (let j = 1; j <= b.length; j++) cur[j] = a[i - 1] === b[j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], cur[j - 1]);
      prev = cur;
    }
    return prev[b.length];
  }
  const ratio = (a, b) => (a.length + b.length) ? 200 * lcs(a, b) / (a.length + b.length) : 100;
  function tokenSetRatio(a, b) {      // като rapidfuzz.fuzz.token_set_ratio
    const A = new Set(a.split(/\s+/).filter(Boolean)), B = new Set(b.split(/\s+/).filter(Boolean));
    if (!A.size || !B.size) return 0;
    const inter = [...A].filter(x => B.has(x)).sort();
    const dA = [...A].filter(x => !B.has(x)).sort(), dB = [...B].filter(x => !A.has(x)).sort();
    if (inter.length && (!dA.length || !dB.length)) return 100;
    const s = inter.join(' '), sa = [s, dA.join(' ')].filter(Boolean).join(' '), sb = [s, dB.join(' ')].filter(Boolean).join(' ');
    return Math.max(ratio(sa, sb), s ? ratio(s, sa) : 0, s ? ratio(s, sb) : 0);
  }
  function score(query, offer) {
    const qw = words(query);
    if (!qw.length) return 0;
    const text = norm([offer.brand, offer.name, offer.unit].filter(Boolean).join(' '));
    const ow = text.split(/[\s.,]+/);
    let hit = 0;
    for (const w of qw) {
      if (ow.includes(w)) hit += 1;
      else if (ow.some(o => o.startsWith(w) && o.length <= w.length + 3)) hit += 0.9;
      else if (w.length > 3 && ow.some(o => o.endsWith(w))) hit += 0.9;
      else if (ow.some(o => o.startsWith(w) || (w.length > 4 && o.includes(w)))) hit += 0.5;
    }
    const cover = hit / qw.length;
    if (cover < 0.7) return 0;
    let s = 70 * cover + 30 * tokenSetRatio(qw.join(' '), text) / 100;
    const q1 = qty(query), q2 = qty(text);
    if (q1 && q2 && q1[1] === q2[1]) s += Math.abs(q1[0] - q2[0]) / Math.max(q1[0], 1) < 0.1 ? 8 : -10;
    return Math.round(Math.min(s, 100) * 10) / 10;
  }
  function bestPerChain(query, offers, exclude, minScore = 62, top = 3) {
    exclude = exclude || new Set();
    const res = {};
    for (const o of offers) {
      if (exclude.has(o.chain + ':' + o.ext_id)) continue;
      const sc = score(query, o);
      if (sc >= minScore) (res[o.chain] = res[o.chain] || []).push({ ...o, score: sc });
    }
    for (const ch in res) {
      res[ch].sort((a, b) => (b.score - a.score) || ((a.price ?? 1e9) - (b.price ?? 1e9)));
      res[ch] = res[ch].slice(0, top);
    }
    return res;
  }
  const api = { norm, words, qty, score, bestPerChain, tokenSetRatio };
  if (typeof module !== 'undefined') module.exports = api; else root.FWMatch = api;
})(this);
