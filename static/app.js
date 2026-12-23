import { cover, coverNames } from './covers.js';
import { cassette, face, picture, pictureNames } from './pictures.js';

const $ = (s, root = document) => root.querySelector(s);
const view = $('#view');
const colors = ['pink', 'yellow', 'blue', 'green', 'purple', 'orange'];

let home = { people: [], later: [], feelings: {} };
let person = null; // the open mixofile
let draft = null; // what is on the memo page: {feeling, notes, memo, vote, step}

// Anything a person typed goes through esc() before it becomes HTML.
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const shorten = (s, n) => ([...s].length > n ? [...s].slice(0, n - 1).join('') + '…' : s);

async function api(method, path, body) {
  let res;
  try {
    res = await fetch(`/api/${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('No connection. Check your internet and try again.');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Something in there isn’t quite right. Check it and try again.');
  }
  return data;
}

let toastTimer;
function toast(message) {
  $('#toast').textContent = message;
  $('#toast').className = 'show';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('#toast').className = ''; }, 4000);
}

const daysSince = (iso) => Math.floor((Date.now() - new Date(iso)) / 864e5);
function quiet(iso) {
  const d = daysSince(iso);
  if (d < 1) return 'You talked today';
  if (d < 14) return `Quiet for ${d} day${d === 1 ? '' : 's'}`;
  if (d < 60) return `Quiet for ${Math.floor(d / 7)} weeks`;
  return `Quiet for ${Math.floor(d / 30)} months`;
}
const count = (n) => `${n} ${n === 1 ? 'memory' : 'memories'}`;

// Pages ---------------------------------------------------------------------

function showHome() {
  if (!home.people.length) {
    view.innerHTML = `<section class="hero"><div>
        <h1>Say hey to your favourite people</h1>
        <p>Keep a little folder for each person, with their song and your memories. When you don’t know what to say, turn a memory into a message.</p>
        <div class="row"><button class="btn pink" data-do="open-new">Make your first mixofile</button><button class="btn white" data-do="sample">Try it with made-up friends</button></div>
      </div>${cassette('Songs that know us')}</section>`;
    return;
  }
  const pick = [...home.people].sort((a, b) => a.last_hey.localeCompare(b.last_hey))[0];
  view.innerHTML = `<section class="hero"><div>
      <h1>Who needs a hey today?</h1>
      <p>${esc(pick.name)} is the one you’ve been quiet with longest. ${pick.memory_count ? `You’ve got ${count(pick.memory_count)} saved, and any of them would make a good hello.` : 'Add a memory and turn it into a hello.'}</p>
      <a class="btn pink" href="#person-${pick.id}">Say hey to ${esc(pick.name)}</a>
    </div>${cassette(esc(shorten(`For ${pick.name}`, 22)))}</section>
    <section class="band drive"><h2>Your memory drive</h2><div class="folders">${home.people.map((p) => `
      <a class="folder ${p.color}" href="#person-${p.id}"><span class="tab"></span><span class="body">${face()}
        <strong>${esc(p.name)}</strong><span class="song">${cover(p.cover)}<span><b>${esc(p.song)}</b>${esc(p.artist)}</span></span>
        <span>${count(p.memory_count)}. ${quiet(p.last_hey)}.</span></span></a>`).join('')}</div></section>`;
}

async function showLearning() {
  const rows = await api('GET', 'learning');
  view.innerHTML = `<section class="band pinkish"><h1>What Mixofile is learning</h1>
    <p>For each feeling it tries three writing styles. Votes from everyone who uses this site teach it which to try more often. Only the counts are shared, never anyone’s words.</p>
    <div class="cards">${rows.map((r) => `<article class="card"><h2>${esc(r.feeling)}</h2>${r.styles.map((s) => {
    const n = s.yes + s.no;
    return `<div><b>${esc(s.label)}</b><div class="bar"><i style="width:${n ? (100 * s.yes) / n : 0}%"></i></div>${n ? `${s.yes} of ${n} said “That’s me”` : 'No votes yet'}</div>`;
  }).join('')}</article>`).join('')}</div></section>`;
}

function showLater() {
  view.innerHTML = `<section class="band pinkish"><h1>Not yet pile</h1>
    <p>Memos you aren’t ready to send. No rush.</p>
    <div class="cards">${home.later.map((m) => `<article class="card"><b>For ${esc(m.name)}</b><p class="hand">${esc(m.text)}</p>
      <div class="row"><button class="btn small pink" data-do="copy-later" data-id="${m.id}">Copy</button><button class="btn small white" data-do="sent-later" data-id="${m.id}">I sent it</button><button class="link" data-do="drop-later" data-id="${m.id}">Delete</button></div></article>`).join('') || '<p class="card">Nothing here. When a memo feels right but the moment doesn’t, press “Not yet” and it waits here.</p>'}</div></section>`;
}

function showPerson() {
  const p = person;
  view.innerHTML = `<div class="band pinkish"><div class="title"><a class="btn small yellow" href="#home">Back to drive</a><h1>${esc(p.name)}’s mixofile</h1></div>
    <div class="desk"><section>
      ${cassette(esc(shorten(p.song, 22)))}
      <div class="record"><div class="sleeve">${cover(p.cover)}<span class="vinyl"></span></div><p><b>${esc(p.song)}</b>${esc(p.artist)}<button class="link" data-do="next-cover">Change cover</button></p></div>
      ${p.spotify_id ? `<iframe title="Spotify player" src="https://open.spotify.com/embed/track/${esc(p.spotify_id)}" height="152" loading="lazy" allow="encrypted-media; clipboard-write; fullscreen"></iframe>` : ''}
      <h2>Memories</h2>
      <div class="polaroids">${p.memories.map((m) => `<article class="polaroid" data-memory="${m.id}">${picture(m.picture)}<p class="hand">${esc(m.text)}</p><button class="x" data-do="drop-memory" data-id="${m.id}" aria-label="Delete this memory">×</button></article>`).join('') || '<p>No memories yet. Add one small, true thing.</p>'}</div>
      <form id="memory-form" class="card"><label>Add a memory<input id="memory-text" name="text" maxlength="200" required placeholder="We shared one earphone on the bus"></label>
        <fieldset><legend>Picture</legend><div class="pics">${Object.keys(pictureNames).map((k, i) => `<label title="${pictureNames[k]}"><input type="radio" name="picture" value="${k}" ${i ? '' : 'checked'} aria-label="${pictureNames[k]}">${picture(k)}</label>`).join('')}</div></fieldset>
        <button class="btn small blue">Save memory</button></form>
      <div class="row"><button class="link" data-do="hey">We talked today</button><button class="link" data-do="drop-person">Delete this mixofile</button></div>
    </section>
    <section class="writer"><h2>Write ${esc(p.name)} a memo</h2>
      <div class="row" id="feelings"></div>
      <form id="memo-form"><label>What’s going on?<input id="situation" maxlength="300" required></label><button class="btn pink" id="write">Write it</button></form>
      <div id="memo"></div></section></div></div>`;
  showFeelings();
  showMemo();
}

function showFeelings() {
  $('#feelings').innerHTML = Object.entries(home.feelings).map(([k, f]) => `<button class="btn small ${k === draft.feeling ? 'on' : 'white'}" data-do="feeling" data-id="${k}" aria-pressed="${k === draft.feeling}">${esc(f.label)}</button>`).join('');
  $('#situation').value = draft.notes[draft.feeling] ?? '';
  $('#situation').placeholder = home.feelings[draft.feeling].hint;
}

function showMemo() {
  const m = draft.memo;
  document.querySelectorAll('.polaroid').forEach((el) => el.classList.toggle('used', !!m?.used.includes(Number(el.dataset.memory))));
  if (!m) {
    $('#memo').innerHTML = '<p class="blank">Pick a feeling, say what’s going on, and your memo appears here.</p>';
    return;
  }
  const used = person.memories.filter((x) => m.used.includes(x.id)).map((x) => esc(x.text)).join(', ');
  $('#memo').innerHTML = `
    ${m.needs_care ? '<p class="care" role="alert">This sounds serious, and a message may not be enough. If someone could be in danger, call them or go to them, tell someone you trust, and contact your local emergency number.</p>' : ''}
    <label class="paper">Your memo. Change anything you like.<textarea id="memo-text" class="hand" rows="7" maxlength="1000">${esc(m.text)}</textarea></label>
    <p class="source"><b>Memory used:</b> ${used || 'none'}. Check it’s all true before you send it.</p>
    <div class="row"><button class="btn pink" data-do="copy">Copy memo</button><button class="btn white" data-do="later">${m.later ? 'It’s in your pile' : 'Not yet'}</button><button class="btn white" data-do="sent">I sent it</button></div>
    <div class="row vote"><b>Did this sound like you?</b>${[['yes', 'That’s me'], ['no', 'Not really']].map(([k, t]) => `<button class="btn small ${m.vote === k ? 'blue' : 'white'}" data-do="vote" data-id="${k}" aria-pressed="${m.vote === k}">${t}</button>`).join('')}</div>`;
}

// Actions -------------------------------------------------------------------

async function loadHome() {
  home = await api('GET', 'home');
  $('#demo').hidden = !home.demo;
  $('#pile').textContent = `Not yet pile (${home.later.length})`;
}

async function route() {
  const hash = location.hash.slice(1);
  try {
    await loadHome();
    const id = hash.match(/^person-(\d+)$/)?.[1];
    if (id) {
      if (person?.id !== Number(id)) draft = null;
      person = await api('GET', `people/${id}`);
      draft ??= { feeling: 'miss', notes: {}, memo: null };
      showPerson();
    } else if (hash === 'later') showLater();
    else if (hash === 'learning') await showLearning();
    else showHome();
  } catch (e) {
    view.innerHTML = `<section class="band"><h1>Oops</h1><p>${esc(e.message)}</p><a class="btn pink" href="#home">Back to drive</a></section>`;
  }
}

async function copyText(words) {
  try {
    await navigator.clipboard.writeText(words);
    toast('Copied! Paste it wherever you two talk.');
  } catch {
    toast('Your browser blocked copying. Select the text and copy it.');
  }
}

// Save the user's own edits, since those teach the app how they write.
async function saveMemo(changes = {}) {
  const words = $('#memo-text').value.trim();
  if (!words) throw new Error('The memo is empty.');
  draft.memo.text = words;
  await api('PATCH', `memos/${draft.memo.id}`, { text: words, ...changes });
}

const laterText = (id) => home.later.find((m) => m.id === Number(id)).text;

const actions = {
  'open-new': () => { $('#person-form .error').textContent = ''; $('#new-person').showModal(); },
  close: () => $('#new-person').close(),
  sample: async () => { await api('POST', 'sample'); await route(); },
  feeling: (id) => { draft.feeling = id; showFeelings(); },
  vote: async (id) => { await saveMemo({ vote: id }); draft.memo.vote = id; showMemo(); toast(id === 'yes' ? 'Yay! Your next memo will learn from this one.' : 'Got it. The next one will try a different tone.'); },
  copy: async () => { await saveMemo(); await copyText(draft.memo.text); },
  later: async () => { await saveMemo({ status: 'later' }); draft.memo.later = true; showMemo(); await loadHome(); toast('Saved in your Not yet pile.'); },
  sent: async () => { await saveMemo({ status: 'sent' }); draft.memo = null; showMemo(); await loadHome(); toast('Yay! You said it.'); },
  hey: async () => { await api('POST', `people/${person.id}/hey`); toast('Lovely. Noted!'); },
  'next-cover': async () => {
    const all = Object.keys(coverNames);
    const next = all[(all.indexOf(person.cover) + 1) % all.length];
    await api('PATCH', `people/${person.id}`, { cover: next });
    person.cover = next;
    $('.sleeve .cover').outerHTML = cover(next);
  },
  'drop-memory': async (id) => { if (!confirm('Delete this memory?')) return; await api('DELETE', `memories/${id}`); await refreshPerson(); },
  'drop-person': async () => { if (!confirm(`Delete ${person.name}’s mixofile and its memos?`)) return; await api('DELETE', `people/${person.id}`); location.hash = 'home'; },
  'copy-later': (id) => copyText(laterText(id)),
  'sent-later': async (id) => { await api('PATCH', `memos/${id}`, { status: 'sent' }); await route(); toast('Yay! You said it.'); },
  'drop-later': async (id) => { if (!confirm('Delete this memo?')) return; await api('DELETE', `memos/${id}`); await route(); },
  forget: async () => { if (!confirm('Delete every mixofile, memory and memo? This can’t be undone.')) return; await api('DELETE', 'me'); person = draft = null; location.hash = 'home'; await route(); },
};

// Redraw after a memory changes, keeping an unsaved memo edit.
async function refreshPerson() {
  if (draft.memo && $('#memo-text')) draft.memo.text = $('#memo-text').value;
  person = await api('GET', `people/${person.id}`);
  showPerson();
}

document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-do]');
  if (!el) return;
  try { await actions[el.dataset.do](el.dataset.id); } catch (err) { toast(err.message); }
});

document.addEventListener('input', (e) => {
  if (e.target.id === 'situation') draft.notes[draft.feeling] = e.target.value;
});

document.addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = e.target;
  const button = $('button:not([type=button])', form);
  const values = Object.fromEntries(new FormData(form));
  button.disabled = true;
  try {
    if (form.id === 'person-form') {
      const made = await api('POST', 'people', values);
      form.reset();
      $('#new-person').close();
      location.hash = `person-${made.id}`;
    } else if (form.id === 'memory-form') {
      await api('POST', `people/${person.id}/memories`, values);
      await refreshPerson();
      $('#memory-text').focus();
    } else if (form.id === 'memo-form') {
      const id = person.id;
      button.textContent = 'Rewinding memories…';
      document.body.classList.add('playing');
      const memo = await api('POST', `people/${id}/memos`, { feeling: draft.feeling, situation: $('#situation').value });
      if (person?.id === id && $('#memo')) { draft.memo = memo; showMemo(); $('#memo').scrollIntoView({ block: 'nearest' }); }
    }
  } catch (err) {
    if (form.id === 'person-form') $('.error', form).textContent = err.message;
    else toast(err.message);
  } finally {
    button.disabled = false;
    if (form.id === 'memo-form') { button.textContent = 'Write it'; document.body.classList.remove('playing'); }
  }
});

$('#swatches').innerHTML = colors.map((c, i) => `<label class="${c}"><input type="radio" name="color" value="${c}" ${i ? '' : 'checked'} aria-label="${c}"></label>`).join('');
$('#covers').innerHTML = Object.keys(coverNames).map((k, i) => `<label title="${coverNames[k]}"><input type="radio" name="cover" value="${k}" ${i ? '' : 'checked'} aria-label="${coverNames[k]}">${cover(k)}</label>`).join('');
addEventListener('hashchange', async () => { await route(); scrollTo(0, 0); view.focus({ preventScroll: true }); });
route();
