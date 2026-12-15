// Read-only backfill from the Yahoo Fantasy website, for use while the
// Fantasy API is waiting on Yahoo's approval.
//
// How to use: open https://football.fantasysports.yahoo.com/f1/887723 while
// signed in, open the browser console, paste this file, then run
//   await ffaScrape([1, 2, 3])      // weeks to pull
// It downloads matchups.csv and rosters.csv. Import them with
//   ffa import-web matchups.csv rosters.csv
//
// It only GETs the public matchup pages you can already see. It never
// submits forms or changes anything in the league. Weeks that are still in
// progress are skipped (Yahoo only shows the "Week N Recap" layout once a
// week is final).
(() => {
  const LEAGUE = location.pathname.split('/')[2] || '887723';
  const num = s => { const v = parseFloat((s || '').replace(/[^\d.\-]/g, '')); return isNaN(v) ? null : v; };

  function parse(doc, week) {
    const ids = [], names = {};
    for (const a of doc.querySelectorAll('#matchup-header a')) {
      const h = (a.getAttribute('href') || '').split('?')[0];
      if (!new RegExp(`/f1/${LEAGUE}/\\d+$`).test(h)) continue;
      const id = +h.split('/').pop();
      if (!ids.includes(id)) ids.push(id);
      if (a.textContent.trim()) names[id] = a.textContent.trim();
    }
    const head = doc.querySelector('table.M-a');
    const tot = head ? [...head.rows].find(r => r.cells.length === 3 && /vs/.test(r.cells[1].textContent)) : null;
    const txt = doc.body.textContent.replace(/\s+/g, ' ');
    const orig = txt.match(/([\d.]+) Orig Proj ([\d.]+)/);
    const players = [];
    for (const [tid, slotDefault] of [['statTable1', null], ['statTable2', 'BN']]) {
      const t = doc.getElementById(tid); if (!t) continue;
      for (const r of [...t.rows].slice(1)) {
        const c = r.cells; if (c.length < 10) continue;
        const slot = slotDefault || c[5].textContent.trim();
        for (const [side, pc, projc, ptsc] of [[0, 1, 2, 3], [1, 9, 8, 7]]) {
          const a = c[pc].querySelector('a.name'); if (!a) continue;
          const tp = [...c[pc].querySelectorAll('span')].map(s => s.textContent.trim())
            .find(s => /^[A-Za-z]{2,3} - [A-Z\/,]+$/.test(s)) || '';
          const st = ((c[pc].querySelector('.player-status') || {}).textContent || '')
            .replace(/Video Forecast|New Player Note|No new player Notes|Player Note/g, '').trim();
          players.push({ side, slot, name: a.textContent.trim(), nfl: tp.split(' - ')[0].toUpperCase(),
            pos: (tp.split(' - ')[1] || '').split(',')[0], status: st,
            proj: num(c[projc].textContent), pts: num(c[ptsc].textContent) });
        }
      }
    }
    return { week, ids: ids.slice(0, 2), names, totals: tot ? [num(tot.cells[0].textContent), num(tot.cells[2].textContent)] : null,
      origProj: orig ? [+orig[1], +orig[2]] : null, final: /Week \d+ Recap/.test(txt), players };
  }

  function toCsv(data) {
    const q = s => /[",]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    const m = ['week,team_id,team_name,points,projected,opp_team_id,opp_points,final'];
    const r = ['week,team_id,slot,player,position,nfl_team,status,points,projected'];
    for (const d of data) {
      for (const s of [0, 1]) m.push([d.week, d.ids[s], q(d.names[d.ids[s]] || ''), d.totals[s],
        d.origProj ? d.origProj[s] : '', d.ids[1 - s], d.totals[1 - s], 'True'].join(','));
      for (const p of d.players) r.push([d.week, d.ids[p.side], p.slot, q(p.name), p.pos, p.nfl, q(p.status),
        p.pts ?? '', p.proj ?? ''].join(','));
    }
    return [m.join('\n'), r.join('\n')];
  }

  function download(name, text) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    a.download = name; a.click();
  }

  window.ffaScrape = async (weeks, { teams = 10, delayMs = 400, save = true } = {}) => {
    const out = [];
    for (const w of weeks) {
      const seen = new Set();
      for (let t = 1; t <= teams; t++) {
        if (seen.has(t)) continue;
        const html = await fetch(`/f1/${LEAGUE}/matchup?week=${w}&mid1=${t}`, { credentials: 'include' }).then(r => r.text());
        const d = parse(new DOMParser().parseFromString(html, 'text/html'), w);
        if (d.ids.length === 2) d.ids.forEach(x => seen.add(x)); else seen.add(t);
        if (d.final && d.totals && d.ids.length === 2) out.push(d);
        await new Promise(r => setTimeout(r, delayMs));
      }
    }
    const [m, r] = toCsv(out);
    if (save) { download('matchups.csv', m); download('rosters.csv', r); }
    console.log(`ffaScrape: ${out.length} final matchups from weeks ${weeks.join(', ')}`);
    return { matchups: m, rosters: r, count: out.length };
  };
})();
