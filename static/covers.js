// Animated album covers. Every one is original: a mood and an animal musician,
// not a copy of any real cover or a drawing of any real artist.
const ink = '#4a1d3f';

const ears = {
  bunny: (c) => `<ellipse cx="84" cy="62" rx="9" ry="28" fill="${c}"/><ellipse cx="116" cy="62" rx="9" ry="28" fill="${c}"/><ellipse cx="84" cy="64" rx="4" ry="18" fill="#ff8fbd"/><ellipse cx="116" cy="64" rx="4" ry="18" fill="#ff8fbd"/>`,
  bear: (c) => `<circle cx="73" cy="80" r="13" fill="${c}"/><circle cx="127" cy="80" r="13" fill="${c}"/>`,
  cat: (c) => `<path d="M63 96l1-46 32 24zM137 96l-1-46-32 24z" fill="${c}"/>`,
  frog: (c) => `<circle cx="80" cy="76" r="14" fill="${c}"/><circle cx="120" cy="76" r="14" fill="${c}"/>`,
  fox: (c) => `<path d="M62 98l-4-52 38 28zM138 98l4-52-38 28z" fill="${c}"/><path d="M66 74l-3-17 14 11zM134 74l3-17-14 11z" fill="${ink}"/>`,
  duck: (c) => `<path d="M100 72q-12-22 4-24-2 10 10 8-8 6-8 16z" fill="${c}"/>`,
};
const mouth = {
  duck: '<path d="M84 114q16-10 32 0-4 12-16 12t-16-12z" fill="#ff7043"/>',
  frog: `<path d="M80 112q20 20 40 0" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`,
};
const animal = (kind, color, prop) => `<g class="bop">
  <path d="M62 200q0-56 38-56t38 56z" fill="${color}"/>${ears[kind](color)}<circle cx="100" cy="106" r="38" fill="${color}"/>
  <circle cx="86" cy="102" r="4.5" fill="${ink}"/><circle cx="114" cy="102" r="4.5" fill="${ink}"/>
  <ellipse cx="75" cy="114" rx="7" ry="4.5" fill="#ff5f9f" opacity=".6"/><ellipse cx="125" cy="114" rx="7" ry="4.5" fill="#ff5f9f" opacity=".6"/>
  ${mouth[kind] ?? `<path d="M92 114q8 9 16 0" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`}${prop}</g>`;

const mic = `<path d="M126 170l-10-34" stroke="${ink}" stroke-width="7" stroke-linecap="round"/><circle cx="114" cy="132" r="10" fill="#e23a63"/>`;
const piano = `<rect x="40" y="160" width="120" height="40" fill="${ink}"/><path d="M46 170h108v30H46z" fill="#fff"/><path d="M62 170v18M78 170v18M100 170v18M116 170v18M132 170v18" stroke="${ink}" stroke-width="7"/>`;
const phones = `<path d="M62 106a38 38 0 0 1 76 0" fill="none" stroke="#fff" stroke-width="7"/><rect x="54" y="98" width="14" height="26" rx="7" fill="#e23a63"/><rect x="132" y="98" width="14" height="26" rx="7" fill="#e23a63"/>`;
const guitar = `<g transform="rotate(-28 100 172)"><rect x="112" y="167" width="66" height="9" fill="${ink}"/><circle cx="84" cy="172" r="20" fill="#c9784f"/><circle cx="108" cy="172" r="15" fill="#c9784f"/><circle cx="98" cy="172" r="7" fill="${ink}"/></g>`;
const drum = '<path d="M64 164h72v36H64z" fill="#e23a63"/><path d="M64 166l18 32 18-32 18 32 18-32" fill="none" stroke="#fff" stroke-width="4"/><ellipse cx="100" cy="164" rx="36" ry="9" fill="#fff6e9"/>';
const shaker = `<circle cx="142" cy="150" r="17" fill="none" stroke="#e23a63" stroke-width="8"/><circle cx="142" cy="133" r="4" fill="#fff"/><circle cx="159" cy="150" r="4" fill="#fff"/><circle cx="142" cy="167" r="4" fill="#fff"/>`;

const bg = (c) => `<path d="M0 0h200v200H0z" fill="${c}"/>`;
const repeat = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
const cloud = (x, y, cls) => `<path class="${cls}" d="M${x} ${y}q0-14 16-14 6-14 22-10 14-4 18 12 14 0 14 12z" fill="#fff"/>`;

const covers = {
  dreamy: ['Dreamy', bg('#b79af5') + '<circle cx="152" cy="42" r="22" fill="#ffe27a"/>' + cloud(8, 60, 'drift') + cloud(116, 88, 'drift slow') + animal('bunny', '#fff6e9', mic)],
  rainy: ['Rainy day', bg('#4d7fc4') + repeat(14, (i) => `<path class="rain" style="animation-delay:-${(i * 0.37) % 1.2}s" d="M${8 + i * 14} ${(i * 53) % 150}v16" stroke="#bfe3ff" stroke-width="4" stroke-linecap="round"/>`) + animal('bear', '#c9956b', piano)],
  party: ['Party', bg('#e23a7a') + '<g class="turn" >' + repeat(8, (i) => `<path d="M100 100L60-90h80z" fill="#ff8fbd" opacity=".55" transform="rotate(${i * 45} 100 100)"/>`) + '</g>' + repeat(9, (i) => `<rect class="blink" style="animation-delay:-${i * 0.3}s" x="${(i * 47) % 188}" y="${(i * 31) % 80}" width="10" height="10" rx="2" fill="${['#ffd23f', '#8fd6ff', '#a8ecc4'][i % 3]}"/>`) + animal('cat', '#7b5ea8', phones)],
  sunny: ['Sunny', bg('#8fd6ff') + '<g class="turn sun">' + repeat(12, (i) => `<path d="M150 6l5 12h-10z" fill="#ffd23f" transform="rotate(${i * 30} 150 44)"/>`) + '<circle cx="150" cy="44" r="20" fill="#ffd23f"/></g><path d="M0 160q60-44 120-10t80-10v60H0z" fill="#58c78a"/>' + animal('frog', '#a8e063', guitar)],
  brave: ['Brave', bg('#ff9a4d') + '<path d="M-10 170L50 60l40 60 40-80 90 130z" fill="#a83e6c"/><path d="M50 60l-14 26 14-6 14 4zM130 40l-14 28 14-6 16 6z" fill="#fff"/>' + repeat(5, (i) => `<circle class="blink" style="animation-delay:-${i * 0.5}s" cx="${20 + i * 40}" cy="${18 + (i % 2) * 14}" r="4" fill="#fff6d6"/>`) + animal('fox', '#ffb35c', drum)],
  goofy: ['Goofy', bg('#a8ecc4') + repeat(9, (i) => `<circle class="float" style="animation-delay:-${i * 0.6}s" cx="${16 + (i * 41) % 180}" cy="${20 + (i * 67) % 160}" r="${8 + (i % 3) * 5}" fill="${['#ff8fbd', '#ffe27a', '#8fd6ff'][i % 3]}"/>`) + animal('duck', '#ffd23f', shaker)],
};

export const coverNames = Object.fromEntries(Object.entries(covers).map(([k, v]) => [k, v[0]]));
export const cover = (name) => `<svg class="cover" viewBox="0 0 200 200" aria-hidden="true">${(covers[name] ?? covers.dreamy)[1]}</svg>`;
