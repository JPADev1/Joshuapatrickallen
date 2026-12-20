// Christmas billboard (Next game page). The billboard is built into the 2nd story of a lit-up house (the user's photos).
// It plays once when the billboard comes into view: the house sits dark, an old RV rolls in and plows into the trash cans,
// the lights spark, flicker and come on, then a flaming sleigh streaks across the moon. A Replay button plays it again.
// On for the Christmas Day game; ?xmas previews it. Visitors with reduced motion get the finished, lit scene.
(function(){
  var W = 560, H = 616;                       // scene units (the photo, cropped, with the 2nd story stretched for the sign)
  var SIGN = {x: 30, y: 220, w: 502, h: 104}; // where the 2nd-story windows were
  var MOON = {x: 270, y: 66, r: 54};
  var GY = 602;                               // where the RV's tires meet the snow
  var RVW = 320, RVH = 123, RVK = RVW / 640;  // RV sprite is 640 x 246
  var WHEELS = [[216.1, 210.3], [550.3, 215.5]], WR = 29.7;
  var IMG = 'images/xmas/', still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  // timeline (ms)
  var T_RV = 500, V0 = 190, HIT_X = 316, STOP_X = 466, T_SLEIGH = 7300, SLEIGH_MS = 2400, T_END = 10400;
  var T_HIT = T_RV + (HIT_X + 10) / V0 * 1000, DEC = V0 * V0 / (2 * (STOP_X - HIT_X)), T_STOP = T_HIT + V0 / DEC * 1000;
  // lights: [time, level] steps, the last step ramps up; each jump up throws sparks
  var FLICK = [[0,0],[5000,0],[5020,.6],[5100,.04],[5300,.04],[5320,.85],[5390,.1],[5550,.1],[5570,1],[5630,.35],[5700,.9],[5740,.55],[5920,1]];

  window.ptXmas = function(P, m, txt){
    P.classList.add('xmw');
    P.innerHTML = '<div class="xm"><canvas class="xmb" aria-hidden="true"></canvas>'
      + '<div class="xmsign"><div class="xmbd"><span class="ptk">' + esc(txt.kicker) + '</span><b>' + esc(txt.title) + '</b>'
      + (txt.sub ? '<span class="ptn">' + esc(txt.sub) + '</span>' : '') + '</div><i class="xmdim"></i></div>'
      + '<canvas class="xmf" aria-hidden="true"></canvas><button type="button" class="xmre" hidden>&#8635; Replay</button></div>';
    var box = P.querySelector('.xm'), cb = box.querySelector('.xmb'), cf = box.querySelector('.xmf'),
      dim = box.querySelector('.xmdim'), re = box.querySelector('.xmre');
    var names = ['scene_off','scene_on','rv_off','rv_on','wheel0_off','wheel0_on','wheel1_off','wheel1_on','sleigh'], I = {}, left = names.length;
    names.forEach(function(n){ var im = new Image(); im.decoding = 'async'; im.onload = im.onerror = function(){ if(--left === 0) ready(); }; im.src = '/' + IMG + n + '.webp'; I[n] = im; });

    var B, F, S = 1, t = 0, last = 0, run = false, seen = false, raf = 0, played = false;
    var cans, bits, sparks, fire, snow, Lprev = 0;
    function fit(){
      var w = box.clientWidth, d = Math.min(2, window.devicePixelRatio || 1);
      box.style.setProperty('--u', (w / W) + 'px');
      [cb, cf].forEach(function(c){ c.width = Math.round(w * d); c.height = Math.round(w * H / W * d); });
      S = w / W * d; B = cb.getContext('2d'); F = cf.getContext('2d');
    }
    function reset(){
      t = 0; Lprev = 0; sparks = []; fire = []; bits = [];
      cans = [mkCan(331, 0), mkCan(362, 1)];
      snow = []; for(var i = 0; i < 46; i++) snow.push(flake(true));
    }
    function ready(){
      fit(); reset();
      window.addEventListener('resize', function(){ fit(); if(!run) draw(); });
      re.onclick = function(){ re.hidden = true; reset(); played = true; go(true); };
      if(still){ t = T_END; settle(); draw(); return; }
      draw();
      if('IntersectionObserver' in window) new IntersectionObserver(function(e){ seen = e[0].isIntersecting; go(seen && !document.hidden); }, {threshold: .3}).observe(box);
      else { seen = true; go(true); }
      document.addEventListener('visibilitychange', function(){ go(seen && !document.hidden); });
    }
    function go(on){ if(on === run) return; run = on; last = 0; if(on) raf = requestAnimationFrame(tick); else cancelAnimationFrame(raf); }
    function tick(now){
      var dt = last ? Math.min(50, now - last) : 16; last = now;
      if(t < T_END + 400) step(dt); else stepSnow(dt / 1000);
      draw();
      if(t >= T_END && re.hidden && !still) re.hidden = false;
      if(run) raf = requestAnimationFrame(tick);
    }
    // jump straight to the end (reduced motion): cans already knocked over, RV parked, lights on
    function settle(){ cans.forEach(function(c){ c.hit = true; c.y = c.gy - c.w * .5; c.ang = Math.PI / 2; c.x = c.k ? 410 : 480; c.rest = true;
      c.lid.off = true; c.lid.x = c.k ? 280 : 520; c.lid.y = c.lid.gy; c.lid.ang = 0; c.lid.rest = true; }); }

    // ---------- the scene ----------
    function level(ms){ // how lit the house is
      for(var i = FLICK.length - 1; i >= 0; i--) if(ms >= FLICK[i][0]){
        if(i === FLICK.length - 2){ var a = FLICK[i], b = FLICK[i + 1]; return a[1] + (b[1] - a[1]) * Math.min(1, (ms - a[0]) / (b[0] - a[0])); }
        return FLICK[i][1]; }
      return 0;
    }
    function rvFront(ms){
      if(ms < T_RV) return -12;
      if(ms < T_HIT) return -10 + V0 * (ms - T_RV) / 1000;
      if(ms < T_STOP){ var s = (ms - T_HIT) / 1000; return HIT_X + V0 * s - DEC * s * s / 2; }
      return STOP_X;
    }
    function rvPitch(ms){ // nose dips while braking, then the body rocks back and settles
      if(ms > T_HIT && ms < T_STOP) return .018 * Math.min(1, (ms - T_HIT) / 250);
      if(ms >= T_STOP){ var s = (ms - T_STOP) / 1000; return .018 * Math.exp(-s * 4.5) * Math.cos(s * 17); }
      return 0;
    }
    function step(dt){
      var t0 = t; t += dt; var s = dt / 1000;
      var fx = rvFront(t), v = (rvFront(t) - rvFront(t0)) / s;
      cans.forEach(function(c){ if(!c.hit && fx >= c.x - c.w / 2){ hitCan(c, v); } physCan(c, s, fx); physLid(c.lid, s); });
      bits.forEach(function(b){ b.vy += 900 * s; b.x += b.vx * s; b.y += b.vy * s; b.a += b.va * s;
        if(b.y > b.g){ b.y = b.g; b.vy *= -.25; b.vx *= .5; b.va *= .5; } });
      var L = level(t);
      if(L - Lprev > .3) burst(L);
      Lprev = L;
      sparks = sparks.filter(function(p){ p.life -= s; p.px = p.x; p.py = p.y; p.vy += 650 * s; p.x += p.vx * s; p.y += p.vy * s; return p.life > 0; });
      if(t > T_SLEIGH && t < T_SLEIGH + SLEIGH_MS + 200){ var q = sleighAt(t); for(var i = 0; i < 7; i++) fire.push(flame(q)); }
      fire = fire.filter(function(p){ p.age += s; p.x += p.vx * s; p.y += p.vy * s; p.vy -= 18 * s; p.vx *= (1 - .9 * s); return p.age < p.life; });
      stepSnow(s);
    }
    function stepSnow(s){ snow.forEach(function(f, i){ f.y += f.v * s; f.ph += f.sw * s; if(f.y > H + 4) snow[i] = flake(false); }); }
    function flake(any){ return {x: Math.random() * W, y: any ? Math.random() * H : -6, r: .6 + Math.random() * 1.5, v: 10 + Math.random() * 18,
      ph: Math.random() * 6.3, sw: .5 + Math.random(), amp: 3 + Math.random() * 8, a: .35 + Math.random() * .5}; }

    // ---------- trash cans ----------
    function mkCan(x, k){ return {k: k, x: x, y: GY + 4, gy: GY + (k ? 12 : 4), w: 29, h: 40, ang: 0, va: 0, vx: 0, vy: 0, hit: false, air: false, rest: false,
      lid: {x: x, y: GY + 4 - 40, gy: GY + (k ? 7 : 9), ang: 0, va: 0, vx: 0, vy: 0, off: false, rest: false}}; }
    function hitCan(c, v){
      c.hit = true; c.air = true;
      c.vx = c.k ? v * .42 : v * .85; c.vy = c.k ? -500 : -380; c.va = c.k ? 13 : 9;
      var l = c.lid; l.off = true; l.x = c.x; l.y = c.y - c.h; l.vx = c.k ? -70 : v * .6; l.vy = c.k ? -620 : -560; l.va = c.k ? -18 : 15;
      for(var i = 0; i < 20; i++) bits.push({x: c.x + (Math.random() - .5) * 14, y: c.y - c.h * .8, vx: v * .6 + (Math.random() - .3) * 220,
        vy: -120 - Math.random() * 260, a: Math.random() * 6, va: (Math.random() - .5) * 18, g: GY + 2 + Math.random() * 10,
        w: 2 + Math.random() * 4, h: 1.5 + Math.random() * 3, c: ['#d9d2c0','#8a7f6a','#3d6b3a','#b44a2e','#cfc8b8','#2f3640'][i % 6]});
    }
    function physCan(c, s, fx){
      if(!c.hit || c.rest) return;
      c.vy += 1100 * s; c.x += c.vx * s; c.y += c.vy * s; c.ang += c.va * s;
      var lie = c.y > GY - c.w * .5 - 1;
      if(c.y > c.gy - c.w * .5 && c.vy > 0){ // lands on its side
        c.y = c.gy - c.w * .5; c.vy = -c.vy * .3; c.vx *= .55; c.va *= .4;
        if(Math.abs(c.vy) < 60){ c.vy = 0; c.air = false; }
      }
      if(!c.air){ c.vx -= Math.sign(c.vx) * Math.min(Math.abs(c.vx), 700 * s);
        var tgt = Math.round(c.ang / Math.PI - .5) * Math.PI + Math.PI / 2; c.ang += (tgt - c.ang) * Math.min(1, 9 * s);
        if(Math.abs(c.vx) < 2 && Math.abs(tgt - c.ang) < .01){ c.ang = tgt; c.rest = true; } }
      if(!c.k && c.x < fx + c.w * .4) c.x = fx + c.w * .4; // the near can lands in front of the RV; the other gets shoved along
    }
    function physLid(l, s){
      if(!l.off || l.rest) return;
      l.vy += 1100 * s; l.x += l.vx * s; l.y += l.vy * s; l.ang += l.va * s;
      if(l.y > l.gy && l.vy > 0){ l.y = l.gy; l.vy = -l.vy * .35; l.vx *= .6; l.va *= .5;
        if(Math.abs(l.vy) < 50){ l.vy = 0; l.vx *= .8; } }
      if(l.y >= l.gy && l.vy === 0){ l.vx -= Math.sign(l.vx) * Math.min(Math.abs(l.vx), 500 * s); l.ang *= Math.max(0, 1 - 10 * s); l.va = 0;
        if(Math.abs(l.vx) < 2 && Math.abs(l.ang) < .01) l.rest = true; }
    }
    function mix(a, b, k){ return 'rgb(' + [0,1,2].map(function(i){ return Math.round(a[i] + (b[i] - a[i]) * k); }).join(',') + ')'; }
    function drawCan(g, c, L){
      var hw = c.w / 2, top = c.w * .56;
      var dark = [[22,27,34],[44,51,60],[70,79,90],[34,40,48]], lit = [[86,80,72],[170,162,148],[236,228,212],[120,112,100]];
      g.save(); g.translate(c.x, c.y); g.rotate(c.ang);
      var gr = g.createLinearGradient(-top, 0, top, 0);
      [[0,0],[.3,2],[.55,1],[1,3]].forEach(function(st){ gr.addColorStop(st[0], mix(dark[st[1]], lit[st[1]], L)); });
      g.fillStyle = gr; g.beginPath(); g.moveTo(-hw + 1, 0); g.lineTo(hw - 1, 0); g.lineTo(top, -c.h); g.lineTo(-top, -c.h); g.closePath(); g.fill();
      g.strokeStyle = mix([12,15,20],[70,64,56],L); g.lineWidth = .8; g.stroke();
      // corrugation bands and handles
      [.22,.5,.78].forEach(function(f){ var y = -c.h * f, w = hw - 1 + (top - hw + 1) * f;
        g.fillStyle = mix([14,17,22],[90,84,74],L); g.fillRect(-w, y - .9, w * 2, 1.1);
        g.fillStyle = mix([60,68,80],[245,238,222],L * .9); g.fillRect(-w, y + .3, w * 2, .7); });
      g.strokeStyle = mix([30,35,42],[120,114,100],L); g.lineWidth = 1.4;
      g.beginPath(); g.arc(-top - .5, -c.h * .78, 2.6, Math.PI * .5, Math.PI * 1.5); g.stroke();
      g.beginPath(); g.arc(top + .5, -c.h * .78, 2.6, -Math.PI * .5, Math.PI * .5); g.stroke();
      // rim
      g.fillStyle = mix([50,58,68],[200,192,178],L); g.fillRect(-top - 1, -c.h - 1.6, top * 2 + 2, 2.4);
      if(!c.lid.off) drawLid(g, 0, -c.h - 1.2, 0, L);
      g.restore();
    }
    function drawLid(g, x, y, ang, L){
      var r = 16.5;
      g.save(); g.translate(x, y); g.rotate(ang);
      var gr = g.createLinearGradient(-r, 0, r, 0);
      gr.addColorStop(0, mix([24,29,36],[100,94,84],L)); gr.addColorStop(.35, mix([74,83,95],[240,233,218],L)); gr.addColorStop(1, mix([30,36,44],[130,122,110],L));
      g.fillStyle = gr; g.beginPath(); g.moveTo(-r, 0); g.quadraticCurveTo(0, -7, r, 0); g.lineTo(r - 1, 1.6); g.lineTo(-r + 1, 1.6); g.closePath(); g.fill();
      g.strokeStyle = mix([26,30,38],[110,104,92],L); g.lineWidth = 1.5; g.beginPath(); g.moveTo(-4, -4.6); g.quadraticCurveTo(0, -8.5, 4, -4.6); g.stroke();
      g.restore();
    }

    // ---------- sparks and the flaming sleigh ----------
    function burst(L){
      var pts = [[SIGN.x + 4, SIGN.y + SIGN.h], [SIGN.x + SIGN.w - 6, SIGN.y + 2], [44, 470], [300, 216]];
      pts.forEach(function(p, j){ if(j > 1 && Math.random() < .4) return;
        for(var i = 0; i < 16; i++){ var a = Math.random() * Math.PI * 2, v = 70 + Math.random() * 210;
          sparks.push({x: p[0], y: p[1], px: p[0], py: p[1], vx: Math.cos(a) * v, vy: Math.sin(a) * v - 60, life: .25 + Math.random() * .45}); } });
    }
    var SL0 = [640, 152], SL1 = [-130, -34];
    function sleighAt(ms){ var k = Math.min(1, Math.max(0, (ms - T_SLEIGH) / SLEIGH_MS));
      return {x: SL0[0] + (SL1[0] - SL0[0]) * k, y: SL0[1] + (SL1[1] - SL0[1]) * k + Math.sin(k * Math.PI) * -8, k: k}; }
    function flame(q){ return {x: q.x + (Math.random() - .3) * 10, y: q.y + (Math.random() - .5) * 8, vx: 60 + Math.random() * 120, vy: (Math.random() - .7) * 30,
      age: 0, life: .45 + Math.random() * .75, r: 2 + Math.random() * 3}; }
    function fireColor(k){ // white-hot -> yellow -> orange -> red -> smoke
      if(k < .15) return [255, 248, 214]; if(k < .35) return [255, 205, 96]; if(k < .6) return [255, 128, 36]; if(k < .82) return [196, 52, 18]; return [70, 58, 56];
    }

    // ---------- drawing ----------
    function draw(){
      var L = still ? 1 : level(t), fx = rvFront(t), g = B;
      g.setTransform(S, 0, 0, S, 0, 0); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
      g.drawImage(I.scene_off, 0, 0, W, H);
      if(L > 0){ g.globalAlpha = L; g.drawImage(I.scene_on, 0, 0, W, H); g.globalAlpha = 1; }
      // flaming sleigh across the moon
      if(t > T_SLEIGH && t < T_SLEIGH + SLEIGH_MS + 1400){
        g.globalCompositeOperation = 'lighter';
        fire.forEach(function(p){ var k = p.age / p.life, c = fireColor(k), r = p.r * (1 + k * 2.2);
          g.globalAlpha = (k < .82 ? .55 : .18) * (1 - k * .7);
          var gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, r); gr.addColorStop(0, 'rgba(' + c + ',1)'); gr.addColorStop(1, 'rgba(' + c + ',0)');
          g.fillStyle = gr; g.beginPath(); g.arc(p.x, p.y, r, 0, 6.2832); g.fill(); });
        g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
        var q = sleighAt(t);
        if(q.k < 1){
          var sw = 107, sh = 44; // sprite: reindeer lead up and to the left, the sleigh at its right end
          g.drawImage(I.sleigh, q.x - sw * .87, q.y - sh * .68, sw, sh);
          g.globalCompositeOperation = 'lighter'; var gr = g.createRadialGradient(q.x, q.y, 0, q.x, q.y, 22);
          gr.addColorStop(0, 'rgba(255,214,120,.9)'); gr.addColorStop(.4, 'rgba(255,120,30,.45)'); gr.addColorStop(1, 'rgba(255,80,20,0)');
          g.fillStyle = gr; g.beginPath(); g.arc(q.x, q.y, 22, 0, 6.2832); g.fill(); g.globalCompositeOperation = 'source-over';
        }
      }
      dim.style.opacity = (1 - L).toFixed(3);
      // ---- front layer
      g = F; g.setTransform(S, 0, 0, S, 0, 0); g.clearRect(0, 0, W, H); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
      bulbs(g, L);
      ladder(g, L);
      // RV
      var rx = fx - RVW, ry = GY - RVH + 3, p = rvPitch(t), roll = (fx + 12) / (WR * RVK);
      g.save(); g.translate(rx + WHEELS[0][0] * RVK, ry + WHEELS[0][1] * RVK); g.rotate(p); g.translate(-(rx + WHEELS[0][0] * RVK), -(ry + WHEELS[0][1] * RVK));
      g.drawImage(I.rv_off, rx, ry, RVW, RVH);
      if(L > 0){ g.globalAlpha = L; g.drawImage(I.rv_on, rx, ry, RVW, RVH); g.globalAlpha = 1; }
      g.restore();
      WHEELS.forEach(function(w, i){ var cx = rx + w[0] * RVK, cy = ry + w[1] * RVK, r = WR * RVK + .4;
        g.save(); g.translate(cx, cy); g.rotate(roll);
        g.drawImage(I['wheel' + i + '_off'], -r, -r, 2 * r, 2 * r);
        if(L > 0){ g.globalAlpha = L; g.drawImage(I['wheel' + i + '_on'], -r, -r, 2 * r, 2 * r); g.globalAlpha = 1; }
        g.restore(); });
      // headlights
      if(fx > -10){ var hx = fx - 3, hy = ry + 90 + p * 300, k = 1 - .65 * L;
        g.globalCompositeOperation = 'lighter';
        var gr = g.createLinearGradient(hx, 0, hx + 210, 0); gr.addColorStop(0, 'rgba(255,240,200,' + (.6 * k) + ')'); gr.addColorStop(1, 'rgba(255,240,200,0)');
        g.fillStyle = gr; g.beginPath(); g.moveTo(hx, hy - 5); g.lineTo(hx + 240, hy - 34); g.lineTo(hx + 240, hy + 60); g.lineTo(hx, hy + 6); g.closePath(); g.fill();
        gr = g.createRadialGradient(hx, hy, 0, hx, hy, 18); gr.addColorStop(0, 'rgba(255,250,225,' + (.95 * k + .05) + ')'); gr.addColorStop(1, 'rgba(255,240,200,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(hx, hy, 18, 0, 6.2832); g.fill();
        g.globalCompositeOperation = 'source-over'; }
      // cans, lids and the trash that flew out
      bits.forEach(function(b){ g.save(); g.translate(b.x, b.y); g.rotate(b.a); g.globalAlpha = .35 + .65 * L; g.fillStyle = b.c; g.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); g.restore(); });
      g.globalAlpha = 1;
      cans.forEach(function(c){ drawCan(g, c, L); }); cans.forEach(function(c){ if(c.lid.off) drawLid(g, c.lid.x, c.lid.y, c.lid.ang, L); });
      // sparks
      g.globalCompositeOperation = 'lighter'; g.lineCap = 'round';
      sparks.forEach(function(s){ var k = Math.min(1, s.life / .5); g.strokeStyle = 'rgba(255,' + Math.round(200 + 55 * k) + ',' + Math.round(120 * k + 60) + ',' + Math.min(1, s.life * 3) + ')';
        g.lineWidth = 1.2; g.beginPath(); g.moveTo(s.px, s.py); g.lineTo(s.x, s.y); g.stroke(); });
      g.globalCompositeOperation = 'source-over';
      // snow
      g.fillStyle = '#fff';
      snow.forEach(function(f){ g.globalAlpha = f.a; g.beginPath(); g.arc(f.x + Math.sin(f.ph) * f.amp, f.y, f.r, 0, 6.2832); g.fill(); });
      g.globalAlpha = 1;
    }
    // a border of bulbs around the sign, like the rest of the house
    function bulbs(g, L){
      var x0 = SIGN.x - 3, y0 = SIGN.y - 3, x1 = SIGN.x + SIGN.w + 3, y1 = SIGN.y + SIGN.h + 3, sp = 9, pts = [], n, i;
      n = Math.round((x1 - x0) / sp); for(i = 0; i <= n; i++){ pts.push([x0 + (x1 - x0) * i / n, y0]); pts.push([x0 + (x1 - x0) * i / n, y1]); }
      n = Math.round((y1 - y0) / sp); for(i = 1; i < n; i++){ pts.push([x0, y0 + (y1 - y0) * i / n]); pts.push([x1, y0 + (y1 - y0) * i / n]); }
      pts.forEach(function(p){ g.fillStyle = mix([58,56,50],[255,246,214],L); g.beginPath(); g.arc(p[0], p[1], 1.7, 0, 6.2832); g.fill(); });
      if(L > .02){ g.globalCompositeOperation = 'lighter';
        pts.forEach(function(p){ var gr = g.createRadialGradient(p[0], p[1], 0, p[0], p[1], 6); gr.addColorStop(0, 'rgba(255,214,140,' + (.55 * L) + ')'); gr.addColorStop(1, 'rgba(255,200,120,0)');
          g.fillStyle = gr; g.beginPath(); g.arc(p[0], p[1], 6, 0, 6.2832); g.fill(); });
        g.globalCompositeOperation = 'source-over'; }
    }
    // the ladder leaning on the house stays in front of the sign
    function ladder(g, L){
      g.save(); g.beginPath(); g.rect(SIGN.x - 8, SIGN.y - 10, 90, SIGN.h + 20); g.clip();
      var rail = [[80.5, 204, 71, 330], [100.5, 204, 91, 330]];
      g.lineCap = 'butt';
      rail.forEach(function(r){ g.strokeStyle = mix([14,16,20],[44,42,40],L); g.lineWidth = 3.2; g.beginPath(); g.moveTo(r[0], r[1]); g.lineTo(r[2], r[3]); g.stroke();
        g.strokeStyle = mix([40,46,54],[150,140,124],L); g.lineWidth = .9; g.beginPath(); g.moveTo(r[0] - 1, r[1]); g.lineTo(r[2] - 1, r[3]); g.stroke(); });
      for(var y = 214; y < 330; y += 13){ var k = (y - 204) / 126, xa = 80.5 + (71 - 80.5) * k, xb = 100.5 + (91 - 100.5) * k;
        g.strokeStyle = mix([18,20,24],[60,56,52],L); g.lineWidth = 2.2; g.beginPath(); g.moveTo(xa, y); g.lineTo(xb, y); g.stroke();
        g.strokeStyle = mix([44,50,58],[160,150,134],L); g.lineWidth = .7; g.beginPath(); g.moveTo(xa, y - 1); g.lineTo(xb, y - 1); g.stroke(); }
      g.restore();
    }
  };
  function esc(x){ return String(x == null ? '' : x).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
})();
