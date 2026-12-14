/* Pro Football Hall of Fame: a little gold jacket next to every Hall of Famer named on the stat cards,
   and a gold-outlined, softly glowing pill for them on the mountain pages.
   NAMES: every Hall of Famer who can show up on the site (record cards, Records watch, Weekly Record Recap,
   NFL firsts, every mountain), plus a few other Hall of Fame quarterbacks, backs and receivers in case a
   record card names them later. Checked Dec. 14, 2026, through the Class of 2026 (Drew Brees, Larry Fitzgerald,
   Roger Craig, Luke Kuechly, Adam Vinatieri). After each August enshrinement, add the new class's players here.
   Names are matched ignoring case, spaces and periods ("O.J. Simpson" = "O. J. Simpson").
   JPAHof.is(name)        true for a Hall of Famer
   JPAHof.mark(text)      plain text -> escaped HTML with the jacket after each Hall of Famer's name
   JPAHof.decorate(el)    same, on the text already inside an element (skips buttons and links)
   JPAHof.jacket          the jacket's HTML (an empty span, so it adds nothing to the text)
   JPAHof.img             the jacket as an Image, for drawing on the share cards */
(function(){
  var NAMES = [
    // quarterbacks
    'Troy Aikman','Sammy Baugh','George Blanda','Terry Bradshaw','Drew Brees','Dutch Clark','Len Dawson','John Elway',
    'Brett Favre','Dan Fouts','Benny Friedman','Otto Graham','Bob Griese','Arnie Herber','Sonny Jurgensen','Jim Kelly',
    'Bobby Layne','Sid Luckman','Peyton Manning','Dan Marino','Joe Montana','Warren Moon','Joe Namath','Ken Stabler',
    'Bart Starr','Roger Staubach','Fran Tarkenton','Y.A. Tittle','Johnny Unitas','Norm Van Brocklin','Kurt Warner',
    'Bob Waterfield','Steve Young',
    // running backs
    'Marcus Allen','Cliff Battles','Jerome Bettis','Jim Brown','Earl Campbell','Roger Craig','Larry Csonka','Terrell Davis',
    'Eric Dickerson','Tony Dorsett','Bill Dudley','Marshall Faulk','Frank Gifford','Franco Harris','Paul Hornung',
    'Edgerrin James','John Henry Johnson','Leroy Kelly','Tuffy Leemans','Floyd Little','Curtis Martin','Ollie Matson',
    'Hugh McElhenny','Lenny Moore','Marion Motley','Bronko Nagurski','Walter Payton','Joe Perry','John Riggins',
    'Barry Sanders','Gale Sayers','O.J. Simpson','Emmitt Smith','Jim Taylor','Thurman Thomas','LaDainian Tomlinson',
    'Steve Van Buren',
    // receivers and tight ends
    'Lance Alworth','Raymond Berry','Fred Biletnikoff','Cliff Branch','Isaac Bruce','Harold Carmichael','Cris Carter',
    'Mike Ditka','Tom Fears','Larry Fitzgerald','Antonio Gates','Tony Gonzalez','Marvin Harrison','Bob Hayes','Elroy Hirsch',
    'Don Hutson','Michael Irvin','Andre Johnson','Calvin Johnson','Charlie Joiner','Steve Largent','Dante Lavelli',
    'James Lofton','John Mackey','Don Maynard','Tommy McDonald','Bobby Mitchell','Art Monk','Randy Moss','Ozzie Newsome',
    'Terrell Owens','Drew Pearson','Pete Pihos','Andre Reed','Jerry Rice','Shannon Sharpe','Sterling Sharpe',
    'John Stallworth','Lynn Swann','Charley Taylor','Paul Warfield','Tim Brown'
  ];
  function key(n){ return String(n == null ? '' : n).toLowerCase().replace(/[^a-z]/g, ''); }
  var SET = {}; NAMES.forEach(function(n){ SET[key(n)] = 1; });
  function is(n){ return !!SET[key(n)]; }
  var TIP = 'Pro Football Hall of Fame';
  var jacket = '<span class="hof-j" role="img" aria-label="' + TIP + '" title="' + TIP + '"></span>';
  function esc(t){ return String(t == null ? '' : t).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  // One pattern for all names; periods optional, any spacing; a possessive ('s) stays with the name.
  function pat(n){ return n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\\\.\s*/g, '\\.?\\s*').replace(/ +/g, '\\s+'); }
  var src = '(^|[^A-Za-z])(' + NAMES.slice().sort(function(a, b){ return b.length - a.length; }).map(pat).join('|') + ")((?:['’]s)?)(?![A-Za-z])";
  function rx(){ return new RegExp(src, 'g'); }
  function mark(text){
    var s = String(text == null ? '' : text), out = '', last = 0, m, r = rx();
    while((m = r.exec(s))){
      var start = m.index + m[1].length, end = start + m[2].length + m[3].length;
      out += esc(s.slice(last, start)) + esc(s.slice(start, end)) + jacket; last = end;
    }
    return out + esc(s.slice(last));
  }
  var SKIP = {BUTTON:1, A:1, SCRIPT:1, STYLE:1, TEXTAREA:1, INPUT:1, SVG:1, svg:1};
  function decorate(root){
    if(!root || !document.createTreeWalker) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {acceptNode: function(n){
      for(var p = n.parentNode; p && p !== root; p = p.parentNode){ if(SKIP[p.nodeName] || (p.classList && p.classList.contains('hof-j'))) return NodeFilter.FILTER_REJECT; }
      return rx().test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP; }}), list = [], n;
    while((n = w.nextNode())) list.push(n);
    list.forEach(function(node){
      var s = node.nodeValue, r = rx(), m, last = 0, frag = document.createDocumentFragment(), added = 0;
      while((m = r.exec(s))){
        var end = m.index + m[1].length + m[2].length + m[3].length;
        var nx = node.nextSibling; // already marked (the jacket right after this text)
        if(end === s.length && nx && nx.classList && nx.classList.contains('hof-j')) break;
        frag.appendChild(document.createTextNode(s.slice(last, end)));
        var t = document.createElement('span'); t.innerHTML = jacket; frag.appendChild(t.firstChild);
        last = end; added++;
      }
      if(!added) return;
      frag.appendChild(document.createTextNode(s.slice(last)));
      node.parentNode.replaceChild(frag, node);
    });
  }
  // The same jacket as a picture, for the share cards' canvas (same artwork as .hof-j in css/site.css)
  var img = null;
  try{ img = new Image(); img.src = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnIHZpZXdCb3g9JzAgMCAyNCAyNCc+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSdnJyB4MT0nMCcgeTE9JzAnIHgyPScuOScgeTI9JzEnPjxzdG9wIG9mZnNldD0nMCcgc3RvcC1jb2xvcj0nI2ZmZjFiZCcvPjxzdG9wIG9mZnNldD0nLjQnIHN0b3AtY29sb3I9JyNmM2M4NDcnLz48c3RvcCBvZmZzZXQ9JzEnIHN0b3AtY29sb3I9JyNiODgyMGYnLz48L2xpbmVhckdyYWRpZW50PjxsaW5lYXJHcmFkaWVudCBpZD0ncycgeDE9JzAnIHkxPScwJyB4Mj0nMCcgeTI9JzEnPjxzdG9wIG9mZnNldD0nMCcgc3RvcC1jb2xvcj0nI2U2YjUzMicvPjxzdG9wIG9mZnNldD0nMScgc3RvcC1jb2xvcj0nI2E1NzMwYScvPjwvbGluZWFyR3JhZGllbnQ+PC9kZWZzPjxnIHN0cm9rZT0nIzZiNDcwMCcgc3Ryb2tlLXdpZHRoPScxJyBzdHJva2UtbGluZWpvaW49J3JvdW5kJz48cGF0aCBkPSdNNS42IDQuNSA0IDUuNEMzIDYgMi42IDYuOSAyLjYgOC4yTDIuMiAyMC43YzAgLjYuMy45LjkuOWgzLjNsLjQtMTIuMmMwLTIuMy0uNC0zLjgtMS4yLTQuOVpNMTguNCA0LjVsMS42LjljMSAuNiAxLjQgMS41IDEuNCAyLjhsLjQgMTIuNWMwIC42LS4zLjktLjkuOWgtMy4zbC0uNC0xMi4yYzAtMi4zLjQtMy44IDEuMi00LjlaJyBmaWxsPSd1cmwoI3MpJy8+PHBhdGggZD0nTTguOCAyLjQgNS42IDQuNWMuOCAxLjEgMS4yIDIuNiAxLjIgNC45bC0uNCAxMi4yaDExLjJsLS40LTEyLjJjMC0yLjMuNC0zLjggMS4yLTQuOWwtMy4yLTIuMVonIGZpbGw9J3VybCgjZyknLz48cGF0aCBkPSdNOC44IDIuNCAxMiAxMS4ybDMuMi04LjhaJyBmaWxsPScjZmZmJyBzdHJva2Utd2lkdGg9Jy44Jy8+PC9nPjxwYXRoIGQ9J00xMS4zIDMuMmgxLjRsLS4yIDQuOS0uNSAxLjUtLjUtMS41WicgZmlsbD0nIzAwMzM4ZCcvPjxwYXRoIGQ9J004LjggMi40IDcuNiA3LjJsMi4xLjktLjkgMS4zTDEyIDE0LjRNMTUuMiAyLjRsMS4yIDQuOC0yLjEuOS45IDEuM0wxMiAxNC40VjIxLjYnIGZpbGw9J25vbmUnIHN0cm9rZT0nIzZiNDcwMCcgc3Ryb2tlLXdpZHRoPScuODUnIHN0cm9rZS1saW5lam9pbj0ncm91bmQnLz48Y2lyY2xlIGN4PScxMi45JyBjeT0nMTYuNScgcj0nLjgnIGZpbGw9JyM2YjQ3MDAnLz48Y2lyY2xlIGN4PScxMi45JyBjeT0nMTkuMycgcj0nLjgnIGZpbGw9JyM2YjQ3MDAnLz48cGF0aCBkPSdNMTQuOSAxMS4zaDJ2MS4zYzAgLjgtLjU1IDEuMjUtMSAxLjQ1LS40NS0uMi0xLS42NS0xLTEuNDVaJyBmaWxsPScjNmI0NzAwJy8+PC9zdmc+'; }catch(e){}
  window.JPAHof = {is: is, mark: mark, decorate: decorate, jacket: jacket, names: NAMES, img: img};
})();
