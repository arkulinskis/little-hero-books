/* The 3D lab (local App Server only; run with a real GPU: GL=1 python -I tools/ui_test.py --only lab.js).
   Guests and members never get it; an admin switches it on, then the studio, reader, PDF pages, the painting pictures
   and the skin check run in 3D. Resolves to {ok, log}; leaves window.LAB = {hero, book} for screenshots. */
(async function () {
  const log = [];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 30000);
    while (Date.now() < end) { try { const v = await fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what + ' ' + JSON.stringify(LH.lab3d.stats()));
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  const ok = (c, m) => { if (!c) throw new Error('FAILED: ' + m); log.push('ok   ' + m); };
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  async function page(hash, ready) {
    if (location.hash !== hash) window.UI_READY = false;
    location.hash = hash;
    await until(() => window.UI_READY && location.hash === hash && ready(), hash);
    await sleep(300);
  }
  const drawn = (what) => until(() => LH.lab3d.idle() && $$('svg[data-l3] image').length, what, 60000);
  try {
    UI.store.set('lh3d', true);   // a visitor who sets the flag by hand still gets the drawings
    await page('#library', () => $$('.lh-cover').length > 3);
    ok(!LH.lab3d.on() && !$('svg[data-l3]') && !window.LH_THREE, 'visitors: drawings, nothing 3D loaded');
    UI.store.set('lh3d', false);
    await page('#auth', () => $$('.au-card input').length >= 2);
    const inputs = () => $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]').filter((i) => i.offsetParent);
    const pw = 'Hb-local-admin-Kq7-2026';
    type(inputs()[0], 'admin@example.com'); type(inputs()[1], pw);
    $$('.anvil-role-btn-block button').find((b) => /Sign in/.test(b.textContent)).click();
    await sleep(3000);
    if (location.hash !== '#home') {
      $$('.ui-seg button').find((b) => /Create account/.test(b.textContent)).click();
      await sleep(500);
      const i = inputs(); type(i[0], 'Local Admin'); type(i[1], 'admin@example.com'); type(i[2], pw);
      const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
      $$('.anvil-role-btn-block button').find((b) => /Create account/.test(b.textContent)).click();
    }
    await until(() => location.hash === '#home' && window.UI_READY, 'signed in as admin', 40000);
    await sleep(600);
    if (!$('.sh-hero a.ui-btn')) {
      await page('#studio/new', () => $$('.st-opt').length > 3);
      type($('.st-who input'), 'Juniper'); $('.st-save .anvil-role-ic-check button').click();
      await until(() => location.hash !== '#studio/new' && window.UI_READY, 'hero saved');
      await page('#home', () => $('.sh-hero a.ui-btn'));
    }
    const hero = $('.sh-hero a.ui-btn').getAttribute('href');
    ok($$('.ui-menu button[role=switch]').length === 1 && !LH.lab3d.on(), 'admin: the switch is in the menu, off at first');
    LH.lab3d.set(true);   // (the menu button does this and reloads)
    await page('#library', () => $$('.lh-cover').length > 3);
    await drawn('library covers');
    ok($$('.lh-cover svg[data-l3] image').length >= 4, 'library: covers in 3D');
    await page(hero, () => $$('.st-opt').length > 3);
    await until(() => $('.st-hero canvas.l3-turn'), 'turntable');
    await drawn('studio tiles');
    ok($$('.st-opt svg[data-l3] image').length > 3, 'studio: turntable and option pictures in 3D');
    const t0 = performance.now();
    const marks = [], mo = new MutationObserver((ms) => ms.forEach((m) => m.addedNodes.forEach((n) => { if (n.nodeType === 1) marks.push([Math.round(performance.now() - t0), n.matches('image') ? 'image' : 'html']); })));
    mo.observe(document.body, { childList: true, subtree: true });
    $$('.st-opt')[4].click();
    await sleep(60);
    await drawn('tiles after a pick');
    mo.disconnect();
    const im = marks.filter((m) => m[1] === 'image'), ht = marks.filter((m) => m[1] === 'html');
    log.push('     page rebuilt ' + (ht[0] || [])[0] + '-' + (ht[ht.length - 1] || [])[0] + ' ms, ' + im.length + ' pictures ' + (im[0] || [])[0] + '-' + (im[im.length - 1] || [])[0] + ' ms');
    ok($$('.st-hero canvas.l3-live').length === 1, 'studio: a pick redraws in place (' + Math.round(performance.now() - t0) + ' ms)');
    await page('#home', () => $('.sh-hero'));
    const link = $('a[href^="#book/"]');
    let book = link ? link.getAttribute('href') : null;
    if (!book) {
      $$('.sh-next-item')[0].click();
      await until(() => $('.mk-dialog'), 'make dialog');
      $('.mk-dialog .anvil-role-btn-primary button').click();
      await until(() => /^#book\//.test(location.hash) && window.UI_READY && $('.rd-book'), 'book', 60000);
      book = location.hash;
    } else await page(book, () => $('.rd-book'));
    $('[data-rd-go="0"]').click();
    await until(() => $('.rd-pic canvas.l3-live'), 'living cover', 60000);
    const next = $('[data-rd=next]');
    next.click();
    await until(() => $('.rd-ded canvas.l3-live'), 'dedication portrait');
    next.click();
    await until(() => $('.rd-pic canvas.l3-live'), 'page 1');
    const f0 = LH.lab3d.stats().frames;
    await sleep(1500);
    const fps = Math.round((LH.lab3d.stats().frames - f0) / 1.5);
    ok(fps > 8, 'reader: pages are alive (' + fps + ' frames a second)');
    const t1 = performance.now();
    next.click();
    await until(() => $('.rd-pic canvas.l3-live'), 'page 2');
    ok(true, 'reader: the next page is ready in ' + Math.round(performance.now() - t1) + ' ms');
    // turning pages: the picture has its final size from its very first frame (it once came in too big and shrank after 0.7 s)
    const sizes = [];
    for (const way of ['next', 'next', 'prev', 'next']) {
      const b = $('[data-rd=' + way + ']'); if (!b) continue;
      const was = $('.rd-pic canvas.l3-live'); b.click();
      const end = performance.now() + 1600, seen = [];
      while (performance.now() < end) {
        const c = $('.rd-pic canvas.l3-live');
        if (c && c !== was) seen.push([c.offsetLeft, c.offsetTop, c.offsetWidth, c.offsetHeight, c.parentNode.clientWidth, c.parentNode.clientHeight].map(Math.round).join(' '));
        await new Promise(requestAnimationFrame);
      }
      sizes.push(Array.from(new Set(seen)));
    }
    ok(sizes.length > 2 && sizes.every((q) => { const n = (q[0] || '').split(' ').map(Number); return q.length === 1 && n[2] <= n[4] + 1 && n[3] <= n[5] + 1; }), 'turning pages: the whole picture from the first frame, no zoom ' + JSON.stringify(sizes));
    $('[data-rd=colour]').click();
    await sleep(400);
    ok(!$('.rd-pic canvas') && $('.rd-pic svg') && !$('.rd-pic svg[data-l3]'), 'colour me in: the flat colouring page');
    $('[data-rd=colour]').click();
    await sleep(400);
    const bk = { story: { key: 'bears', title: 'T', color: '#8ED37A', text: new Array(9).fill('{name} said hello.'), source: 's' }, hero: { name: 'Juniper', pronoun: 'she', look: LH.PEOPLE.v3 } };
    let pic = '';
    for (const i of [0, 1, 3, 11]) {
      const b = await LH.paintPicture(bk, i);
      ok(b.type === 'image/png' && b.size > 60000, 'painting source, page ' + i + ': ' + Math.round(b.size / 1024) + ' kB');
      if (i === 3) pic = URL.createObjectURL(b);
    }
    const sk = JSON.parse(await LH.skinCheck(bk, 3, pic));
    ok(sk.pixels > 300 && Math.abs(sk.relative) < 1, 'skin check on the render itself: ' + JSON.stringify(sk));
    const t2 = performance.now(), pdf = await LH.makePdf(bk, null, {});
    ok(pdf.size > 1e6, 'PDF: ' + Math.round(pdf.size / 1024) + ' kB in ' + Math.round((performance.now() - t2) / 1000) + ' s');
    const s = LH.lab3d.stats();
    ok(!s.errors, 'no 3D errors: ' + JSON.stringify(s));
    window.LAB = { hero: hero, book: book };
    return { ok: true, log: log };
  } catch (e) {
    log.push(String((e && e.message) || e));
    return { ok: false, log: log };
  }
})();
