// Winter billboard (Next game page): light snow drifting around the primetime billboard, a little snow
// piled on the lamp rail and the top of the sign, and frost that creeps in from the sign's edges and corners.
// On for cold-weather outdoor stadiums from December through February (e.g. Lambeau, Highmark); ?snow previews it.
// Visitors with reduced motion get the frost and snow caps without the falling snow or the frost animation.
(function(){
  var COLD = /Lambeau|Highmark|Soldier Field|Gillette|Arrowhead|GEHA|Empower|Acrisure|Huntington|MetLife|Lincoln Financial|Northwest Stadium|FedExField|M&T|Paycor|Cleveland/i;
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  window.ptWinter = function(P, m){
    var preview = /[?&]snow\b/.test(location.search);
    if(!preview && !(COLD.test((m && m.venue) || '') && /^(Dec|Jan|Feb)/.test(String((m && m.date) || '').replace(/^\w+,\s*/, '')))) return;
    var sign = P.querySelector('.pt'); if(!sign) return;
    P.classList.add('snowy');
    var back = mk('snowfx b'), front = mk('snowfx f'), frost = mk('frostfx'), cap = document.createElement('span'), hz = document.createElement('span');
    hz.className = 'frosthaze'; hz.setAttribute('aria-hidden', 'true');
    cap.className = 'ptcap'; cap.setAttribute('aria-hidden', 'true');
    P.insertBefore(back, P.firstChild); P.appendChild(front); P.appendChild(cap);
    sign.insertBefore(hz, sign.querySelector('.ptk')); P.insertBefore(frost, cap);
    cap.innerHTML = capSVG();
    Array.prototype.forEach.call(P.querySelectorAll('.lamp'), function(l){ // snow on top of each lamp shade and mount
      l.insertAdjacentHTML('beforeend', '<path d="M20.5 34 C22.5 30.6 27 29.8 32 30 C37 29.8 41.5 30.6 43.5 34 L45.5 36.6 C40 35 24 35 18.5 36.6 Z" fill="#f3f7fb"/>'
        + '<path d="M21 34.2 C26 33.2 38 33.2 43 34.2" stroke="#c4d2e2" stroke-width=".8" fill="none"/><path d="M25.5 1.5 C28 -.6 36 -.6 38.5 1.5 Z" fill="#f3f7fb"/>'); });
    requestAnimationFrame(function(){ sign.classList.add('frosty'); growFrost(frost, sign); if(!still) snow(P, back, front);
      var w0 = sign.offsetWidth; window.addEventListener('resize', function(){ if(sign.offsetWidth !== w0){ w0 = sign.offsetWidth; growFrost(frost, sign, true); } }); });
  };

  function mk(cls){ var c = document.createElement('canvas'); c.className = cls; c.setAttribute('aria-hidden', 'true'); return c; }
  function fit(c){ var r = c.getBoundingClientRect(), d = Math.min(2, window.devicePixelRatio || 1);
    c.width = Math.max(1, Math.round(r.width * d)); c.height = Math.max(1, Math.round(r.height * d));
    var x = c.getContext('2d'); x.setTransform(d, 0, 0, d, 0, 0); return {x: x, w: r.width, h: r.height}; }
  function rnd(a, b){ return a + Math.random() * (b - a); }

  // a soft, lumpy snow cap along the top of the billboard frame
  function capSVG(){
    var n = 26, d = 'M0 9', i, x, y;
    for(i = 0; i <= n; i++){ x = i / n * 100; y = 3.2 + Math.sin(i * 1.7) * 1.1 + Math.sin(i * 0.53) * 1.3 + rnd(-.5, .5); d += ' L' + x.toFixed(2) + ' ' + y.toFixed(2); }
    d += ' L100 9 Q99 11.5 96 10.6 L80 10.2 Q74 12.6 68 10.4 L40 10.3 Q33 12.2 27 10.5 L4 10.5 Q1 11.5 0 9 Z';
    return '<svg viewBox="0 0 100 13" preserveAspectRatio="none"><defs><linearGradient id="capg" x1="0" y1="0" x2="0" y2="1">'
      + '<stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#eef4fb"/><stop offset="1" stop-color="#b9c9dc"/></linearGradient></defs>'
      + '<path d="' + d + '" fill="url(#capg)"/></svg>';
  }

  // Snow: a few flakes behind the sign (only seen around it) and a few in front, drifting and swaying.
  function snow(P, back, front){
    var B, F, flakes = [], run = false, last = 0, raf = 0;
    function size(){ B = fit(back); F = fit(front); }
    size();
    var area = B.w * B.h, nBack = Math.round(Math.min(60, area / 2600)), nFront = Math.round(Math.min(26, area / 6500));
    function flake(layer, any){ var near = layer === F;
      return {L: layer, x: rnd(0, B.w), y: any ? rnd(-10, B.h) : rnd(-24, -4), r: near ? rnd(1.4, 2.8) : rnd(.6, 1.7),
        v: near ? rnd(18, 34) : rnd(9, 20), a: near ? rnd(.55, .9) : rnd(.35, .75), ph: rnd(0, 6.28), sw: rnd(.5, 1.4), amp: rnd(4, 14)}; }
    for(var i = 0; i < nBack; i++) flakes.push(flake(B, true));
    for(i = 0; i < nFront; i++) flakes.push(flake(F, true));
    function draw(t){
      var dt = last ? Math.min(.05, (t - last) / 1000) : 0; last = t;
      B.x.clearRect(0, 0, B.w, B.h); F.x.clearRect(0, 0, F.w, F.h);
      for(var i = 0; i < flakes.length; i++){ var f = flakes[i], c = f.L.x;
        f.y += f.v * dt; f.ph += f.sw * dt;
        if(f.y > f.L.h + 6){ flakes[i] = flake(f.L, false); continue; }
        var x = f.x + Math.sin(f.ph) * f.amp, fade = Math.min(1, (f.L.h + 6 - f.y) / 24);
        c.globalAlpha = f.a * fade; c.beginPath(); c.arc(x, f.y, f.r, 0, 6.2832);
        if(f.r > 2.2){ var g = c.createRadialGradient(x, f.y, 0, x, f.y, f.r); g.addColorStop(0, '#fff'); g.addColorStop(1, 'rgba(255,255,255,0)'); c.fillStyle = g; }
        else c.fillStyle = '#fff';
        c.fill(); }
      B.x.globalAlpha = F.x.globalAlpha = 1;
      if(run) raf = requestAnimationFrame(draw);
    }
    function go(on){ if(on === run) return; run = on; last = 0; if(on) raf = requestAnimationFrame(draw); else cancelAnimationFrame(raf); }
    if('IntersectionObserver' in window) new IntersectionObserver(function(e){ go(e[0].isIntersecting && !document.hidden); }).observe(P); else go(true);
    document.addEventListener('visibilitychange', function(){ var r = P.getBoundingClientRect(); go(!document.hidden && r.bottom > 0 && r.top < innerHeight); });
    window.addEventListener('resize', function(){ size(); });
  }

  // Frost: ice-crystal ferns that start in the corners and creep slowly along every edge (across the top and bottom
  // over about half a minute), with a frosted, grainy haze building up between the crystals as they form.
  // Two canvases cover the sign plus a PAD-wide margin: the haze (clipped to the sign) under the crystals
  // (which may reach ~5px past the frame).
  function growFrost(cv, sign, now){
    var PAD = 12, gen = cv.gen = (cv.gen || 0) + 1, fc = cv.fillCv;
    if(!fc){ fc = cv.fillCv = mk('frostfx'); cv.parentNode.insertBefore(fc, cv); }
    function place(el){ el.style.left = (sign.offsetLeft - PAD) + 'px'; el.style.top = (sign.offsetTop - PAD) + 'px';
      el.style.width = (sign.offsetWidth + 2 * PAD) + 'px'; el.style.height = (sign.offsetHeight + 2 * PAD) + 'px'; }
    place(cv); place(fc);
    var S = fit(cv), c = S.x, F = fit(fc).x, W = S.w - 2 * PAD, H = S.h - 2 * PAD, segs = [];
    c.translate(PAD, PAD); c.beginPath(); c.rect(-5, -5, W + 10, H + 10); c.clip(); // crystals reach at most ~5px past the frame
    F.translate(PAD, PAD); F.beginPath(); F.rect(0, 0, W, H); F.clip();             // the frosted haze stays on the sign
    // a frost fern: a nearly straight stem with short needles off alternating sides at about 60 degrees
    function branch(x, y, ang, len, depth, t0, w){
      var step = 2.2, n = Math.max(2, Math.round(len / step)), px = x, py = y, t = t0, a = ang, side = Math.random() < .5 ? -1 : 1,
        dur = depth ? 700 + len * 45 : 2400 + len * 60; // how long this stem or needle takes to grow
      for(var i = 1; i <= n; i++){
        a += rnd(-.045, .045);
        var nx = px + Math.cos(a) * step, ny = py + Math.sin(a) * step;
        t += step / len * dur;
        segs.push([px, py, nx, ny, t, Math.max(.4, w * (1 - i / n * .6)), depth]);
        if(depth < 2 && i > 1 && i < n && (n < 8 || i % 2 === 0) && Math.random() < (depth ? .55 : .9)){
          var rest = (n - i) * step, nl = Math.min(rest * rnd(.3, .5), depth ? 5 : 16) + rnd(1, 3);
          branch(nx, ny, a + side * rnd(.95, 1.12), nl, depth + 1, t, w * .6); side = -side; }
        px = nx; py = ny;
      }
    }
    var corners = [[0, 0], [W, 0], [0, H], [W, H]], SPREAD = 24000;
    var per = 2 * (W + H), seeds = Math.round(per / 4.5), i;
    for(i = 0; i < seeds; i++){
      var s = Math.random() * per, x, y, inward, edge;
      if(s < W){ x = s; y = 0; inward = Math.PI / 2; edge = 'top'; }
      else if(s < W + H){ x = W; y = s - W; inward = Math.PI; edge = 'side'; }
      else if(s < 2 * W + H){ x = s - W - H; y = H; inward = -Math.PI / 2; edge = 'bot'; }
      else { x = 0; y = s - 2 * W - H; inward = 0; edge = 'side'; }
      var dc = Math.min.apply(null, corners.map(function(k){ return Math.hypot(k[0] - x, k[1] - y); })) / Math.min(W, H);
      var near = Math.max(0, 1 - dc * 1.1), nb = Math.pow(near, 1.5);
      if(Math.random() > (edge === 'side' ? .35 + .65 * near : .5 + .5 * near)) continue;
      var len = H * (edge === 'top' ? .17 + .5 * nb : edge === 'bot' ? .17 + .6 * nb : .14 + .55 * nb) * rnd(.6, 1.1);
      // when it starts: the farther along the edge from a corner, the later, so the frost creeps toward the middle
      var along = edge === 'side' ? Math.min(y, H - y) / (H / 2) * 5000 : Math.min(x, W - x) / (W / 2) * SPREAD;
      var start = 300 + along * rnd(.85, 1.15) + rnd(0, 1800) + (Math.random() < .35 ? rnd(2000, 9000) : 0);
      var lean = x < W / 2 ? 1 : -1; if(edge === 'side') lean = y < H / 2 ? 1 : -1;
      var out = near > .3 && Math.random() < .28 ? rnd(1.5, 5) : 0;
      // some stems start just outside the frame and grow in across it
      branch(x - Math.cos(inward) * out, y - Math.sin(inward) * out, inward + lean * near * rnd(.1, .6) + rnd(-1, 1) * (1 - near * .5), len + out, 0, start, rnd(1.1, 1.7));
      // and near the corners, a few short needles poke outward past the edge
      if(near > .3 && Math.random() < .16) branch(x, y, inward + Math.PI + rnd(-.6, .6), rnd(4, 9), 1, start + rnd(600, 2000), rnd(.7, 1));
    }
    segs.sort(function(a, b){ return a[4] - b[4]; });
    var done = 0;
    function frame(t){ // draws only what has formed since the last frame
      F.lineCap = c.lineCap = 'round'; c.shadowColor = 'rgba(200,225,255,.9)'; c.shadowBlur = 3;
      for(; done < segs.length && segs[done][4] <= t; done++){ var s = segs[done], d = s[6];
        // frosted haze: a wide, faint smear along the crystal that builds up where crystals crowd together, plus ice grain
        F.strokeStyle = 'rgba(224,237,255,.05)'; F.lineWidth = d ? (d > 1 ? 6 : 9) : 16;
        F.beginPath(); F.moveTo(s[0], s[1]); F.lineTo(s[2], s[3]); F.stroke();
        for(var g = Math.random() < .5 ? 2 : 1; g--;){ F.fillStyle = 'rgba(236,245,255,' + rnd(.1, .35).toFixed(2) + ')';
          F.beginPath(); F.arc(s[2] + rnd(-8, 8), s[3] + rnd(-8, 8), rnd(.3, 1), 0, 6.2832); F.fill(); }
        c.strokeStyle = 'rgba(238,246,255,' + (d ? .62 : .82) + ')'; c.lineWidth = s[5];
        c.beginPath(); c.moveTo(s[0], s[1]); c.lineTo(s[2], s[3]); c.stroke(); }
    }
    if(still || now){ frame(Infinity); return; }
    var t0 = performance.now(); (function tick(){ var t = performance.now() - t0; if(gen !== cv.gen) return; frame(t); if(done < segs.length) requestAnimationFrame(tick); })();
  }
})();
