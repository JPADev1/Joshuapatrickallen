// Share cards: any element with data-share='{"chip","kicker","title","big","line","foot","url","bg"}' gets a Share button.
// Clicking it draws a 1080x1350 image (Lora type on images/share-bg.webp), shows it full screen, and offers
// the phone's share sheet (image + a link back to the site) or a download. Everything runs in the browser.
(function(){
  var W = 1080, H = 1350, SITE = 'https://notjoshingaround.com';
  var GOLD = '#e9c46a', SOFT = '#e1e6f8', MUTE = '#a0afd7', RED = '#c60c30';
  var ready = null, LOGO = null, LOGO_IMG = null;
  // Rivalry theme (white rivalry jersey look): on for the dates listed in images/share/theme.json on the stats-data
  // branch, e.g. {"rivalry":["2026-11-22"]}, so it can be switched on for a game with no Netlify deploy.
  // Uses the recolored backgrounds share-bg-rivalry.webp and <key>-rivalry.webp; ?theme=rivalry previews it.
  // Day backgrounds: theme.json {"bg": {"2026-11-26": "share-bg-thanksgiving"}} swaps the default Allen image for that date
  // (cards that name their own d.bg keep it); ?bg=<key> previews one.
  var DAYBG = null;
  var RIV = false, ROY = '#1446c8', NAVY = '#0c2a86', SLATE = '#2c3a5a';
  function theme(){
    if(/[?&]theme=rivalry\b/.test(location.search)) return Promise.resolve(true);
    var today = new Date().toLocaleDateString('en-CA', {timeZone:'America/New_York'});
    return fetch(LIB + 'theme.json', {cache:'no-store'}).then(function(r){ return r.ok ? r.json() : {}; })
      .then(function(j){ DAYBG = (j.bg || {})[today] || null; return (j.rivalry || []).indexOf(today) >= 0; }).catch(function(){ return false; });
  }
  function assets(){
    if(ready) return ready;
    var fonts = [new FontFace('LoraShare', 'url(fonts/lora.woff)', {weight:'400 700'}),
                 new FontFace('LoraShare', 'url(fonts/lora-italic.woff)', {weight:'400 700', style:'italic'})];
    function pic(src){ var img = new Image(); img.decoding = 'async';
      return new Promise(function(ok, no){ img.onload = function(){ ok(img); }; img.onerror = no; img.src = src; }); }
    var bg = theme().then(function(on){ RIV = on;
      var day = (location.search.match(/[?&]bg=([a-z0-9-]+)/) || [])[1] || DAYBG; // holiday background for the day, e.g. share-bg-thanksgiving
      if(!on && day && /^[a-z0-9-]+$/.test(day)) return new Promise(function(ok, no){ var img = new Image(); img.crossOrigin = 'anonymous';
        img.onload = function(){ ok(img); }; img.onerror = no; img.src = LIB + day + '.webp'; }).catch(function(){ return pic('images/share-bg.webp'); });
      if(!on) return pic('images/share-bg.webp');
      return new Promise(function(ok, no){ var img = new Image(); img.crossOrigin = 'anonymous';
        img.onload = function(){ ok(img); }; img.onerror = no; img.src = LIB + 'share-bg-rivalry.webp'; })
        .catch(function(){ RIV = false; return pic('images/share-bg.webp'); }); });
    LOGO = pic('images/nja-logo.webp').catch(function(){ return null; }); // the card still works without the logo
    ready = Promise.all(fonts.map(function(f){ return f.load().then(function(x){ document.fonts.add(x); }); })).then(function(){ return bg; })
      .then(function(img){ return LOGO.then(function(l){ LOGO_IMG = l; return img; }); });
    ready.catch(function(){ ready = null; });
    return ready;
  }
  // Share image library: a card can name its own background with d.bg, a key from share-images.json
  // (e.g. "mia-bottle-feed"). Images live in images/share/ on the stats-data branch, so adding one needs no Netlify deploy.
  var LIB = 'https://raw.githubusercontent.com/JPADev1/Joshuapatrickallen/stats-data/images/share/', BGS = {};
  function cardBg(d, fallback){
    if(!d.bg || !/^[a-z0-9-]+$/.test(d.bg)) return Promise.resolve(fallback);
    if(RIV && !/-rivalry$/.test(d.bg)) return cardBg({bg: d.bg + '-rivalry'}, null).then(function(img){ return img || cardBg({bg: d.bg}, fallback); });
    if(!BGS[d.bg]) BGS[d.bg] = new Promise(function(ok, no){ var img = new Image(); img.crossOrigin = 'anonymous';
      img.onload = function(){ ok(img); }; img.onerror = no; img.src = LIB + d.bg + '.webp'; });
    return BGS[d.bg].catch(function(){ delete BGS[d.bg]; return fallback; }); // missing image: use the usual background
  }
  function F(style, weight, size){ return (style ? 'italic ' : '') + weight + ' ' + size + 'px LoraShare, Georgia, serif'; }
  // Split text into at most `max` lines that fit `width`; shrink the size until it fits.
  function fit(c, text, style, weight, size, min, width, max){
    for(var s = size; s >= min; s -= 2){
      c.font = F(style, weight, s);
      var words = String(text).split(/\s+/), lines = [], cur = '';
      for(var i = 0; i < words.length; i++){
        var t = cur ? cur + ' ' + words[i] : words[i];
        if(c.measureText(t).width <= width || !cur) cur = t; else { lines.push(cur); cur = words[i]; }
      }
      if(cur) lines.push(cur);
      var ok = lines.length <= max && lines.every(function(l){ return c.measureText(l).width <= width; });
      if(ok || s - 2 < min) return {size:s, lines:lines.slice(0, max), lh:Math.round(s * 1.16)};
    }
  }
  function shadowed(c, fn){ c.save(); c.shadowColor = 'rgba(0,0,0,.75)'; c.shadowBlur = 14; c.shadowOffsetY = 4; fn(); c.restore(); }
  // Holiday ribbon: a card with d.banner (e.g. "Holiday Hero") gets a curved red satin ribbon with gold edges above its text.
  function ribbon(c, text, top){
    var rw = 860, rh = 92, pad = 30, f = document.createElement('canvas'); f.width = W; f.height = rh + pad * 2;
    var b = f.getContext('2d'), x0 = (W - rw) / 2, x1 = x0 + rw, y0 = pad, y1 = pad + rh, drop = 20, tail = 64, fold = 62;
    function poly(p, fill){ b.beginPath(); p.forEach(function(q, i){ i ? b.lineTo(q[0], q[1]) : b.moveTo(q[0], q[1]); }); b.closePath(); b.fillStyle = fill; b.fill(); }
    var dark = b.createLinearGradient(0, y0, 0, y1 + drop); dark.addColorStop(0, '#8f0a22'); dark.addColorStop(1, '#5f0616');
    [[x0, -1], [x1, 1]].forEach(function(e){ var x = e[0], k = e[1]; // swallowtail ends, then the folded corners
      var p = [[x - k * fold, y0 + drop], [x + k * tail, y0 + drop], [x + k * (tail - 34), y0 + drop + rh / 2], [x + k * tail, y1 + drop], [x - k * fold, y1 + drop]];
      poly(p, dark); b.strokeStyle = GOLD; b.lineWidth = 3; b.stroke();
      poly([[x, y1], [x - k * fold, y1], [x - k * fold, y1 + drop]], '#3a030d'); });
    var g = b.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, '#e3243f'); g.addColorStop(.45, RED); g.addColorStop(1, '#9d0a24');
    b.fillStyle = g; b.fillRect(x0, y0, rw, rh);
    b.fillStyle = GOLD; b.fillRect(x0, y0 + 7, rw, 4); b.fillRect(x0, y1 - 11, rw, 4);
    var t = fit(b, text, 0, 700, 68, 40, rw - 90, 1), tg = b.createLinearGradient(0, y0 + 20, 0, y1 - 20);
    tg.addColorStop(0, '#fffbe8'); tg.addColorStop(.55, '#ffe39a'); tg.addColorStop(1, '#eab94a');
    b.textAlign = 'center'; b.textBaseline = 'middle'; b.font = F(0, 700, t.size);
    b.shadowColor = 'rgba(40,0,8,.75)'; b.shadowBlur = 6; b.shadowOffsetY = 4; b.fillStyle = tg; b.fillText(t.lines[0], W / 2, (y0 + y1) / 2 + 4);
    var o = document.createElement('canvas'); o.width = W; o.height = f.height + 40; var q = o.getContext('2d'); // bend it into a gentle arch
    for(var x = 0; x < W; x += 2){ var u = (x - W / 2) / (W / 2); q.drawImage(f, x, 0, 2, f.height, x, 28 * u * u, 2, f.height); }
    c.save(); c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = 22; c.shadowOffsetY = 10; c.drawImage(o, 0, top - pad); c.restore();
  }
  function draw(d, img){
    var cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    var c = cv.getContext('2d');
    if(d.wp && window.JPAWinCard){ JPAWinCard.draw(c, d, 1, LOGO_IMG); return cv; } // win-chance card: its own navy card, no photo
    var s = Math.max(W / img.width, H / img.height), iw = img.width * s, ih = img.height * s;
    c.drawImage(img, (W - iw) / 2, (H - ih) / 2, iw, ih);
    // Shade: light at the top for the header, deep at the bottom for the text
    var g = c.createLinearGradient(0, 0, 0, H);
    if(RIV && !d.mtn && !d.mvp){ // icy white fade instead of navy
      g.addColorStop(0, 'rgba(248,250,253,.35)'); g.addColorStop(.09, 'rgba(248,250,253,0)');
      g.addColorStop(.5, 'rgba(248,250,253,0)'); g.addColorStop(.7, 'rgba(248,250,253,.86)'); g.addColorStop(1, 'rgba(248,250,253,.97)');
    } else {
    g.addColorStop(0, 'rgba(4,14,48,.6)'); g.addColorStop(.1, 'rgba(4,14,48,0)');
    g.addColorStop(.5, 'rgba(4,14,48,0)'); g.addColorStop(.72, 'rgba(4,14,48,.82)'); g.addColorStop(1, 'rgba(4,14,48,.97)'); }
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    var R = RIV && !d.mtn && !d.mvp, glow = function(fn){ if(R){ c.save(); c.shadowColor = 'rgba(255,255,255,.95)'; c.shadowBlur = 12; fn(); c.restore(); } else shadowed(c, fn); };
    c.textBaseline = 'top';
    // Header: NJA logo + site address (left), chip (right)
    var tx = 56;
    if(LOGO_IMG){ c.save(); c.shadowColor = R ? 'rgba(12,42,134,.35)' : 'rgba(0,0,0,.55)'; c.shadowBlur = 16; c.shadowOffsetY = 4;
      c.drawImage(LOGO_IMG, 40, 30, 112, 112); c.restore(); tx = 166; }
    glow(function(){ c.fillStyle = R ? ROY : '#fff'; c.font = F(0, 700, 26);
      if('letterSpacing' in c) c.letterSpacing = '2px';
      c.fillText('NOTJOSHINGAROUND.COM', tx, LOGO_IMG ? 73 : 52);
      if('letterSpacing' in c) c.letterSpacing = '0px'; });
    if(d.chip){
      c.font = F(1, 700, 28); var cw = c.measureText(d.chip).width + 40, x1 = W - 56;
      c.fillStyle = R ? ROY : RED; c.beginPath();
      if(c.roundRect) c.roundRect(x1 - cw, 40, cw, 52, 26); else c.rect(x1 - cw, 40, cw, 52);
      c.fill(); if(R && c.roundRect){ c.strokeStyle = 'rgba(255,255,255,.9)'; c.lineWidth = 3; c.beginPath(); c.roundRect(x1 - cw + 5, 45, cw - 10, 42, 21); c.stroke(); }
      c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText(d.chip, x1 - cw / 2, 67); c.textAlign = 'left'; c.textBaseline = 'top';
    }
    if(d.mvp && window.JPAMvp){ JPAMvp.draw(c, d, {F: F, fit: fit, shadowed: shadowed}); return cv; } // MVP case, one page at a time (scripts/mvpcard.js)
    if(d.items && d.items.length){ list(c, d); return cv; }
    if(d.mtn){ mountain(c, d); return cv; }
    // Text block, stacked up from the bottom
    var cx = W / 2, wide = W - 120;
    var kick = d.kicker ? fit(c, d.kicker, 1, 500, 44, 30, wide, 1) : null;
    var title = fit(c, d.title || '', 0, 700, d.banner ? 44 : d.big ? 54 : 66, 34, wide, d.banner ? 1 : d.big ? 2 : 3);
    var big = d.big ? fit(c, d.big, 0, 700, d.banner ? 140 : 170, 70, wide, 1) : null;
    var line = d.line ? fit(c, d.line, 1, 500, 32, 22, wide, d.edit ? 3 : 2) : null;
    var rib = d.banner ? 142 : 0; // room for the ribbon above the text
    var h = rib + (kick ? kick.lh + 10 : 0) + title.lines.length * title.lh + (big ? big.size * 1.02 + 10 : 24) + 26 + (line ? line.lines.length * line.lh : 0);
    var y = Math.min(1268 - h, 1010);
    if(rib){ ribbon(c, d.banner, y); y += rib; c.textBaseline = 'top'; }
    c.textAlign = 'center';
    if(kick){ glow(function(){ c.font = F(1, 500, kick.size); c.fillStyle = R ? ROY : SOFT; c.fillText(kick.lines[0], cx, y); }); y += kick.lh + 10; }
    glow(function(){ c.font = F(0, 700, title.size); c.fillStyle = R ? NAVY : '#fff';
      title.lines.forEach(function(l, i){ c.fillText(l, cx, y + i * title.lh); }); });
    y += title.lines.length * title.lh;
    if(big){ y += 6;
      if(R){ c.font = F(0, 700, big.size); c.lineJoin = 'round'; // jersey numerals: silver fill, white gap, royal outline
        c.save(); c.shadowColor = 'rgba(12,42,134,.35)'; c.shadowBlur = 18; c.shadowOffsetY = 6; c.strokeStyle = ROY; c.lineWidth = 20; c.strokeText(big.lines[0], cx, y); c.restore();
        c.strokeStyle = '#fff'; c.lineWidth = 8; c.strokeText(big.lines[0], cx, y);
        var sg = c.createLinearGradient(0, y, 0, y + big.size); sg.addColorStop(0, '#e8edf3'); sg.addColorStop(1, '#b7c1cd'); c.fillStyle = sg; c.fillText(big.lines[0], cx, y); }
      else shadowed(c, function(){ c.font = F(0, 700, big.size); c.fillStyle = GOLD; c.fillText(big.lines[0], cx, y); });
      y += big.size * 1.02 + 4; }
    else y += 18;
    c.strokeStyle = R ? ROY : GOLD; c.lineWidth = R ? 3 : 2; c.beginPath(); c.moveTo(cx - 220, y + 8); c.lineTo(cx + 220, y + 8); c.stroke();
    y += 26;
    if(line){ c.font = F(1, 500, line.size); c.fillStyle = R ? SLATE : SOFT; line.lines.forEach(function(l, i){ c.fillText(l, cx, y + i * line.lh, wide); }); }
    if(d.foot){ c.font = F(0, 500, 24); c.fillStyle = R ? '#5d6d8e' : MUTE; c.fillText(d.foot, cx, 1300); }
    return cv;
  }
  // List cards (records watch, weekly recap): heading, then the items (title + detail), left-aligned.
  // More items than fit on one card become several pages: up to 5 a page, split by measured height so nothing is cut off.
  var LTOP = 560, LBOT = 1266, PER = 5;
  function listParts(c, d){
    var wide = W - 128, inner = wide - 40, sum = function(a, p){ return a + p.h; };
    var parts = d.items.map(function(it){
      var p = {t: fit(c, it.t, 0, 700, 36, 28, inner, 2), d: it.d ? fit(c, it.d, 1, 500, 26, 24, inner, 4) : null, done: it.done};
      p.h = p.t.lines.length * p.t.lh + (p.d ? p.d.lines.length * p.d.lh : 0) + 18; return p; });
    var kick = d.kicker ? fit(c, d.kicker, 1, 500, 34, 26, wide, 2) : null, title = fit(c, d.title || 'Milestone watch', 0, 700, 60, 40, wide, 1);
    return {parts: parts, kick: kick, title: title, head: (kick ? kick.lines.length * kick.lh + 4 : 0) + title.lh + 34, sum: sum};
  }
  function listPages(d){
    var L = listParts(document.createElement('canvas').getContext('2d'), d), room = LBOT - LTOP - L.head;
    function split(cap){ var out = [], cur = [], h = 0;
      L.parts.forEach(function(p, i){ if(cur.length && (h + p.h > cap || cur.length >= PER)){ out.push(cur); cur = []; h = 0; } cur.push(i); h += p.h; });
      out.push(cur); return out; }
    var pages = split(room), n = pages.length;
    if(n === 1) return [d];
    for(var cap = 100; cap < room; cap += 10){ var t = split(cap); if(t.length === n){ pages = t; break; } } // same page count, evenly filled
    var tall = Math.max.apply(null, pages.map(function(pg){ return pg.reduce(function(a, i){ return a + L.parts[i].h; }, 0); }));
    var top = Math.max(LTOP, LBOT - L.head - tall); // every page starts at the same height, so swiping doesn't jump
    return pages.map(function(pg, k){ var o = {}; for(var key in d) o[key] = d[key];
      o.items = pg.map(function(i){ return d.items[i]; }); o.start = pg[0]; o.page = k + 1; o.pages = n; o.top = top; return o; });
  }
  function list(c, d){
    var x = 64;
    var R = RIV, glow = function(fn){ if(R){ c.save(); c.shadowColor = 'rgba(255,255,255,.95)'; c.shadowBlur = 10; fn(); c.restore(); } else shadowed(c, fn); };
    var g = c.createLinearGradient(0, 0, 0, H); // extra shade so the list reads over the jersey
    if(R){ g.addColorStop(.32, 'rgba(248,250,253,0)'); g.addColorStop(.46, 'rgba(248,250,253,.9)'); g.addColorStop(1, 'rgba(248,250,253,.97)'); }
    else { g.addColorStop(.32, 'rgba(4,14,48,0)'); g.addColorStop(.48, 'rgba(4,14,48,.78)'); g.addColorStop(1, 'rgba(4,14,48,.96)'); }
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    var L = listParts(c, d), parts = L.parts, kick = L.kick, title = L.title;
    var y = d.top || Math.max(LTOP, LBOT - L.head - parts.reduce(L.sum, 0));
    c.textAlign = 'left';
    if(kick){ glow(function(){ c.font = F(1, 500, kick.size); c.fillStyle = R ? ROY : SOFT; kick.lines.forEach(function(l, i){ c.fillText(l, x, y + i * kick.lh); }); }); y += kick.lines.length * kick.lh + 4; }
    glow(function(){ c.font = F(0, 700, title.size); c.fillStyle = R ? NAVY : '#fff'; c.fillText(title.lines[0], x, y); });
    y += title.lh + 8;
    c.strokeStyle = R ? ROY : GOLD; c.lineWidth = 2; c.beginPath(); c.moveTo(x, y); c.lineTo(x + 300, y); c.stroke();
    if(d.pages > 1){ c.textAlign = 'right'; c.textBaseline = 'middle'; c.font = F(0, 700, 26); c.fillStyle = R ? ROY : GOLD; c.fillText('Page ' + d.page + ' of ' + d.pages, W - x, y); c.textAlign = 'left'; c.textBaseline = 'top'; }
    y += 26;
    parts.forEach(function(p, i){
      glow(function(){
        c.font = F(0, 700, !p.done && (d.start || 0) + i >= 9 ? 26 : 30); c.fillStyle = R ? ROY : GOLD; c.fillText(p.done ? '\u2713' : String((d.start || 0) + i + 1), x, y + (p.t.size - 30) / 2);
        c.font = F(0, 700, p.t.size); c.fillStyle = R ? (p.done ? ROY : NAVY) : (p.done ? GOLD : '#fff'); p.t.lines.forEach(function(l, k){ c.fillText(l, x + 40, y + k * p.t.lh); });
      });
      y += p.t.lines.length * p.t.lh;
      if(p.d){ c.font = F(1, 500, p.d.size); c.fillStyle = R ? SLATE : SOFT; p.d.lines.forEach(function(l){ c.fillText(l, x + 40, y); y += p.d.lh; }); }
      y += 18;
    });
    if(d.foot){ c.textAlign = 'center'; c.font = F(0, 500, 24); c.fillStyle = R ? '#5d6d8e' : MUTE; c.fillText(d.foot, W / 2, 1300); }
  }
  // Mountain card (Touchdown Mountain and the stat mountains): snow-capped peak with a flag, #1 at the summit,
  // every other player between Allen and the top along the ridge, Allen in gold.
  function mountain(c, d){
    var R = d.mtn.rows, i = -1; R.forEach(function(r, k){ if(r.me && i < 0) i = k; }); if(i < 0) return;
    var g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(.36, 'rgba(4,14,48,0)'); g.addColorStop(.56, 'rgba(4,14,48,.97)'); g.addColorStop(1, 'rgba(4,14,48,1)');
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.textAlign = 'center'; c.textBaseline = 'top';
    var kick = d.kicker ? fit(c, d.kicker, 1, 500, 36, 24, W - 120, 2) : null, ttl = fit(c, d.title, 0, 700, 70, 40, W - 120, 1);
    var ty = 612 - (kick ? kick.lines.length * kick.lh : 0);
    if(kick) shadowed(c, function(){ c.font = F(1, 500, kick.size); c.fillStyle = SOFT; kick.lines.forEach(function(l, k){ c.fillText(l, W / 2, ty + k * kick.lh); }); });
    shadowed(c, function(){ c.font = F(0, 700, ttl.size); c.fillStyle = GOLD; c.fillText(ttl.lines[0], W / 2, 618); });
    var x0 = 0, xp = 800, yb = 1236, yp = 790, xr = 1080;
    function ry(x){ var t = Math.max(0, Math.min(1, (x - x0) / (xp - x0))); return yb - (yb - yp) * Math.pow(t, 1.35); }
    var jag = [0,-5,3,-2,6,-4,1,-6,4,-1], pts = [];
    for(var k = 0; k <= 40; k++){ var x = x0 + (xp - x0) * k / 40; pts.push([x, ry(x) + (k % 40 ? jag[k % 10] * (1 - k / 40) * 1.4 : 0)]); }
    var right = [[.18,.22],[.35,.3],[.55,.55],[.72,.64],[1,1]].map(function(a){ return [xp + (xr - xp) * a[0], yp + (yb - yp) * a[1]]; });
    var ridge = pts.concat(right);
    function path(list){ c.beginPath(); list.forEach(function(p, k){ k ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]); }); }
    // back peak, body, snow cap, ridge line, ground
    c.fillStyle = 'rgba(30,60,150,.66)'; path([[300,H],[560,yp+(yb-yp)*.38],[650,yp+(yb-yp)*.45],[740,yp+(yb-yp)*.33],[W,H]]); c.fill();
    var bg = c.createLinearGradient(0, yp, 0, yb); bg.addColorStop(0, '#1a46aa'); bg.addColorStop(1, '#081850');
    c.fillStyle = bg; path(ridge.concat([[xr,H],[x0,H]])); c.fill();
    var sy = yp + (yb - yp) * .28, cap = pts.filter(function(p){ return p[1] <= sy; }), rx = xp + (xr - xp) * .24, lx = cap[0][0], snow = cap.concat([[xp + (xr - xp) * .18, yp + (yb - yp) * .22], [rx, sy - 6]]);
    for(k = 1; k < 9; k++) snow.push([rx - (rx - lx) * k / 9, sy + (k % 2 ? 18 : -8)]);
    snow.push([lx, sy + 4]);
    c.fillStyle = '#f4f8ff'; path(snow); c.fill();
    c.strokeStyle = 'rgba(255,255,255,.5)'; c.lineWidth = 3; path(ridge); c.stroke();
    c.fillStyle = '#040e30'; c.fillRect(0, H - 26, W, 26);
    c.strokeStyle = '#ebebf0'; c.lineWidth = 5; c.beginPath(); c.moveTo(xp, yp - 2); c.lineTo(xp, yp - 62); c.stroke();
    c.fillStyle = RED; path([[xp + 2, yp - 62], [xp + 48, yp - 49], [xp + 2, yp - 36]]); c.fill();
    c.textAlign = 'right'; c.textBaseline = 'alphabetic'; c.font = F(0, 700, 18); c.fillStyle = MUTE; c.fillText('BASE CAMP', W - 16, H - 34);
    // who's on the ridge: #1, every other player between, and Allen (if he's #1: the next five)
    var show = [0];
    if(i === 0){ for(k = 1; k < Math.min(R.length, 6); k++) show.push(k); }
    else { var mid = []; for(k = i - 1; k > 0; k -= 2) mid.push(k);
      if(mid.length > 8){ var pick = []; for(k = 0; k < 8; k++) pick.push(mid[Math.round(k * (mid.length - 1) / 7)]); mid = pick; } // keep it readable: at most 8 in between
      show = show.concat(mid); show.push(i); show.sort(function(a, b){ return a - b; }); }
    show = show.filter(function(v, k, a){ return a.indexOf(v) === k; });
    var n = show.length;
    c.textBaseline = 'middle'; c.textAlign = 'center';
    show.forEach(function(j, idx){
      var r = R[j], mine = r.me, t = j === 0 ? 1 : 1 - idx / (n - 1) * 0.9, X = x0 + (xp - x0) * t, Y = ry(X);
      var lab = r.rank + '. ' + (mine ? 'Josh Allen' : r.name) + '  ' + r.v;
      c.font = F(0, mine ? 700 : 600, mine ? 30 : 23);
      var jk = !mine && r.hof && window.JPAHof && JPAHof.img && JPAHof.img.complete && JPAHof.img.naturalWidth ? JPAHof.img : null; // Hall of Famer: gold jacket after the name
      var lab1 = r.rank + '. ' + r.name, lab2 = '  ' + r.v, JW = 26, JG = 6;
      var w = c.measureText(lab).width + (mine ? 36 : 26) + (jk ? JW + JG : 0), h = mine ? 50 : 36, bx, by, side = (n - 1 - idx) % 2 ? -1 : 1;
      if(j === 0){ bx = X - w - 30; by = Y - h - 14; }
      else if(mine){ bx = X + 26; by = Y - h / 2 + 2; }
      else { bx = side > 0 ? X + 24 : X - 24 - w; by = Y - h / 2 - (side > 0 ? 6 : 26); }
      bx = Math.max(16, Math.min(W - 16 - w, bx));
      c.strokeStyle = mine ? GOLD : '#fff'; c.lineWidth = 2; c.beginPath(); c.moveTo(X, Y); c.lineTo(bx > X ? bx : bx + w, by + h / 2); c.stroke();
      c.fillStyle = mine ? GOLD : 'rgba(255,255,255,.93)'; c.beginPath();
      if(c.roundRect) c.roundRect(bx, by, w, h, h / 2); else c.rect(bx, by, w, h);
      if(r.hof && !mine){ c.save(); c.shadowColor = 'rgba(255,200,70,.85)'; c.shadowBlur = 22; c.fill(); c.restore(); // Hall of Famer: gold ring and glow
        c.lineWidth = 4; c.strokeStyle = GOLD; c.stroke(); } else c.fill();
      c.fillStyle = '#040e30';
      if(jk){ var w1 = c.measureText(lab1).width, tx = bx + 13; c.textAlign = 'left';
        c.fillText(lab1, tx, by + h / 2 + 1); c.drawImage(jk, tx + w1 + JG, by + (h - JW) / 2, JW, JW);
        c.fillText(lab2, tx + w1 + JG + JW, by + h / 2 + 1); c.textAlign = 'center'; }
      else c.fillText(lab, bx + w / 2, by + h / 2 + 1);
      var rr = mine ? 12 : 7; c.beginPath(); c.arc(X, Y, rr, 0, 7); c.fillStyle = mine ? GOLD : '#fff'; c.fill(); c.lineWidth = 3; c.strokeStyle = '#040e30'; c.stroke();
    });
    c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    if(d.line){ c.font = F(1, 500, 26); c.fillStyle = SOFT; c.fillText(d.line, 40, H - 40); }
    if(d.foot){ c.font = F(0, 500, 18); c.fillStyle = MUTE; c.fillText(d.foot, 40, H - 7); }
  }
  // Mountain pages: a Share button next to full screen, built from what's on screen (top-20 table + headline).
  function mtnData(){
    var rows = [].map.call(document.querySelectorAll('#list tbody tr'), function(tr){
      var t = [].map.call(tr.cells, function(td){ return td.textContent.trim(); });
      return {rank: t[0], name: t[1].replace(/\s*\(\d+\)$/, ''), v: t[2], num: parseFloat(t[2].replace(/,/g, '')), me: tr.classList.contains('me-row'), hof: tr.classList.contains('hof-row')};
    });
    var me = rows.filter(function(r){ return r.me; })[0]; if(!me) return null;
    if(rows.length > 21) rows = rows.slice(0, 20).concat(rows.indexOf(me) >= 20 ? [me] : []); // the table now lists everyone ahead of Allen; the card's mountain stays at the top 20
    var hb = document.querySelector('#headline b'), title = hb ? hb.textContent.replace(/^Josh Allen is /, '') : me.rank;
    title = title.charAt(0).toUpperCase() + title.slice(1);
    var i = rows.indexOf(me), line;
    if(i === 0 && rows[1]) line = 'Next closest: ' + rows[1].name + ', ' + (me.num - rows[1].num).toLocaleString('en-US') + ' behind';
    else if(i > 0){ // the page's own "Next up" (the table skips from #20 to Allen when he's lower)
      var m = (document.getElementById('headline') || {}).textContent.match(/Next up: (.+?) with ([\d,.]+) \(([\d,.]+) more\)/);
      line = m ? 'Next up: ' + m[1] + ', ' + m[3] + ' more' : 'Next up: ' + rows[i - 1].name + ', ' + (rows[i - 1].num - me.num).toLocaleString('en-US') + ' more'; }
    var sub = document.getElementById('sub'), lab = document.getElementById('sliderLabel'), h1 = document.querySelector('h1');
    var u = location.pathname.split('/').pop() + location.hash;
    return {chip: h1 ? h1.textContent.trim() : 'Stat Mountain', kicker: sub ? sub.textContent.trim() : '', title: title, mtn: {rows: rows},
      line: line, foot: (lab ? lab.textContent.trim() + '  ·  ' : '') + ((document.getElementById('mtnCard') || {dataset:{}}).dataset.season || 'Regular season'), url: u, share: 'Josh Allen, ' + title};
  }
  function addMtnButton(){
    var box = document.getElementById('mtn'); if(!box || document.getElementById('mtnShare')) return;
    var b = document.createElement('button'); b.type = 'button'; b.id = 'mtnShare'; b.className = 'mtn-max mtn-shr'; b.title = 'Share this view'; b.setAttribute('aria-label', 'Share this view as an image');
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>';
    b.onclick = function(e){ e.stopPropagation(); var d = mtnData(); if(d) open(d); };
    box.appendChild(b);
  }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addMtnButton); else addMtnButton();
  // ---------- Full-screen viewer ----------
  var box = null, cur = null;
  function close(){ if(box){ box.hidden = true; document.documentElement.classList.remove('shr-open'); job++;
    var v = box.querySelector('video'); v.pause(); v.removeAttribute('src'); free(cur); cur = null; } }
  function free(x){ if(!x) return; if(x.pages) x.pages.forEach(function(p){ URL.revokeObjectURL(p.url); }); else if(x.url) URL.revokeObjectURL(x.url); if(x.vurl) URL.revokeObjectURL(x.vurl); }
  // ---------- Video (win-chance card): the line draws in from kickoff, recorded from the canvas in the browser ----------
  var job = 0;
  function vidType(){
    if(!window.MediaRecorder || !document.createElement('canvas').captureStream) return '';
    var t = ['video/mp4;codecs=avc1.42E01E', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm'];
    for(var i = 0; i < t.length; i++) if(MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t[i])) return t[i];
    return '';
  }
  // Preferred: encode every frame with the browser's own H.264 encoder into a normal MP4 (right length, slider works,
  // and much faster than real time). Fallback: record the canvas live, then repair the MP4 so it isn't "3 seconds".
  var DRAW = 17000, HOLD = 3000, FPS = 30, VFPS = 24; // live recording stays at 30; encoded video is 24 frames a second
  function frameAt(c, d, ms){ JPAWinCard.draw(c, d, Math.min(1, ms / DRAW), LOGO_IMG); } // even pace: about 4 seconds a quarter
  function record(d, prog){
    var my = ++job, cv = document.createElement('canvas'); cv.width = W; cv.height = H; var c = cv.getContext('2d');
    var n = Math.round((DRAW + HOLD) / 1000 * FPS);
    var fast = window.JPAMp4 ? JPAMp4.supported(W, H, FPS) : Promise.resolve(false);
    return fast.then(function(ok){
      if(!ok) return live(d, my, cv, c, prog);
      var nd = Math.round(DRAW / 1000 * VFPS) + 1; // the line drawing in; the 3-second hold is one long last frame
      return JPAMp4.encode(cv, function(e){ frameAt(c, d, e * DRAW); }, nd, VFPS,
        function(f){ prog(Math.round(f * 100)); }, function(){ return my !== job; }, {hold: HOLD})
        .catch(function(err){ if(err === 'cancelled') throw err; return live(d, my, cv, c, prog); });
    });
  }
  function live(d, my, cv, c, prog){
    var type = vidType(); if(!type) return Promise.reject('no video');
    var rec, chunks = [];
    frameAt(c, d, 0);
    var stream = cv.captureStream(FPS);
    try { rec = new MediaRecorder(stream, {mimeType: type, videoBitsPerSecond: 8e6}); } catch(e){ return Promise.reject(e); }
    return new Promise(function(ok, no){
      rec.ondataavailable = function(e){ if(e.data && e.data.size) chunks.push(e.data); };
      rec.onstop = function(){ stream.getTracks().forEach(function(t){ t.stop(); }); if(my !== job) return no('cancelled');
        var blob = new Blob(chunks, {type: type.split(';')[0]});
        if(!/mp4/.test(blob.type) || !window.JPAMp4) return ok(blob);
        blob.arrayBuffer().then(function(ab){ ok(JPAMp4.defrag(ab) || blob); }, function(){ ok(blob); }); };
      rec.start(250);
      var t0 = performance.now();
      (function frame(){
        if(my !== job){ rec.stop(); return; }
        var ms = performance.now() - t0;
        frameAt(c, d, ms);
        prog(Math.min(99, Math.round(ms / (DRAW + HOLD) * 100)));
        if(ms < DRAW + HOLD) setTimeout(frame, 1000 / FPS); else rec.stop();
      })();
    });
  }
  // The video starts building as soon as the card opens (in the background), so it's often ready by the time it's picked.
  function vbtn(t){ var b = box.querySelector('.shr-mode [data-m=vid]'); if(b) b.textContent = t; }
  function startVideo(){
    if(!cur || cur.vidP) return;
    var me = cur;
    me.vidP = record(me.d, function(p){ if(cur !== me) return; vbtn('Video ' + p + '%'); if(me.want === 'vid') msg('Making your video\u2026 ' + p + '%'); });
    me.vidP.then(function(blob){ me.vid = blob; me.vurl = URL.createObjectURL(blob); if(cur !== me) return; vbtn('Video'); if(me.want === 'vid') mode('vid'); },
      function(err){ if(err === 'cancelled' || cur !== me) return; me.vidErr = true; vbtn('Video');
        if(me.want === 'vid'){ msg('Video isn\u2019t available on this device. The image works everywhere.'); box.querySelector('.shr-dl').hidden = false; box.querySelector('.shr-go').disabled = false; } });
  }
  function mode(m){
    var im = box.querySelector('img'), v = box.querySelector('video'), dl = box.querySelector('.shr-dl'), base = cur.name.replace(/\.\w+$/, '');
    cur.want = m;
    [].forEach.call(box.querySelectorAll('.shr-mode button'), function(b){ b.setAttribute('aria-pressed', String(b.getAttribute('data-m') === m)); });
    if(m === 'img'){ v.pause(); v.hidden = true; im.hidden = false; cur.blob = cur.img; cur.name = base + '.png'; dl.hidden = false; dl.href = cur.url; dl.download = cur.name; dl.textContent = 'Save image'; box.querySelector('.shr-go').disabled = false; msg(''); return; }
    if(cur.vid){ im.hidden = true; v.hidden = false; if(v.src !== cur.vurl) v.src = cur.vurl; v.play().catch(function(){});
      cur.blob = cur.vid; cur.name = base + (/mp4/.test(cur.vid.type) ? '.mp4' : '.webm');
      dl.hidden = false; dl.href = cur.vurl; dl.download = cur.name; dl.textContent = 'Save video'; box.querySelector('.shr-go').disabled = false; msg(''); return; }
    if(cur.vidErr){ msg('Video isn\u2019t available on this device. The image works everywhere.'); return; }
    im.hidden = false; v.hidden = true; dl.hidden = true; box.querySelector('.shr-go').disabled = true; msg('Making your video\u2026');
    startVideo();
  }
  function viewer(){
    if(box) return box;
    box = document.createElement('div'); box.className = 'shr-box'; box.hidden = true;
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Share this record');
    box.innerHTML = '<div class="shr-in"><div class="shr-mode" role="group" aria-label="Share as" hidden><button type="button" data-m="img" aria-pressed="true">Image</button>'
      + '<button type="button" data-m="vid" aria-pressed="false">Video</button></div><div class="shr-pg" role="group" aria-label="Pages" hidden><button type="button" class="shr-prev" aria-label="Previous page">\u2039</button><span aria-live="polite"></span><button type="button" class="shr-next" aria-label="Next page">\u203a</button></div>'
      + '<img alt=""><video muted playsinline loop hidden></video><p class="shr-msg" aria-live="polite"></p>'
      + '<div class="shr-edit" hidden><div class="shr-pics" role="group" aria-label="Pick a picture"></div><div class="shr-text"><div class="shr-lab"><label for="shrText">Add your own message</label><button type="button" class="shr-undo">Reset</button></div><input id="shrText" type="text" maxlength="100" autocomplete="off" enterkeyhint="done" placeholder="Type your message">'
      + '</div></div><div class="shr-btns">'
      + '<button type="button" class="shr-go">Share</button><a class="shr-dl" download>Save image</a><button type="button" class="shr-x">Close</button></div>'
      + '<p class="shr-tip">Or press and hold the image to save it.</p></div>';
    document.body.appendChild(box);
    box.addEventListener('click', function(e){ if(e.target === box && !(cur && cur.d.edit)) close(); }); // a message card stays open, so tapping away from the keyboard doesn't lose the text
    box.querySelector('.shr-x').onclick = close;
    [].forEach.call(box.querySelectorAll('.shr-mode button'), function(b){ b.onclick = function(){ if(cur && cur.d) mode(b.getAttribute('data-m')); }; });
    document.addEventListener('keydown', function(e){ if(box.hidden) return; if(e.key === 'Escape') close();
      else if(cur && cur.pages && e.key === 'ArrowLeft') page(cur.pi - 1); else if(cur && cur.pages && e.key === 'ArrowRight') page(cur.pi + 1); });
    box.querySelector('.shr-prev').onclick = function(){ if(cur) page(cur.pi - 1); };
    box.querySelector('.shr-next').onclick = function(){ if(cur) page(cur.pi + 1); };
    var im = box.querySelector('.shr-in>img'), sx = null, sy = 0; // swipe the image to change pages
    im.addEventListener('touchstart', function(e){ sx = e.touches.length === 1 ? e.touches[0].clientX : null; sy = e.touches[0].clientY; }, {passive:true});
    im.addEventListener('touchend', function(e){ if(sx === null || !cur || !cur.pages) return; var t = e.changedTouches[0], dx = t.clientX - sx, dy = t.clientY - sy; sx = null;
      if(Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.5) page(cur.pi + (dx < 0 ? 1 : -1)); }, {passive:true});
    box.querySelector('.shr-go').onclick = function(){
      if(!cur) return;
      var text = (cur.d.share || cur.d.title + (cur.d.big ? ': ' + cur.d.big : '')) + '. More Josh Allen records at ' + cur.link;
      var file = new File([cur.blob], cur.name, {type: cur.blob.type || 'image/png'});
      var data = {files:[file], title:'Josh Allen: ' + cur.d.title, text:text};
      if(cur.pages){ // every page in one share; phones that take only one file get the page on screen
        var all = {files: cur.pages.map(function(p){ return new File([p.blob], p.name, {type:'image/png'}); }), title: data.title, text: text};
        if(navigator.canShare && navigator.canShare(all)) data = all;
      }
      if(navigator.canShare && navigator.canShare(data)) navigator.share(data).catch(function(){});
      else if(navigator.share) navigator.share({title:data.title, text:text, url:cur.link}).catch(function(){});
      else if(navigator.clipboard){ navigator.clipboard.writeText(text).then(function(){ msg('Link copied. Save the image, then paste the link with your post.'); }); }
    };
    return box;
  }
  // Cards with edit: true get a message box. What's typed replaces d.line on the card; Reset brings the original back.
  // d.pics: [[library key, label], ...] adds picture choices beside the message box; the pick replaces d.bg.
  // The text is only drawn on the visitor's own image; nothing is sent or saved.
  var edT = 0, edN = 0;
  function busy(on){ box.querySelector('.shr-go').disabled = on; var a = box.querySelector('.shr-dl'); a.style.pointerEvents = on ? 'none' : ''; a.style.opacity = on ? '.5' : ''; }
  function editor(d, img){
    var ed = box.querySelector('.shr-edit'), inp = ed.querySelector('input'), un = ed.querySelector('.shr-undo'), orig = d.line || '', me = cur, bg = d.bg, pk = 0;
    var pics = ed.querySelector('.shr-pics'), P = d.edit && d.pics || []; pics.innerHTML = ''; pics.hidden = P.length < 2;
    ed.hidden = !d.edit; box.classList.toggle('shr-ed', !!d.edit); if(!d.edit) return;
    inp.value = orig; un.hidden = true;
    function redraw(){
      var n = ++edN, d2 = {}; for(var k in d) d2[k] = d[k]; d2.line = inp.value.trim(); d2.bg = bg;
      draw(d2, img).toBlob(function(blob){
        if(n !== edN || cur !== me) return;
        if(!blob){ busy(false); msg('Sorry, the card could not be updated.'); return; }
        var old = me.url; me.d = d2; me.blob = me.img = blob; me.url = URL.createObjectURL(blob);
        box.querySelector('.shr-in img').src = me.url; box.querySelector('.shr-dl').href = me.url; URL.revokeObjectURL(old); busy(false);
      }, 'image/png');
    }
    inp.oninput = function(){ un.hidden = inp.value === orig; busy(true); edN++; clearTimeout(edT); edT = setTimeout(redraw, 200); };
    if(P.length > 1) P.forEach(function(p){
      var b = document.createElement('button'), t = document.createElement('img'); b.type = 'button'; b.setAttribute('aria-label', p[1]); b.setAttribute('aria-pressed', String(p[0] === bg));
      t.alt = ''; t.crossOrigin = 'anonymous'; t.src = LIB + p[0] + '.webp'; b.appendChild(t); pics.appendChild(b);
      b.onclick = function(){ var n = ++pk; busy(true); edN++; clearTimeout(edT); msg('');
        cardBg({bg: p[0]}, null).then(function(im2){ if(n !== pk || cur !== me) return;
          if(im2){ img = im2; bg = p[0]; [].forEach.call(pics.children, function(x){ x.setAttribute('aria-pressed', String(x === b)); }); }
          else msg('That picture could not load. Try again.');
          redraw(); }); };
    });
    inp.onkeydown = function(e){ if(e.key === 'Enter') inp.blur(); };
    un.onclick = function(){ inp.value = orig; inp.oninput(); };
  }
  // Show page i of a card with several pages
  function page(i){
    if(!cur || !cur.pages || i < 0 || i >= cur.pages.length) return;
    var p = cur.pages[i], im = box.querySelector('.shr-in>img'), a = box.querySelector('.shr-dl'), nav = box.querySelector('.shr-pg'), n = cur.pages.length;
    cur.pi = i; cur.blob = cur.img = p.blob; cur.url = p.url; cur.name = p.name;
    im.src = p.url; im.alt = 'Share card: ' + cur.d.title + ', page ' + (i + 1) + ' of ' + n + '. ' + p.items.map(function(x){ return x.t; }).join('; ');
    a.href = p.url; a.download = p.name;
    nav.querySelector('span').textContent = 'Page ' + (i + 1) + ' of ' + n;
    nav.querySelector('.shr-prev').disabled = i === 0; nav.querySelector('.shr-next').disabled = i === n - 1;
  }
  function blobOf(d, img){ return new Promise(function(ok, no){ draw(d, img).toBlob(function(b){ b ? ok(b) : no('no image'); }, 'image/png'); }); }
  function msg(t){ box.querySelector('.shr-msg').textContent = t || ''; }
  var opens = 0;
  function open(d){
    var my = ++opens, pgs = null;
    viewer(); free(cur); cur = null; box.querySelector('.shr-pg').hidden = true; box.classList.remove('shr-multi'); box.querySelector('.shr-go').textContent = 'Share';
    msg('Making your card…'); box.hidden = false; document.documentElement.classList.add('shr-open');
    var im = box.querySelector('img'); im.removeAttribute('src'); clearTimeout(edT); edN++; busy(false); box.querySelector('.shr-edit').hidden = true; box.classList.remove('shr-ed');
    box.querySelector('.shr-go').hidden = !navigator.share && !navigator.clipboard;
    assets().then(function(img){ return cardBg(d, img); }).then(function(img){
      pgs = d.mvp && window.JPAMvp ? JPAMvp.pages(d) : d.items && d.items.length ? listPages(d) : [d];
      return pgs.reduce(function(P, o){ return P.then(function(out){ return blobOf(o, img).then(function(b){ out.push(b); return out; }); }); }, Promise.resolve([])).then(function(blobs){
        if(my !== opens || box.hidden) return; // closed, or another card was opened meanwhile
        var blob = blobs[0];
        var name = 'josh-allen-' + String(d.title).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) + '.png';
        cur = {d:d, blob:blob, img:blob, name:name, url:URL.createObjectURL(blob), link:SITE + '/' + (d.url || '')};
        var md = box.querySelector('.shr-mode'); md.hidden = !(d.wp && (vidType() || window.VideoEncoder)); vbtn('Video');
        if(d.wp && window.VideoEncoder && window.JPAMp4) setTimeout(startVideo, 300);
        [].forEach.call(md.querySelectorAll('button'), function(b){ b.setAttribute('aria-pressed', String(b.getAttribute('data-m') === 'img')); });
        var vv = box.querySelector('video'); vv.hidden = true; vv.pause(); im.hidden = false; box.querySelector('.shr-dl').textContent = 'Save image';
        im.src = cur.url; im.alt = 'Share card: ' + d.title;
        var a = box.querySelector('.shr-dl'); a.href = cur.url; a.download = name; editor(d, img);
        if(blobs.length > 1){
          URL.revokeObjectURL(cur.url);
          cur.pages = blobs.map(function(b, i){ return {blob: b, url: URL.createObjectURL(b), items: pgs[i].items, name: name.replace(/\.png$/, '-' + (i + 1) + '-of-' + blobs.length + '.png')}; });
          box.querySelector('.shr-pg').hidden = false; box.classList.add('shr-multi'); a.textContent = 'Save this page';
          var one = new File([blob], 'a.png', {type:'image/png'}), many = false;
          try { many = !!(navigator.canShare && navigator.canShare({files: blobs.map(function(){ return one; })})); } catch(e){}
          if(many) box.querySelector('.shr-go').textContent = 'Share all ' + blobs.length;
          page(0);
        }
        msg(''); box.querySelector('.shr-x').focus();
      });
    }).catch(function(){ msg('Sorry, the card could not be made. Check your connection and try again.'); });
  }
  // One listener for every Share button on the page (records, tiles, NFL firsts, records watch)
  document.addEventListener('click', function(e){
    var b = e.target.closest && e.target.closest('[data-share]');
    if(!b) return;
    e.preventDefault(); e.stopPropagation();
    try { open(JSON.parse(b.getAttribute('data-share'))); } catch(err){}
  }, true);
  // Helper for pages building HTML strings
  window.JPAShare = {
    btn: function(d, label){
      var j = JSON.stringify(d).replace(/&/g, '&amp;').replace(/'/g, '&#39;').replace(/</g, '&lt;');
      return '<button type="button" class="shr" data-share=\'' + j + '\' aria-label="Share' + (label ? ': ' + String(label).replace(/"/g, '&quot;') : '') + '">'
        + '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>Share</button>';
    },
    open: open
  };
})();
