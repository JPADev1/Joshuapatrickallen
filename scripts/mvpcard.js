// "The case for Josh Allen for MVP": a multi-page share card (drawn inside scripts/share.js) and its section on the stats page.
// Page 1 is the current order, then one page per column of the formula, then a page that adds it all up.
// Everything is worked out here from the inputs in mvp.json (stats-data branch first, then data/ on main), so an update needs no deploy.
(function(){
  var W = 1080, GOLD = '#e9c46a', SOFT = '#e1e6f8', MUTE = '#a0afd7', X = 60, IN = W - 120;
  var pct = function(r){ return (r[0] + r[2] / 2) / (r[0] + r[1] + r[2]); }, max = function(a){ return Math.max.apply(null, a); };
  var rec = function(r){ return r[0] + '-' + r[1] + (r[2] ? '-' + r[2] : ''); }, p3 = function(v){ return v.toFixed(3).replace(/^0/, ''); };
  var f1 = function(v){ return (v < 0 ? '\u2212' : '') + (Math.abs(v) + 1e-9).toFixed(1); };
  // Columns: k key, s short heads for the last page, w weight, v value, show what's printed, how the math in words
  var COLS = [
    {k: 'without', s: ['Without', 'him'], w: 30, t: 'Take away his points', v: function(p){ return pct(p.rec) - pct(p.without); }, show: function(p){ return rec(p.rec) + ' \u2192 ' + rec(p.without); },
      how: 'A touchdown is 6 points and a two-point conversion is 2. We erased every one he threw, ran in or caught from the final scores, then redid his team\u2019s record. The biggest drop in win percentage gets 30.'},
    {k: 'points', s: ['Points'], w: 25, t: 'Points he\u2019s responsible for', v: function(p){ return p.td * 6 + p.two * 2; }, show: function(p){ return (p.td * 6 + p.two * 2) + ' points'; },
      how: 'Every touchdown he threw, ran in or caught is 6 points, and every two-point conversion is 2. The leader gets all 25 and everyone else gets a share of it.'},
    {k: 'record', s: ['Team', 'record'], w: 25, t: 'Team record', v: function(p){ return pct(p.rec); }, show: function(p){ return rec(p.rec); },
      how: 'His team\u2019s win percentage, compared with the best of the five. The best record gets all 25.'},
    {k: 'title', s: ['Titles'], w: 20, t: 'Division and No. 1 seed', v: function(p){ return p.title; }, show: function(p){ return p.titleText; },
      how: 'Holding the conference\u2019s No. 1 seed is worth 20. Winning only the division is worth 10. Anything else is 0.'},
    {k: 'opp', s: ['Sched-', 'ule'], w: 5, t: 'Strength of schedule', v: function(p){ return p.opp; }, show: function(p){ return p3(p.opp); },
      how: 'The combined win percentage of every team he\u2019s faced, leaving out their games against his team. The toughest schedule gets all 5.'},
    {k: 'vs', s: ['Vs playoff', 'teams'], w: 10, t: 'Record vs playoff teams', v: function(p){ return p.vs[0] / (p.vs[0] + p.vs[1]); }, show: function(p){ return rec([p.vs[0], p.vs[1], 0]); },
      how: 'His record against teams in the playoff field right now, counting only games he played. The best win percentage gets all 10.'},
    {k: 'epa', s: ['EPA'], w: 20, t: 'Expected points added', v: function(p){ return p.epa; }, show: function(p){ return p.epa.toFixed(1) + ' EPA'; },
      how: 'EPA is how many points each play was worth compared with what\u2019s expected. We add up his passing, running and catching for the season. The leader gets all 20.'},
    {k: 'to', s: ['Turn-', 'overs'], w: -.25, t: 'Turnovers that hurt', v: function(p){ return p.toPts; }, show: function(p){ return p.toText; },
      how: 'We followed every interception and lost fumble. If the other team scored on that play or its next drive, each point costs him a quarter point. No score, no penalty.'}
  ];
  function score(D){
    var P = D.players.map(function(p){ return {p: p, pts: [], run: [], total: 0}; });
    COLS.forEach(function(c){ var m = max(D.players.map(c.v)); P.forEach(function(r){ var v = c.v(r.p), s = c.k === 'to' ? v * c.w : c.k === 'title' ? v / 2 * c.w : v / m * c.w;
      r.pts.push(s); r.total += s; r.run.push(r.total); }); });
    return P.sort(function(a, b){ return b.total - a.total; });
  }
  var FULL = COLS.reduce(function(a, c){ return a + Math.max(0, c.w); }, 0);
  function card(D){
    var S = score(D), a = S.filter(function(r){ return r.p.name === 'Josh Allen'; })[0], first = S[0] === a, o = first ? S[1] : S[0];
    return {chip: 'MVP Math', title: 'The case for Josh Allen for MVP', mvp: D, url: '#mvp',
      share: 'The case for Josh Allen for MVP: ' + f1(a.total) + ' points by our math, ' + (first ? 'ahead of ' : 'behind ') + o.p.name + ' at ' + f1(o.total)};
  }
  function pages(d){
    var n = COLS.length + 2, S = score(d.mvp), out = [];
    for(var i = 0; i < n; i++){ var o = {}; for(var k in d) o[k] = d[k]; o.pg = i; o.pages = n;
      o.items = i && i < n - 1 ? [{t: COLS[i - 1].t}].concat(S.map(function(r){ return {t: r.p.name + ' ' + COLS[i - 1].show(r.p) + ', ' + f1(r.pts[i - 1]) + ' points'}; }))
        : S.map(function(r, j){ return {t: (j + 1) + '. ' + r.p.name + ' ' + f1(r.total)}; }); // read out by screen readers
      out.push(o); }
    return out;
  }
  // H: drawing helpers from share.js {F, fit, shadowed}
  function draw(c, d, H){
    var S = score(d.mvp), i = d.pg || 0, last = i === COLS.length + 1, cov = !i, F = H.F;
    var g = c.createLinearGradient(0, 0, 0, 1350), a = cov ? .4 : last ? .2 : .25, b = cov ? .56 : last ? .36 : .41;
    g.addColorStop(a, 'rgba(4,14,48,0)'); g.addColorStop(b, 'rgba(4,14,48,.9)'); g.addColorStop(1, 'rgba(4,14,48,.97)');
    c.fillStyle = g; c.fillRect(0, 0, W, 1350);
    function text(s, x, y, f, col, al){ c.font = f; c.fillStyle = col; c.textAlign = al || 'left'; c.fillText(s, x, y); }
    function para(s, y, size, n, col, it){ var t = H.fit(c, s, it, 500, size, 24, IN, n); c.textAlign = 'left'; c.font = F(it, 500, t.size); c.fillStyle = col; t.lines.forEach(function(l, k){ c.fillText(l, X, y + k * t.lh); }); return y + t.lines.length * t.lh; }
    function bar(x, y, w, h, col){ c.fillStyle = col; c.beginPath(); if(c.roundRect) c.roundRect(x, y, Math.max(w, h), h, h / 2); else c.rect(x, y, Math.max(w, h), h); c.fill(); }
    function rule(y, tx){ c.fillStyle = GOLD; c.fillRect(X, y, 300, 2); c.textBaseline = 'middle'; text(tx, W - X, y, F(0, 700, 26), GOLD, 'right'); c.textBaseline = 'top'; }
    var pgText = 'Page ' + (i + 1) + ' of ' + d.pages, y;
    c.textBaseline = 'top';
    if(cov){
      y = 640; H.shadowed(c, function(){ text('The case for', X, y, F(1, 500, 44), SOFT); });
      H.shadowed(c, function(){ text('Josh Allen for MVP', X, y + 48, F(0, 700, 84), '#fff'); }); y += 158;
      rule(y, pgText); y += 24;
      text('The order right now, by our math', X, y, F(1, 500, 32), SOFT); y += 54;
      S.forEach(function(r, j){ var me = r.p.name === 'Josh Allen', col = me ? GOLD : '#fff';
        text(String(j + 1), X, y, F(0, 700, 38), me ? GOLD : MUTE); text(r.p.name, X + 46, y, F(0, 700, 38), col); text(f1(r.total), W - X, y, F(0, 700, 38), col, 'right');
        bar(X + 46, y + 48, IN - 46, 8, 'rgba(160,175,215,.22)'); bar(X + 46, y + 48, (IN - 46) * r.total / FULL, 8, me ? GOLD : '#7f9be0'); y += 72; });
      y = para('Eight columns, ' + FULL + ' possible points. Swipe for the math.', y + 6, 30, 2, SOFT, 1);
    } else if(!last){
      var q = COLS[i - 1], ix = i - 1, neg = q.k === 'to', R = S.slice().sort(function(m, n){ return n.pts[ix] - m.pts[ix]; }), big = max(S.map(function(r){ return Math.abs(r.pts[ix]); })), rk = 0;
      y = 484; var tt = H.fit(c, q.t, 0, 700, 64, 44, IN, 1);
      H.shadowed(c, function(){ text('Column ' + i + ' of ' + COLS.length + (neg ? '  \u00b7  \u2212\u00bc for each point given up' : '  \u00b7  Worth ' + q.w + ' of ' + FULL + ' points'), X, y, F(1, 700, 34), GOLD); });
      H.shadowed(c, function(){ text(tt.lines[0], X, y + 44, F(0, 700, tt.size), '#fff'); }); y += 134;
      rule(y, pgText); y += 22;
      y = para(q.how, y, 30, 4, SOFT, 0) + 20;
      text('This column', 800, y, F(1, 500, 24), MUTE, 'right'); text(i === 1 ? 'Total' : 'Total so far', W - X, y, F(1, 500, 24), MUTE, 'right'); y += 36;
      R.forEach(function(r){ var me = r.p.name === 'Josh Allen', col = me ? GOLD : '#fff';
        text(r.p.name, X, y, F(0, 700, 31), col); text(q.show(r.p), 655, y + 1, F(0, 500, 28), me ? GOLD : SOFT, 'right');
        text(f1(r.pts[ix]), 800, y - 2, F(0, 700, 34), col, 'right'); text(f1(r.run[ix]), W - X, y, F(0, 500, 31), me ? GOLD : SOFT, 'right');
        bar(X, y + 42, 740, 6, 'rgba(160,175,215,.22)'); if(r.pts[ix]) bar(X, y + 42, 740 * Math.abs(r.pts[ix]) / big, 6, neg ? '#e5607a' : me ? GOLD : '#7f9be0'); y += 64; });
      y += 8; text(neg ? 'How to read it' : q.k === 'without' ? 'Why win percentage?' : 'What could change', X, y, F(0, 700, 28), GOLD); y = para(d.mvp.next[q.k] || '', y + 36, 28, 3, SOFT, 1);
    } else {
      y = 420; H.shadowed(c, function(){ text('All eight columns', X, y, F(1, 500, 38), SOFT); text('Putting it all together', X, y + 42, F(0, 700, 68), '#fff'); }); y += 138;
      rule(y, pgText); y += 24;
      var cw = IN / COLS.length;
      c.textAlign = 'center'; COLS.forEach(function(q, k){ var x = X + cw * (k + .5), two = q.s.length > 1;
        q.s.forEach(function(s, m){ text(s, x, y + (two ? m * 25 : 25), F(0, 700, 22), SOFT, 'center'); });
        text(q.k === 'to' ? '\u2212\u00bc a pt' : 'of ' + q.w, x, y + 54, F(1, 500, 22), MUTE, 'center'); }); y += 94;
      S.forEach(function(r, j){ var me = r.p.name === 'Josh Allen', col = me ? GOLD : '#fff';
        c.fillStyle = me ? 'rgba(233,196,106,.16)' : 'rgba(160,175,215,.1)'; c.beginPath(); if(c.roundRect) c.roundRect(X - 20, y, IN + 40, 96, 14); else c.rect(X - 20, y, IN + 40, 96); c.fill();
        text((j + 1) + '. ' + r.p.name, X, y + 8, F(0, 700, 34), col); text(f1(r.total), W - X, y + 4, F(0, 700, 42), col, 'right');
        r.pts.forEach(function(v, k){ text(f1(v), X + cw * (k + .5), y + 55, F(0, 500, 29), v < 0 ? '#ff8fa3' : me ? GOLD : SOFT, 'center'); }); y += 106; });
      y = para('Add the first seven columns and take off the turnovers. ' + (d.mvp.final || ''), y + 6, 27, 3, SOFT, 1);
    }
    text('Fan-made formula  \u00b7  Stats through ' + d.mvp.asOf + (last ? '  \u00b7  Rows can be off by 0.1 from rounding' : ''), W / 2, 1304, F(0, 500, 22), MUTE, 'center');
    return y;
  }
  window.JPAMvp = {card: card, pages: pages, draw: draw, score: score, cols: COLS};
  // The section on the stats page
  var el = document.getElementById('mvp'); if(!el) return;
  function get(u){ return fetch(u, {cache: 'no-store'}).then(function(r){ if(!r.ok) throw 0; return r.json(); }); }
  get('https://raw.githubusercontent.com/JPADev1/Joshuapatrickallen/stats-data/mvp.json').catch(function(){ return get('data/mvp.json'); }).then(function(D){
    if(D.hide || !window.JPAShare) return;
    var e = function(s){ return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }, d = card(D);
    el.innerHTML = '<div class="recap-top"><h2 class="sec" id="mvp-h">MVP race</h2>' + JPAShare.btn(d, d.title) + '</div>'
      + '<p class="note recap-sub"><b>' + e(d.title) + '.</b> Our own MVP formula: eight columns, ' + FULL + ' possible points. Share opens a ' + (COLS.length + 2) + '-page card that walks through the math. Stats through ' + e(D.asOf) + '.</p>'
      + '<ol class="mvpl">' + score(D).map(function(r, i){ return '<li' + (r.p.name === 'Josh Allen' ? ' class="me"' : '') + '><span>' + (i + 1) + '. ' + e(r.p.name) + '</span><b>' + f1(r.total) + '</b><i style="width:' + (r.total / FULL * 100).toFixed(1) + '%"></i></li>'; }).join('') + '</ol>';
    el.hidden = false; if(location.hash === '#mvp') el.scrollIntoView();
  }).catch(function(){});
})();
