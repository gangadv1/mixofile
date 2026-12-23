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

async function call(method, path, body) {
  let res;
  try {
    res = await fetch(`/api/${path}`, {
      method,
      headers: {
        ...(body && { 'Content-Type': 'application/json' }),
        ...(home.drive && path !== 'home' && path !== 'copy' && { 'X-Drive': home.drive }),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error('No connection. Check your internet and try again.');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (data.detail === 'restarted') throw new Restarted();
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Something in there isn’t quite right. Check it and try again.');
  }
  return data;
}

// Free hosting forgets everything when it sleeps, so this browser keeps a copy of
// the drive. When the server comes back empty, the copy goes back up.
const COPY = 'mixofile-copy';
class Restarted extends Error {
  constructor() { super('The site restarted, so your drive was put back. Try that again.'); }
}

const hasCopy = () => { try { return !!localStorage.getItem(COPY); } catch { return true; } };

async function saveCopy() {
  try {
    const copy = await call('GET', 'copy');
    localStorage.setItem(COPY, JSON.stringify({ ...copy, drive: home.drive }));
  } catch (e) { console.warn('Could not save a copy in this browser', e); }
}

async function putCopyBack() {
  let copy;
  try { copy = JSON.parse(localStorage.getItem(COPY)); } catch { return false; }
  if (!copy?.people?.length) return false;
  // Same database and same person, but empty? Then they deleted it, maybe on another
  // device, so it must not come back.
  if (copy.drive === home.drive && !home.new) { localStorage.removeItem(COPY); return false; }
  const { restored } = await call('POST', 'copy', { people: copy.people });
  return restored;
}

async function api(method, path, body) {
  try {
    const data = await call(method, path, body);
    if (method !== 'GET') await saveCopy();
    return data;
  } catch (e) {
    if (e instanceof Restarted) {
      person = draft = null; // the old page numbers don't exist any more
      if (location.hash === '#home' || !location.hash) await route();
      else location.hash = 'home';
    }
    throw e;
  }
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

// Spotify's rules: show the real cover whole, unchanged, and link back to the song.
const art = (p) => p.cover_url
  ? `<img class="art" src="${esc(p.cover_url)}" alt="" referrerpolicy="no-referrer">`
  : '<span class="art empty" aria-hidden="true">♪</span>';
const service = (p) => (p.spotify_id || p.cover_url?.includes('scdn.co') || p.cover_url?.includes('spotifycdn.com') ? 'spotify' : 'apple');
const serviceName = { spotify: 'Spotify', apple: 'Apple Music' };
// The official logo or badge, from static/logos. Shows the name if there's no file yet.
const logo = (which) => (home.logos?.[which]
  ? `<img class="logo-${which}" src="${esc(home.logos[which])}" alt="${serviceName[which]}">` : `<small>${serviceName[which]}</small>`);
const trackLink = (p) => (p.spotify_id ? `https://open.spotify.com/track/${p.spotify_id}` : p.song_link || '');

// The official player from whichever service the song came from.
function player(p) {
  const apple = p.song_link?.startsWith('https://music.apple.com/');
  if (!p.spotify_id && !apple) return '';
  const src = p.spotify_id ? `https://open.spotify.com/embed/track/${p.spotify_id}` : p.song_link.replace('https://music.', 'https://embed.music.');
  return `<iframe title="Song player" src="${esc(src)}" height="${p.spotify_id ? 152 : 175}" loading="lazy" allow="autoplay *; encrypted-media *; clipboard-write; fullscreen"></iframe>`;
}

// The song part of a form. Used for new people and for editing a song.
const songFields = (p) => `
  <label>Song name<input name="song" maxlength="80" required value="${esc(p.song)}"></label>
  <label>Artist<input name="artist" maxlength="80" required value="${esc(p.artist)}"></label>
  <input type="hidden" name="cover_url" value="${esc(p.cover_url ?? '')}"><input type="hidden" name="song_link" value="${esc(p.song_link ?? '')}">
  <div class="found" aria-live="polite">${p.cover_url ? art(p) : ''}</div>
  <button class="btn small white" type="button" data-do="find-cover">Find the cover</button>
  <label>Why is this their song? (optional)<input name="why" maxlength="200" value="${esc(p.why)}" placeholder="We played it the whole way home"></label>
  <details><summary>Use a Spotify link instead</summary><label>Spotify song link<input name="spotify" type="url" maxlength="300" value="${p.spotify_id ? trackLink(p) : ''}" placeholder="In Spotify: Share, then Copy Song Link"></label></details>`;
const noSong = { song: '', artist: '', why: '' };

function pickCover(form, match) {
  form.elements.cover_url.value = match?.cover_url ?? '';
  form.elements.song_link.value = match?.song_link ?? '';
}

async function findCover(form) {
  const box = $('.found', form);
  const title = form.elements.song.value.trim();
  const artist = form.elements.artist.value.trim();
  if (!title || !artist) { box.textContent = 'Type the song and the artist first.'; return; }
  form.elements.spotify.value = '';
  pickCover(form, null);
  box.textContent = 'Looking for the cover…';
  let matches;
  try {
    matches = await api('GET', `songs?title=${encodeURIComponent(title)}&artist=${encodeURIComponent(artist)}`);
  } catch (e) { box.textContent = e.message; return; }
  // Ignore this answer if the person has typed something else since.
  if (title !== form.elements.song.value.trim() || artist !== form.elements.artist.value.trim()) return;
  if (!matches.length) { box.textContent = 'No cover found. Check the spelling, or use a Spotify link.'; return; }
  box.innerHTML = `<fieldset><legend>Tap the right cover</legend><div class="covers">${matches.map((m, i) => `<label><input type="radio" name="pick" value="${i}" ${i ? '' : 'checked'}>${art(m)}<span>${esc(m.title)}<br>${esc(m.artist)}</span></label>`).join('')}</div>${logo('apple')}</fieldset>`;
  pickCover(form, matches[0]);
  box.onchange = (e) => pickCover(form, matches[Number(e.target.value)]);
}

// The message people actually send: the memo, then the song.
function withSong(words, p, feeling) {
  const intro = feeling === 'song' ? '' : 'This song reminded me of you: ';
  return `${words}\n\n🎵 ${intro}${p.song}, ${p.artist}${trackLink(p) ? `\n${trackLink(p)}` : ''}`;
}

// Pages ---------------------------------------------------------------------

function showHome() {
  if (!home.people.length) {
    view.innerHTML = `<section class="hero"><div>
        <h1>This song reminded me of you</h1>
        <p>Everyone you love has a song. Save it with your memories, and when you don’t know what to say, Mixofile helps you write a message to send with it.</p>
        <div class="row"><button class="btn pink" data-do="open-new">Make your first mixofile</button><button class="btn white" data-do="sample">Try it with made-up friends</button></div>
      </div>${cassette('Songs that know us')}</section>`;
    return;
  }
  const pick = [...home.people].sort((a, b) => a.last_hey.localeCompare(b.last_hey))[0];
  view.innerHTML = `<section class="hero"><div>
      <h1>Whose song is it today?</h1>
      <p>You’ve been quiet with ${esc(pick.name)} the longest. Send them <b>${esc(pick.song)}</b> and tell them it made you think of them.</p>
      <a class="btn pink" href="#person-${pick.id}">Write to ${esc(pick.name)}</a>
    </div>${cassette(esc(shorten(`${pick.song}, for ${pick.name}`, 25)))}</section>
    <section class="band drive"><h2>Your memory drive</h2><div class="folders">${home.people.map((p) => `
      <a class="folder ${p.color}" href="#person-${p.id}"><span class="tab"></span><span class="body">${face()}
        <strong>${esc(p.name)}</strong><span class="song">${art(p)}<span><b>${esc(p.song)}</b>${esc(p.artist)}${p.cover_url ? logo(service(p)) : ''}</span></span>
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
      <div class="record"><div class="sleeve">${art(p)}<span class="vinyl"></span></div><p><b>${esc(p.song)}</b>${esc(p.artist)}${p.why ? `<span class="hand">${esc(p.why)}</span>` : ''}${trackLink(p) ? `<a href="${esc(trackLink(p))}" target="_blank" rel="noopener" aria-label="Listen on ${serviceName[service(p)]}">${home.logos?.[service(p)] ? logo(service(p)) : `Listen on ${serviceName[service(p)]}`}</a>` : ''}</p></div>
      <details class="card" ${p.cover_url ? '' : 'open'}><summary>${p.cover_url ? 'Edit song' : 'Add the album cover'}</summary><form id="song-form">${songFields(p)}
        <button class="btn small blue">Save song</button></form></details>
      ${player(p)}
      <h2>Memories</h2>
      <div class="polaroids">${p.memories.map((m) => `<article class="polaroid" data-memory="${m.id}">${picture(m.picture)}<p class="hand">${esc(m.text)}</p><button class="x" data-do="drop-memory" data-id="${m.id}" aria-label="Delete this memory">×</button></article>`).join('') || '<p>No memories yet. Add one small, true thing.</p>'}</div>
      <form id="memory-form" class="card"><label>Add a memory<input id="memory-text" name="text" maxlength="200" required placeholder="We shared one earphone on the bus"></label>
        <fieldset><legend>Picture</legend><div class="pics">${Object.keys(pictureNames).map((k, i) => `<label title="${pictureNames[k]}"><input type="radio" name="picture" value="${k}" ${i ? '' : 'checked'} aria-label="${pictureNames[k]}">${picture(k)}</label>`).join('')}</div></fieldset>
        <button class="btn small blue">Save memory</button></form>
      <div class="row"><button class="btn small white" data-do="album">Save as album</button><button class="link" data-do="hey">We talked today</button><button class="link" data-do="drop-person">Delete this mixofile</button></div>
    </section>
    <section class="writer"><h2>Write to ${esc(p.name)}</h2><p>You send it yourself. ${esc(p.name)} can’t see this page.</p>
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
    <label class="attach"><input type="checkbox" id="with-song" ${m.noSong ? '' : 'checked'}>${art(person)}<span>Send the song too<span>${draft.feelingUsed === 'song' ? '' : 'This song reminded me of you: '}${esc(person.song)}, ${esc(person.artist)}</span>${trackLink(person) ? '' : '<span>Find its cover to add a link they can play.</span>'}</span></label>
    <div class="row"><button class="btn green" data-do="whatsapp">Send on WhatsApp</button><button class="btn pink" data-do="copy">Copy</button><button class="btn white" data-do="later">${m.later ? 'It’s in your pile' : 'Not yet'}</button><button class="btn white" data-do="sent">I sent it</button></div>
    <div class="row vote"><b>Did this sound like you?</b>${[['yes', 'That’s me'], ['no', 'Not really']].map(([k, t]) => `<button class="btn small ${m.vote === k ? 'blue' : 'white'}" data-do="vote" data-id="${k}" aria-pressed="${m.vote === k}">${t}</button>`).join('')}</div>`;
}

// Actions -------------------------------------------------------------------

async function loadHome() {
  home = await call('GET', 'home');
  if (!home.people.length) {
    let restored = false;
    try { restored = await putCopyBack(); } catch (e) { console.warn('Could not put the copy back', e); }
    if (restored) {
      home = await call('GET', 'home');
      if (location.hash.startsWith('#person-')) { person = draft = null; history.replaceState(null, '', '#home'); }
      toast('Welcome back! Your mixofiles are here.');
    }
  } else if (!hasCopy()) await saveCopy();
  $('#demo').hidden = !home.demo;
  $('#temporary').hidden = !home.temporary;
  $('#move').hidden = home.temporary || !home.people.length;
  $('#kept').textContent = home.temporary
    ? 'Your drive is saved in this browser, so clearing your browsing data deletes it. Use “Save as album” to keep a PDF.'
    : 'Your drive is saved online. Keep your private link safe: it’s the only way back in if you clear your browsing data.';
  $('#pile').textContent = `Not yet pile (${home.later.length})`;
}

// Opening a private link: #key-... Never leave the key in the address bar.
async function openLink() {
  const key = location.hash.match(/^#key-([\w-]{43})$/)?.[1];
  if (!key) return;
  history.replaceState(null, '', '#home');
  if (!confirm('Open the drive from this link in this browser? Only say yes if it’s your own link: anyone who has it can read everything you add. If this browser already has a different drive, save its private link first.')) return;
  await call('POST', 'key', { key });
  person = draft = null;
  localStorage.removeItem(COPY);
  toast('Your drive is open on this device.');
}

async function route() {
  try {
    await openLink();
    await loadHome();
    const hash = location.hash.slice(1);
    const id = hash.match(/^person-(\d+)$/)?.[1];
    if (id) {
      if (person?.id !== Number(id)) draft = null;
      person = await api('GET', `people/${id}`);
      draft ??= { feeling: 'song', notes: {}, memo: null };
      showPerson();
      if (!person.cover_url) findCover($('#song-form'));
    } else if (hash === 'later') showLater();
    else if (hash === 'learning') await showLearning();
    else showHome();
  } catch (e) {
    view.innerHTML = `<section class="band"><h1>Oops</h1><p>${esc(e.message)}</p><a class="btn pink" href="#home">Back to drive</a></section>`;
  }
}

async function copyText(words, done = 'Copied! Paste it wherever you two talk.') {
  try {
    await navigator.clipboard.writeText(words);
    toast(done);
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

const fullMessage = () => (draft.memo.noSong ? draft.memo.text : withSong(draft.memo.text, person, draft.feelingUsed));
function laterText(id) {
  const m = home.later.find((x) => x.id === Number(id));
  return withSong(m.text, m, m.feeling);
}

const actions = {
  'open-new': () => { $('#person-form .error').textContent = ''; $('#song-fields').innerHTML = songFields(noSong); $('#new-person').showModal(); },
  move: async () => { const { key } = await api('GET', 'key'); $('#key').value = `${location.origin}/#key-${key}`; $('#move-dialog').showModal(); },
  'copy-key': () => copyText($('#key').value, 'Copied! Open it on your other device.'),
  'new-key': async () => { if (!confirm('Make a new link? The old one stops working, and other devices will need the new one.')) return; const { key } = await api('DELETE', 'key'); $('#key').value = `${location.origin}/#key-${key}`; toast('New link made. The old one no longer works.'); },
  'close-move': () => $('#move-dialog').close(),
  'find-cover': (id, el) => findCover(el.form),
  close: () => $('#new-person').close(),
  sample: async () => { await api('POST', 'sample'); await route(); },
  feeling: (id) => { draft.feeling = id; showFeelings(); },
  vote: async (id) => { await saveMemo({ vote: id }); draft.memo.vote = id; showMemo(); toast(id === 'yes' ? 'Yay! Your next memo will learn from this one.' : 'Got it. The next one will try a different tone.'); },
  copy: async () => { await saveMemo(); await copyText(fullMessage()); },
  whatsapp: async () => {
    draft.memo.text = $('#memo-text').value.trim();
    if (!draft.memo.text) throw new Error('The memo is empty.');
    // Open first: browsers block new tabs that open after a wait.
    window.open(`https://wa.me/?text=${encodeURIComponent(fullMessage())}`, '_blank', 'noopener');
    await saveMemo();
    toast('Pick them in WhatsApp and press send. Then tap “I sent it” here.');
  },
  later: async () => { await saveMemo({ status: 'later' }); draft.memo.later = true; showMemo(); await loadHome(); toast('Saved in your Not yet pile.'); },
  sent: async () => { await saveMemo({ status: 'sent' }); draft.memo = null; showMemo(); await loadHome(); toast('Yay! You said it.'); },
  album: () => window.print(),
  hey: async () => { await api('POST', `people/${person.id}/hey`); toast('Lovely. Noted!'); },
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
  try { await actions[el.dataset.do](el.dataset.id, el); } catch (err) { toast(err.message); }
});

document.addEventListener('input', (e) => {
  if (e.target.id === 'situation') draft.notes[draft.feeling] = e.target.value;
  if (e.target.id === 'with-song') draft.memo.noSong = !e.target.checked;
});

// Find covers by themselves once both boxes are filled, or from a Spotify link.
document.addEventListener('change', async (e) => {
  const { form, name } = e.target;
  if (!form?.elements.cover_url) return;
  if (name === 'song' || name === 'artist') {
    if (form.elements.song.value.trim() && form.elements.artist.value.trim()) await findCover(form);
  } else if (name === 'spotify' && e.target.value.trim()) {
    const box = $('.found', form);
    try {
      const s = await api('GET', `song?link=${encodeURIComponent(e.target.value.trim())}`);
      pickCover(form, null);
      if (s.title && !form.elements.song.value) form.elements.song.value = s.title.slice(0, 80);
      box.innerHTML = s.cover_url ? art(s) : 'Spotify didn’t send a cover for that link.';
    } catch (err) { box.textContent = err.message; }
  }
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
    } else if (form.id === 'song-form') {
      person = await api('PATCH', `people/${person.id}`, values);
      await refreshPerson();
      toast(person.cover_url ? 'Song saved.' : 'Song saved, but no cover was found.');
    } else if (form.id === 'memory-form') {
      await api('POST', `people/${person.id}/memories`, values);
      await refreshPerson();
      $('#memory-text').focus();
    } else if (form.id === 'memo-form') {
      const id = person.id;
      const feeling = draft.feeling;
      button.textContent = 'Rewinding memories…';
      document.body.classList.add('playing');
      const memo = await api('POST', `people/${id}/memos`, { feeling, situation: $('#situation').value });
      if (person?.id === id && $('#memo')) {
        // A song feels odd on an apology or when someone's hurting, so leave it off there.
        draft.memo = { ...memo, noSong: ['sorry', 'here'].includes(feeling) };
        draft.feelingUsed = feeling;
        showMemo(); $('#memo').scrollIntoView({ block: 'nearest' }); }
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
addEventListener('hashchange', async () => { await route(); scrollTo(0, 0); view.focus({ preventScroll: true }); });
route();
