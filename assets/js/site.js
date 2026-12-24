/* Vantage Clinical site script: header, menu, film, reveals, map, comparison sorting,
   timeline cases, study filters, feasibility form and newsletter. */
{
  const d = document;
  d.documentElement.classList.add('js');
  // Forms only send from the live domain; previews say so instead of pretending.
  const LIVE = /(^|\.)vantage-ct\.com$/i.test(location.hostname);
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Mobile menu: closes on Escape, link choice, outside click, focus leaving the header, or a wide window
  const header = d.querySelector('.site-header');
  const toggle = d.querySelector('.nav-toggle');
  const menu = d.getElementById('menu');
  // Old one-page addresses (vantage-ct.com/#contact and the like) go to their new pages
  const old = d.querySelector('[data-old-anchors]');
  if (old && location.hash) {
    try {
      const to = JSON.parse(old.dataset.oldAnchors)[location.hash.slice(1)];
      if (to) location.replace(to);
    } catch (e) { /* leave the page as it is */ }
  }

  // Over a photo hero the header is clear until the page scrolls or the menu opens
  const solid = () => {
    if (!header || !header.classList.contains('over')) return;
    const open = toggle && toggle.getAttribute('aria-expanded') === 'true';
    header.classList.toggle('solid', open || window.scrollY > 24);
  };
  if (header && header.classList.contains('over')) {
    solid();
    window.addEventListener('scroll', solid, { passive: true });
  }

  // Film: plays in place on the live site; elsewhere it opens on YouTube.
  // When it ends, the player closes and the still comes back, so no suggested videos show
  d.querySelectorAll('[data-film]').forEach(link => {
    if (!LIVE) { link.target = '_blank'; link.rel = 'noopener'; }
    link.addEventListener('click', e => {
      if (!LIVE) return;
      e.preventDefault();
      const f = d.createElement('iframe');
      const origin = new URL(link.dataset.film).origin;
      f.src = link.dataset.film + '&origin=' + encodeURIComponent(location.origin);
      f.referrerPolicy = 'strict-origin-when-cross-origin';
      f.title = 'Film: Inside a public hospital in Astana';
      f.allow = 'autoplay; fullscreen; picture-in-picture';
      f.allowFullscreen = true;
      const box = link.parentNode;
      let heard = false;
      const onMessage = m => {
        if (m.origin !== origin || m.source !== f.contentWindow) return;
        heard = true;
        let p; try { p = JSON.parse(m.data); } catch (_) { return; }
        const state = p.event === 'onStateChange' ? p.info : p.info && p.info.playerState;
        if (state !== 0) return;
        window.removeEventListener('message', onMessage);
        const back = d.activeElement === f;
        f.remove();
        box.appendChild(link);
        if (back) link.focus({ preventScroll: true });
      };
      window.addEventListener('message', onMessage);
      // Ask the player to report its state, again until it answers
      let tries = 0;
      f.addEventListener('load', () => {
        const ask = () => {
          if (heard || !f.isConnected || tries++ > 40) return;
          f.contentWindow.postMessage(JSON.stringify({ event: 'listening', id: 'film', channel: 'widget' }), origin);
          setTimeout(ask, 250);
        };
        ask();
      });
      box.appendChild(f);
      link.remove();
      f.focus();
    });
  });

  // Content rises gently into view, below the first screen only
  if (!reduce && 'IntersectionObserver' in window) {
    const els = [...d.querySelectorAll('.band .h2, .band .h2s, .band .stats, .band .cards, .band .models, .band .evid, .band .scards, .band .feats, .band .steps, .band .icards, .film-box, .gov, .fig, .ctable')];
    const io = new IntersectionObserver(entries => entries.forEach(en => { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } }), { rootMargin: '0px 0px -8% 0px' });
    els.forEach(el => { if (el.getBoundingClientRect().top > window.innerHeight) { el.classList.add('rise'); io.observe(el); } });
  }
  if (header && toggle && menu) {
    const isOpen = () => toggle.getAttribute('aria-expanded') === 'true';
    const setOpen = open => {
      toggle.setAttribute('aria-expanded', String(open));
      menu.classList.toggle('open', open);
      d.documentElement.classList.toggle('menu-open', open);
      solid();
    };
    toggle.addEventListener('click', () => setOpen(!isOpen()));
    menu.addEventListener('click', e => { if (e.target.closest('a')) setOpen(false); });
    d.addEventListener('click', e => { if (isOpen() && !header.contains(e.target)) setOpen(false); });
    header.addEventListener('focusout', e => { if (isOpen() && e.relatedTarget && !header.contains(e.relatedTarget)) setOpen(false); });
    d.addEventListener('keydown', e => { if (e.key === 'Escape' && isOpen()) { setOpen(false); toggle.focus(); } });
    // The full nav shows only when the whole header row fits (fonts and text spacing vary); otherwise the menu button does
    const row = header.querySelector('.hdr');
    const fit = () => {
      header.classList.remove('tight');
      const nav = row.querySelector('.nav');
      const last = row.lastElementChild;
      const edge = row.getBoundingClientRect().right - (parseFloat(getComputedStyle(row).paddingRight) || 0);
      const tight = row.scrollWidth > row.clientWidth + 1 || (last && last.getBoundingClientRect().right > edge + 1) || (nav && nav.offsetWidth > 0 && nav.scrollWidth > nav.clientWidth + 1);
      header.classList.toggle('tight', tight);
      if (!tight && getComputedStyle(toggle).display === 'none') setOpen(false);
    };
    fit();
    if ('ResizeObserver' in window) {
      const ro = new ResizeObserver(fit);
      ro.observe(row);
      const nv = row.querySelector('.nav');
      if (nv) ro.observe(nv);
    } else window.addEventListener('resize', fit);
    if (d.fonts && d.fonts.ready) d.fonts.ready.then(fit);
  }

  // Map points appear once, when the map scrolls into view
  const reveals = d.querySelectorAll('.reveal');
  if (!reduce && 'IntersectionObserver' in window) {
    const revealObserver = new IntersectionObserver(entries => entries.forEach(en => {
      if (en.isIntersecting) { en.target.classList.add('in'); revealObserver.unobserve(en.target); }
    }), { threshold: 0.25 });
    reveals.forEach(el => revealObserver.observe(el));
  } else {
    reveals.forEach(el => el.classList.add('in'));
  }

  // Country comparison: sort by cost or start-up, and say so to screen readers
  d.querySelectorAll('[data-sortable]').forEach(box => {
    const rows = box.querySelector('[data-rows]');
    const buttons = box.querySelectorAll('[data-sort]');
    const live = box.querySelector('[data-sort-status]');
    const heads = { cost: box.querySelector('.crow.head .c'), start: box.querySelector('.crow.head .s') };
    buttons.forEach(b => b.addEventListener('click', () => {
      const key = b.dataset.sort;
      const other = key === 'cost' ? 'start' : 'cost';
      [...rows.children]
        .sort((x, y) => (x.dataset[key] - y.dataset[key]) || (x.dataset[other] - y.dataset[other]))
        .forEach(r => rows.appendChild(r));
      buttons.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      Object.entries(heads).forEach(([k, h]) => { if (h) h.setAttribute('aria-sort', k === key ? 'ascending' : 'none'); });
      if (live) live.textContent = key === 'cost' ? 'Sorted by cost, lowest first.' : 'Sorted by time to first patient, shortest first, using the middle of each range.';
    }));
  });

  // Newsletter: the button opens the MailerLite sign-up page
  d.querySelectorAll('[data-newsletter]').forEach(a => a.addEventListener('click', () => {
    if (LIVE && window.plausible) window.plausible('Newsletter Signup');
  }));

  // Timeline: shortest and longest case, with site contracting alongside the regulatory review
  d.querySelectorAll('[data-timeline]').forEach(fig => {
    const max = Number(fig.dataset.timeline) || 10;
    const cap = fig.querySelector('[data-caption]');
    const chart = fig.querySelector('.gantt');
    let shown = (fig.querySelector('[data-case][aria-pressed=true]') || {}).dataset?.case || 'hi';
    const show = mode => {
      fig.querySelectorAll('i[data-s-lo]').forEach(s => {
        const d = s.dataset['d' + (mode === 'lo' ? 'Lo' : 'Hi')];
        s.style.left = (s.dataset['s' + (mode === 'lo' ? 'Lo' : 'Hi')] / max * 100).toFixed(1) + '%';
        s.style.width = (d / max * 100).toFixed(1) + '%';
        const t = s.querySelector('b');
        if (t) {
          t.textContent = t.dataset[mode];
          // A label wider than its bar sits just outside it
          s.classList.toggle('out', t.offsetWidth + 8 > d / max * s.parentElement.clientWidth);
        }
      });
      shown = mode;
      fig.querySelectorAll('.g-pin').forEach(p => {
        p.style.left = (p.dataset[mode] / max * 100).toFixed(1) + '%';
        const t = p.querySelector('b'); if (t) t.textContent = t.dataset[mode];
      });
      fig.querySelectorAll('[data-case]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.case === mode)));
      if (cap) cap.textContent = cap.dataset[mode];
      if (chart) chart.setAttribute('aria-label', chart.dataset[mode]);
    };
    fig.querySelectorAll('[data-case]').forEach(b => b.addEventListener('click', () => show(b.dataset.case)));
    if (chart && 'ResizeObserver' in window) new ResizeObserver(() => show(shown)).observe(chart);
  });

  // Track record: filter open studies by status, sponsor and city
  d.querySelectorAll('[data-filters]').forEach(box => {
    const rows = [...box.querySelectorAll('[data-status]')];
    const pills = [...box.querySelectorAll('[data-pick]')];
    const selects = [...box.querySelectorAll('select[data-key]')];
    const count = box.querySelector('[data-count]');
    const empty = box.querySelector('[data-empty]');
    const reset = box.querySelector('[data-reset]');
    let status = 'all';
    const matchesSelects = r => selects.every(s => !s.value || (r.dataset[s.dataset.key] || '').split('|').includes(s.value));
    const apply = () => {
      let shown = 0;
      rows.forEach(r => {
        const ok = (status === 'all' || r.dataset.status === status) && matchesSelects(r);
        r.hidden = !ok;
        if (ok) shown++;
      });
      pills.forEach(p => {
        const n = rows.filter(r => matchesSelects(r) && (p.dataset.pick === 'all' || r.dataset.status === p.dataset.pick)).length;
        p.querySelector('[data-n]').textContent = n;
      });
      if (count) count.textContent = shown === 1 ? 'Showing 1 study' : `Showing ${shown} studies`;
      if (empty) empty.hidden = shown > 0;
      if (reset) reset.hidden = status === 'all' && selects.every(s => !s.value);
    };
    pills.forEach(p => p.addEventListener('click', () => {
      status = p.dataset.pick;
      pills.forEach(x => x.setAttribute('aria-pressed', String(x === p)));
      apply();
    }));
    selects.forEach(s => s.addEventListener('change', apply));
    if (reset) reset.addEventListener('click', () => {
      status = 'all';
      selects.forEach(s => { s.value = ''; });
      pills.forEach(x => x.setAttribute('aria-pressed', String(x.dataset.pick === 'all')));
      apply();
      pills[0].focus();
    });
    apply();
  });

  // Feasibility assessment: four steps, sent to Formspree from the live site
  d.querySelectorAll('form[data-feasibility]').forEach(form => {
    form.noValidate = true;
    const steps = [...form.querySelectorAll('.ff-step')];
    const bars = form.querySelectorAll('.ff-prog span');
    const now = form.querySelector('[data-step-now]');
    const status = form.querySelector('.ff-status');
    const submitBtn = form.querySelector('[type=submit]');
    let current = 0;
    let sending = false;
    const say = (msg, isError) => { status.textContent = msg; status.classList.toggle('err', Boolean(isError)); };
    const go = (n, focus) => {
      current = n;
      steps.forEach((s, k) => s.classList.toggle('on', k === n));
      bars.forEach((b, k) => b.classList.toggle('on', k <= n));
      if (now) now.textContent = n + 1;
      say('');
      summary = false;
      if (focus) steps[n].querySelector('legend').focus();
    };
    const errorOf = el => d.getElementById(el.id + '-e');
    const checkField = el => {
      const bad = !el.checkValidity();
      const box = errorOf(el);
      if (bad) el.setAttribute('aria-invalid', 'true'); else el.removeAttribute('aria-invalid');
      if (box) box.textContent = bad ? (el.validity.typeMismatch ? 'Enter a valid work email, such as name@company.com.' : el.dataset.msg || 'Complete this field.') : '';
      return !bad;
    };
    // Validates every field in a step, shows each message, and focuses the first problem
    let summary = false;
    const sum = bad => {
      const names = bad.map(el => (form.querySelector(`label[for="${el.id}"]`) || {}).firstChild?.textContent?.trim()).filter(Boolean);
      say(bad.length === 1 ? `Please fix 1 field: ${names[0]}.` : `Please fix ${bad.length} fields: ${names.join(', ')}.`, true);
      summary = true;
    };
    const checkStep = k => {
      const bad = [...steps[k].querySelectorAll('input, select, textarea')].filter(el => el.name && !checkField(el));
      if (!bad.length) return true;
      if (k !== current) go(k);
      sum(bad);
      bad[0].focus();
      return false;
    };
    // Once a field is fixed, the summary above the buttons lists only what is left, or clears
    const recheck = e => {
      if (e.target.getAttribute('aria-invalid') !== 'true') return;
      checkField(e.target);
      if (!summary) return;
      const left = [...steps[current].querySelectorAll('[aria-invalid="true"]')];
      if (left.length) sum(left); else { say(''); summary = false; }
    };
    form.addEventListener('input', recheck);
    form.addEventListener('change', recheck);
    form.addEventListener('click', e => {
      const btn = e.target.closest('[data-next], [data-back]');
      if (!btn) return;
      if (btn.hasAttribute('data-next')) { if (checkStep(current)) go(Math.min(current + 1, steps.length - 1), true); }
      else go(Math.max(current - 1, 0), true);
    });
    form.addEventListener('submit', async e => {
      e.preventDefault();
      // Enter in an earlier step moves to the next step instead of skipping ahead
      if (current < steps.length - 1) { if (checkStep(current)) go(current + 1, true); return; }
      for (let k = 0; k < steps.length; k++) if (!checkStep(k)) return;
      if (sending || form.querySelector('[name=_gotcha]').value) return;
      if (!LIVE) {
        say('This is a preview, so nothing was sent. On vantage-ct.com this form goes to the Vantage inbox.');
        return;
      }
      sending = true;
      submitBtn.disabled = true;
      submitBtn.textContent = 'Sending…';
      const ctrl = 'AbortController' in window ? new AbortController() : null;
      const timer = ctrl ? setTimeout(() => ctrl.abort(), 20000) : 0;
      try {
        const res = await fetch(form.action, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' }, signal: ctrl ? ctrl.signal : undefined });
        if (!res.ok) {
          let msg = '';
          try { const data = await res.json(); msg = (data.errors || []).map(x => x.message).join(' '); } catch (err) { msg = ''; }
          throw new Error(msg);
        }
        if (window.plausible) window.plausible('Feasibility Request');
        form.innerHTML = '<div class="ff-done" tabindex="-1"><h3>Thank You</h3><p>We have your request and will reply by email with next steps.</p></div>';
        form.querySelector('.ff-done').focus();
      } catch (err) {
        sending = false;
        submitBtn.disabled = false;
        submitBtn.textContent = 'Send for Assessment';
        say(`Your request was not sent. ${err && err.message ? err.message + ' ' : ''}Please try again, or email info@vantage-ct.com.`, true);
      } finally {
        clearTimeout(timer);
      }
    });
    go(0);
  });

  // Printing (or saving a PDF) shows every FAQ answer, then restores the page
  window.addEventListener('beforeprint', () => d.querySelectorAll('details:not([open])').forEach(el => { el.open = true; el.dataset.printOpened = '1'; }));
  window.addEventListener('afterprint', () => d.querySelectorAll('details[data-print-opened]').forEach(el => { el.open = false; delete el.dataset.printOpened; }));
}
