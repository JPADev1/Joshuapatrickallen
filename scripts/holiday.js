// Holiday greeting button, near the top of the stats and Next game pages. Opens the usual share card (scripts/share.js):
//  - Thanksgiving (4th Thursday of November, Eastern time): turkey-leg background, "Happy Thanksgiving". ?tg previews it.
//  - Happy Holidays (dates in HH below, Eastern time): Santa hat and eggnog background, "Happy Holidays". ?hh previews it.
(function(){
  var spot = document.getElementById('holiday'); if(!spot) return;
  var HH = ['2026-12-24', '2026-12-27']; // first and last day the Happy Holidays button shows
  var today = new Date().toLocaleDateString('en-CA', {timeZone: 'America/New_York'}), d = today.split('-'), day = +d[2], q = location.search;
  var tg = d[1] === '11' && day >= 22 && day <= 28 && new Date(+d[0], 10, day).getDay() === 4;
  var hh = today >= HH[0] && today <= HH[1];
  if(/[?&]tg\b/.test(q)){ tg = true; hh = false; } else if(/[?&]hh\b/.test(q)){ hh = true; tg = false; }
  if(!tg && !hh) return;
  var g = tg ? {name: 'Happy Thanksgiving', bg: 'share-bg-thanksgiving', icon: '🦃'} : {name: 'Happy Holidays', bg: 'share-bg-christmas', icon: '🎄'};
  var card = {title: g.name, bg: g.bg, url: '', share: g.name + ' from Not Joshing Around ' + g.icon};
  if(hh){ card.title = 'Happy Holidays from notjoshingaround.com'; card.edit = true; // edit: people can type their own line
    card.pics = [['share-bg-christmas', 'Santa hat and eggnog'], ['share-bg-christmas-horse', 'Riding the horse']]; // and pick a picture
    // The Broncos joke only runs until kickoff (Dec. 25, 4:30 p.m. ET), since the game can change the seeding.
    if(Date.now() < Date.parse('2026-12-25T16:30:00-05:00')) card.line = 'Don\u2019t worry Broncos, Santa still gives presents to 2nd seeds.'; }
  spot.innerHTML = '<button type="button" class="tgsend" data-share=\'' + JSON.stringify(card).replace(/'/g, '&#39;') + '\'>'
    + '<span aria-hidden="true">' + g.icon + '</span> Send a ' + g.name + ' card</button>';
  spot.hidden = false;
})();
