// One-day dress-up for the Gameday live / Records watch card: a string of C9 Christmas bulbs around the border
// (steady glow, no blinking) and falling snow that piles up on the top edge of the card and of each box in it.
// On only for the dates below (New York time); ?c9 previews it. live.js calls c9card(el) after each redraw.
// Visitors with reduced motion get the bulbs and settled snow without the falling flakes.
(function(){
  var DAYS = {'2026-12-25': 1};
  var preview = /[?&]c9\b/.test(location.search);
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  function on(){ if(preview) return true; try { return !!DAYS[new Intl.DateTimeFormat('en-CA', {timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'}).format(new Date())]; } catch(e){ return false; } }

  var P = 24, STEP = 3, FULL = 75; // canvas margin around the card, px per snow column, seconds until the snow is about full
  var GLOW = ['255,60,50', '60,220,100', '80,130,255', '255,160,50', '255,240,205'];
  var el = null, back, front, pile, bulbs, W = 0, H = 0, ledges = [], heights = {}, flakes = [], grown = still ? 1 : 0;
  var run = false, last = 0, drawn = 0, raf = 0, img = new Image(), ro = null;
  img.onload = function(){ if(el) drawBulbs(); };
  function rnd(a, b){ return a + Math.random() * (b - a); }
  function mk(c){ var v = document.createElement('canvas'); v.className = 'c9cv' + c; v.setAttribute('aria-hidden', 'true'); return v; }
  function fit(v, max){ var d = Math.min(max, window.devicePixelRatio || 1), w = W + 2 * P, h = H + 2 * P;
    v.width = Math.round(w * d); v.height = Math.round(h * d); v.style.width = w + 'px'; v.style.height = h + 'px';
    v.style.left = v.style.top = -(P + el.clientLeft) + 'px'; v.getContext('2d').setTransform(d, 0, 0, d, P * d, P * d); }
  function wipe(v){ var c = v.getContext('2d'); c.clearRect(-P, -P, W + 2 * P, H + 2 * P); return c; }

  window.c9card = function(e){
    if(!on()){ if(el){ go(false); [back, front, pile, bulbs].forEach(function(v){ v.remove(); }); el.classList.remove('c9'); if(ro) ro.disconnect(); el = null; } return; }
    var first = !el; el = e; el.classList.add('c9');
    if(!back){ back = mk(' bk'); front = mk(''); pile = mk(''); bulbs = mk(''); img.src = '/images/c9-bulbs.webp'; }
    [back, bulbs, pile, front].forEach(function(v){ el.appendChild(v); }); // the card's contents were just rewritten
    layout();
    if(!first) return;
    if('ResizeObserver' in window){ ro = new ResizeObserver(function(){ var r = el.getBoundingClientRect(); if(Math.abs(r.width - W) > .5 || Math.abs(r.height - H) > .5) layout(); }); ro.observe(el); }
    else window.addEventListener('resize', layout);
    if(still) return;
    if('IntersectionObserver' in window) new IntersectionObserver(function(x){ seen = x[0].isIntersecting; go(seen && !document.hidden); }).observe(el); else { seen = true; go(true); }
    document.addEventListener('visibilitychange', function(){ go(seen && !document.hidden); });
  };
  var seen = false;

  function layout(){
    if(!el) return;
    var r = el.getBoundingClientRect(); if(!r.width) return;
    W = r.width; H = r.height; fit(back, 1.5); fit(front, 1.5); fit(pile, 2); fit(bulbs, 2);
    // every edge snow can settle on: the card itself, plus the boxes in the zebra version
    ledges = [{x: 0, y: 0, w: W, max: 9}];
    if(el.classList.contains('idle')) Array.prototype.forEach.call(el.querySelectorAll('.lbtop,.lwh,.wlist>li,.lwn'), function(b){
      var q = b.getBoundingClientRect(); ledges.push({x: q.left - r.left, y: q.top - r.top, w: q.width, max: 10}); });
    ledges.forEach(function(l, k){
      var n = Math.ceil(l.w / STEP) + 1, s = heights[k];
      if(!s || s.n !== n){ s = heights[k] = {n: n, cap: [], bump: []}; var a = rnd(0, 6), b = rnd(0, 6), c = rnd(0, 6);
        for(var i = 0; i < n; i++){ var x = i * STEP, e = Math.min(x, l.w - x);
          s.cap.push((.72 + .16 * Math.sin(x / 31 + a) + .1 * Math.sin(x / 13 + b) + .05 * Math.sin(x / 6 + c)) * Math.sqrt(Math.max(0, Math.min(1, (e - 1) / 13)))); s.bump.push(0); } }
      l.s = s; });
    if(!still){ var nb = Math.min(180, W * H / 3400), nf = Math.min(56, W * H / 12500); flakes = [];
      for(var i = 0; i < nb; i++) flakes.push(flake(false, true)); for(i = 0; i < nf; i++) flakes.push(flake(true, true)); }
    drawBulbs(); drawPile();
  }

  function flake(near, any){
    var f = {n: near, x: rnd(-P, W + P), y: any ? rnd(-P, H) : rnd(-P - 20, -P), r: near ? rnd(1.1, 2) : rnd(1, 2.3), v: near ? rnd(24, 42) : rnd(16, 34),
      a: near ? rnd(.5, .85) : rnd(.7, 1), ph: rnd(0, 6.28), sw: rnd(.5, 1.3), amp: rnd(3, 11), l: null};
    if(near){ var c = ledges.filter(function(l){ return l.y > f.y + 20 && f.x > l.x + 4 && f.x < l.x + l.w - 4; }); if(c.length) f.l = c[Math.floor(Math.random() * c.length)]; }
    return f; }

  function height(l, i){ return l.max * Math.min(1.15, l.s.cap[i] * grown + l.s.bump[i] * Math.min(1, l.s.cap[i] * 1.6)); }

  function tick(t){
    var dt = last ? Math.min(.05, (t - last) / 1000) : 0; last = t;
    var B = wipe(back), F = wipe(front); B.fillStyle = F.fillStyle = '#fff';
    for(var i = 0; i < flakes.length; i++){ var f = flakes[i], c = f.n ? F : B;
      f.y += f.v * dt; f.ph += f.sw * dt; var x = f.x + Math.sin(f.ph) * f.amp;
      if(f.l){ var k = Math.round((x - f.l.x) / STEP);
        if(k > 1 && k < f.l.s.n - 2 && f.y >= f.l.y - height(f.l, k)){ var b = f.l.s.bump; // it lands: a small mound that later evens out
          b[k] = Math.min(.18, b[k] + .09); b[k - 1] = Math.min(.18, b[k - 1] + .05); b[k + 1] = Math.min(.18, b[k + 1] + .05); flakes[i] = flake(true, false); continue; } }
      if(f.y > H + P){ flakes[i] = flake(f.n, false); continue; }
      c.globalAlpha = f.a * Math.min(1, (H + P - f.y) / 20, (f.y + P + 20) / 20); c.beginPath(); c.arc(x, f.y, f.r, 0, 6.2832); c.fill(); }
    B.globalAlpha = F.globalAlpha = 1;
    grown += (1 - grown) * dt * 3 / FULL;
    if(t - drawn > 200){ drawn = t; ledges.forEach(function(l){ for(var i = 0; i < l.s.n; i++) l.s.bump[i] *= .985; }); drawPile(); }
    if(run) raf = requestAnimationFrame(tick);
  }
  function go(v){ if(v === run) return; run = v; last = 0; if(v) raf = requestAnimationFrame(tick); else cancelAnimationFrame(raf); }

  function lights(x){ return el.classList.contains('lit') && ((x > 4 && x < 70) || (x > W - 70 && x < W - 4)); } // the goal lights sit there

  function drawPile(){
    var c = wipe(pile);
    ledges.forEach(function(l, k){
      var g = c.createLinearGradient(0, l.y - l.max, 0, l.y + 3); g.addColorStop(0, '#fff'); g.addColorStop(.65, '#f1f6fc'); g.addColorStop(1, '#b4c6dc');
      var i, n = l.s.n, X = function(i){ return l.x + Math.min(l.w, i * STEP); };
      c.save(); if(!k && el.classList.contains('lit')){ c.beginPath(); c.rect(70, -P, W - 140, P * 2); c.clip(); }
      c.beginPath(); c.moveTo(X(0), l.y + 1);
      for(i = 0; i < n - 1; i++){ var y = l.y - height(l, i), y2 = l.y - height(l, i + 1); c.quadraticCurveTo(X(i), y, (X(i) + X(i + 1)) / 2, (y + y2) / 2); }
      c.lineTo(X(n - 1), l.y + 1);
      for(i = n - 1; i >= 0; i -= 2) c.lineTo(X(i), l.y + 1 + grown * l.s.cap[i] * (1.3 + 1.1 * Math.sin(i * .55 + k))); // soft, uneven lower lip
      c.closePath(); c.shadowColor = 'rgba(0,12,45,.45)'; c.shadowBlur = 3; c.shadowOffsetY = 1; c.fillStyle = g; if(grown > .01) c.fill(); c.restore(); });
  }

  // The string runs along the middle of the white border; bulbs point outward, evenly spaced, with a slight natural lean.
  function drawBulbs(){
    if(!img.complete || !img.naturalWidth) return;
    var c = wipe(bulbs), R = 11, w = W - 2, h = H - 2, a = w - 2 * R, b = h - 2 * R, q = Math.PI * R / 2, T = 2 * (a + b) + 4 * q;
    function at(s){ // point and outward angle (0 = up) at distance s clockwise from the top left
      var seg = [a, q, b, q, a, q, b, q], i = 0; while(s > seg[i] && i < 7) s -= seg[i++];
      var f = s / R, S = Math.sin, C = Math.cos;
      return i === 0 ? [R + s, 0, 0] : i === 1 ? [w - R + S(f) * R, R - C(f) * R, f] : i === 2 ? [w, R + s, Math.PI / 2] : i === 3 ? [w - R + C(f) * R, h - R + S(f) * R, Math.PI / 2 + f]
        : i === 4 ? [w - R - s, h, Math.PI] : i === 5 ? [R - S(f) * R, h - R + C(f) * R, Math.PI + f] : i === 6 ? [0, h - R - s, Math.PI * 1.5] : [R - C(f) * R, R - S(f) * R, Math.PI * 1.5 + f]; }
    c.save(); c.translate(1, 1);
    c.beginPath(); for(var s = 0; s <= T; s += 3){ var p = at(s), o = 1.1 * Math.sin(s / 7); c.lineTo(p[0] + Math.sin(p[2]) * o, p[1] - Math.cos(p[2]) * o); } c.closePath();
    c.strokeStyle = '#0d2a16'; c.lineWidth = 2.4; c.stroke(); c.strokeStyle = '#2f6b3d'; c.lineWidth = .8; c.stroke();
    var n = Math.round(T / 30 / 5) * 5, i, list = [];
    for(i = 0; i < n; i++){ p = at((i + .5) * T / n); if(!(p[1] < 2 && lights(p[0]))) list.push([p, i % 5, Math.sin(i * 2.4) * .12]); }
    list.forEach(function(z){ var p = z[0], x = p[0] + Math.sin(p[2]) * 10, y = p[1] - Math.cos(p[2]) * 10, g = c.createRadialGradient(x, y, 0, x, y, 17), k = GLOW[z[1]];
      g.addColorStop(0, 'rgba(' + k + ',.75)'); g.addColorStop(.45, 'rgba(' + k + ',.28)'); g.addColorStop(1, 'rgba(' + k + ',0)'); c.fillStyle = g; c.fillRect(x - 17, y - 17, 34, 34); });
    list.forEach(function(z){ var p = z[0]; c.save(); c.translate(p[0], p[1]); c.rotate(p[2] + Math.PI + z[2]); c.drawImage(img, z[1] * 48, 0, 48, 88, -6, -3, 12, 22); c.restore(); });
    c.restore();
  }
})();
