/* Cartoons (2026-12-11): a book played as a cartoon and directed by its owner. Runs after tools/ui/seed.js (window.SEED).
   Resolves to {ok, log}. Keep log lines ASCII (the Windows console). */
(async function () {
  const log = [], t0 = Date.now();
  const say = (m) => log.push(((Date.now() - t0) / 1000).toFixed(1) + 's ' + m);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 20000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  const byText = (sel, text) => $$(sel).find((e) => e.textContent.trim().replace(/\s+/g, ' ') === text);
  async function click(sel, text) {
    const el = await until(() => (text ? byText(sel, text) : $(sel)), sel + (text ? ' "' + text + '"' : ''));
    el.scrollIntoView({ block: 'center' });
    el.click();
    return el;
  }
  function type(input, value) {
    input.focus();
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    input.dispatchEvent(new Event('blur', { bubbles: true }));
  }
  async function page(hash, ready, what) {
    if (location.hash !== hash) window.UI_READY = false;  // the old page stays until the router runs
    location.hash = hash;
    await until(() => window.UI_READY && location.hash === hash && ready(), what || hash, 30000);
    await sleep(300);
  }
  const ok = (cond, msg) => { if (!cond) throw new Error('FAILED: ' + msg); say('ok   ' + msg); };

  try {
    // ---- cartoons (2026-12-11): the book plays as a cartoon; the owner directs it
    const bookHash = window.SEED.book, bookId = bookHash.split('/')[1];
    await page(bookHash, () => $('.rd-book'), 'book for the cartoon link');
    ok($$('a').some((a) => /Watch as a cartoon/.test(a.textContent) && a.getAttribute('href') === '#cartoon/' + bookId), 'book: a Watch as a cartoon button');
    await page('#cartoons', () => $$('.tn-card').length >= 2, 'cartoons page');
    ok($$('.tn-card').some((a) => a.getAttribute('href') === '#cartoon/' + bookId) && $$('.tn-steps li').length === 3, 'cartoons: your book is a cartoon, examples too');
    const toon = () => { const m = $('.lh-toon'); return m && m.lhToon; };
    await page('#cartoon/' + bookId, () => toon() && toon().state().ready, 'cartoon page');
    let st = toon().state();
    const shots0 = JSON.parse(toon().shots());
    ok(st.shots === shots0.length && shots0[0].kind === 'title' && shots0[shots0.length - 1].kind === 'end' && st.w === 1280 && st.h === 720,
      'cartoon: title + ' + (shots0.length - 2) + ' scenes + The End, wide 1280x720');
    ok($('.tn-side') && $('.tn-side').offsetParent && /The title/.test($('.tn-side').innerText), 'cartoon: the owner gets the director (starting at the title)');
    const heroShot = shots0.find((x) => x.kind === 'page' && x.hero);
    while (!new RegExp('Scene ' + (heroShot.i + 1) + ' of').test($('.tn-side').innerText)) { await click('.anvil-role-btn-icon button', 'Next scene'); await sleep(300); }
    await click('.tn-chip', 'Hop');
    await until(() => JSON.parse(toon().shots())[heroShot.k].act === 'hop' && byText('.tn-chip.on', 'Hop'), 'hop chosen');
    ok(true, 'director: choosing Hop changes the scene at once');
    await click('.tn-chip', 'Snow');
    type($('input.anvil-role-tn-say, .anvil-role-tn-say input'), 'Hello, bears!');
    await until(() => JSON.parse(toon().shots())[heroShot.k].say === 'Hello, bears!' && JSON.parse(toon().shots())[heroShot.k].fx === 'snow', 'say + snow', 15000);
    // hold-to-record: press on the picture and drag while the scene plays
    await click('.anvil-role-btn button', 'Record a path');
    await until(() => toon().state().armed === heroShot.k && toon().state().ready, 'armed');
    const cv = $('.tn-canvas'), r = cv.getBoundingClientRect();
    const ev = (type, x, y) => cv.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, clientX: r.left + r.width * x, clientY: r.top + r.height * y, isPrimary: true }));
    ev('pointerdown', .5, .7);
    for (let i = 1; i <= 12; i++) { await sleep(110); ev('pointermove', .5 - i * .02, .7 + i * .005); }
    ok(toon().state().dragging && toon().state().t > shots0[heroShot.k].start, 'record: the scene plays while you hold');
    ev('pointerup', .26, .76);
    await until(() => JSON.parse(toon().shots())[heroShot.k].path, 'path saved in the direction');
    await until(() => /Saved/.test($('.tn-save').innerText), 'saved', 20000);
    ok(true, 'record: letting go keeps the path, and the direction saves by itself');
    await click('.anvil-role-seg-btn button', 'Reel');
    await until(() => toon().state().w === 720 && toon().state().h === 1280, 'reel shape');
    ok(true, 'cartoon: the Reel shape is 720x1280');
    await sleep(300);
    await until(() => /Saved/.test($('.tn-save').innerText), 'saved again', 20000);
    await page('#home', () => window.UI_READY, 'away');
    await page('#cartoon/' + bookId, () => toon() && toon().state().ready, 'cartoon reloaded');
    const back = JSON.parse(toon().shots())[heroShot.k];
    ok(back.act === 'hop' && back.fx === 'snow' && back.say === 'Hello, bears!' && back.path && toon().state().shape === 'reel' && /Directed by you/.test($('.bk-head').innerText),
      'cartoon: the direction is still there after reloading');
    toon().go(heroShot.k); toon().play();
    await until(() => toon().state().t > back.start + .8, 'playing on', 15000).catch(() => null);
    st = toon().state();
    ok(st.playing && st.t > back.start + .8 && st.hero && st.fx === 'snow', 'cartoon: plays (hero at ' + (st.hero || []).join(',') + ') ' + JSON.stringify({ playing: st.playing, t: st.t, start: back.start, fx: st.fx }));
    toon().pause();
    if (window.MediaRecorder && HTMLCanvasElement.prototype.captureStream) {
      const blob = await toon().exportVideo({ until: 1.5 });
      ok(blob && blob.size > 1000 && /video/.test(blob.type), 'video: a ' + blob.type + ' of ' + blob.size + ' bytes');
    }
    await click('.anvil-role-btn button', 'Start over');
    const yes2 = await until(() => $$('.anvil-modal button, .modal button').find((b) => b.textContent.trim() === 'Start over' && b.offsetParent), 'confirm start over');
    yes2.click();
    await until(() => JSON.parse(toon().shots())[heroShot.k].act !== 'hop' && /Automatic direction/.test($('.bk-head').innerText), 'back to automatic', 20000);
    ok(toon().state().shape === 'wide', 'cartoon: Start over goes back to automatic');

    say('PASSED');
    return { ok: true, log: log };
  } catch (e) {
    say(String(e && e.message || e));
    return { ok: false, log: log };
  }
})();
