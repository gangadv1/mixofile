// Every drawing in the app. All original, so there are no album covers to license.
const svg = (box, body, extra = 'aria-hidden="true"') => `<svg viewBox="${box}" ${extra}>${body}</svg>`;

const scene = {
  bus: '<path d="M0 0h160v120H0z" fill="#8fd6ff"/><path d="M0 92h160v28H0z" fill="#7b6a8f"/><rect x="16" y="24" width="128" height="72" rx="12" fill="#ff7043"/><path d="M26 36h32v24H26zM64 36h32v24H64zM102 36h32v24h-32z" fill="#fff6d6"/><path d="M16 70h128v8H16z" fill="#ffd23f"/><circle cx="46" cy="96" r="12" fill="#4a1d3f"/><circle cx="114" cy="96" r="12" fill="#4a1d3f"/>',
  mic: '<path d="M0 0h160v120H0z" fill="#b79af5"/><path d="M80 0l54 120H26z" fill="#fff6d6" opacity=".6"/><path d="M0 102h160v18H0z" fill="#4a1d3f"/><path d="M80 60v44" stroke="#4a1d3f" stroke-width="7"/><rect x="64" y="16" width="32" height="48" rx="16" fill="#ff5f9f"/><path d="M64 38h32" stroke="#4a1d3f" stroke-width="5"/>',
  mango: '<path d="M0 0h160v120H0z" fill="#a8ecc4"/><ellipse cx="80" cy="98" rx="58" ry="11" fill="#fff"/><path d="M80 24c36 0 46 30 36 52-8 16-24 22-40 22-26 0-40-20-34-42 4-18 18-32 38-32z" fill="#ffb020"/><path d="M102 34c18 10 20 34 8 50" fill="none" stroke="#ff7043" stroke-width="8" stroke-linecap="round"/><path d="M80 26c4-18 24-22 36-14-8 14-22 18-36 14z" fill="#2f9e68"/>',
  cake: '<path d="M0 0h160v120H0z" fill="#ffe27a"/><ellipse cx="80" cy="104" rx="62" ry="9" fill="#fff"/><path d="M34 60h92v42H34z" fill="#c9784f"/><path d="M30 56q0-12 12-12h76q12 0 12 12v10q-8 12-16 0-8 12-17 0-8 12-17 0-8 12-17 0-8 12-17 0-8 12-16 0z" fill="#ff8fbd"/><path d="M80 44V24" stroke="#fff" stroke-width="7"/><path d="M80 6q12 12 0 20-12-8 0-20z" fill="#ff7043"/>',
  book: '<path d="M0 0h160v120H0z" fill="#ff9a6b"/><path d="M80 34q-26-16-56-6v68q30-10 56 6z" fill="#fff"/><path d="M80 34q26-16 56-6v68q-30-10-56 6z" fill="#e6f4ff"/><path d="M80 34v68" stroke="#4a1d3f" stroke-width="4"/><path d="M36 46q16-4 32 4M36 62q16-4 32 4M92 50q16-8 32-4M92 66q16-8 32-4" fill="none" stroke="#1f6fd0" stroke-width="4" stroke-linecap="round"/>',
  star: '<path d="M0 0h160v120H0z" fill="#5b3a8c"/><path d="M80 14l14 30 33 4-24 23 6 33-29-16-29 16 6-33-24-23 33-4z" fill="#ffd23f" stroke="#ffd23f" stroke-width="6" stroke-linejoin="round"/><circle cx="70" cy="60" r="4" fill="#4a1d3f"/><circle cx="90" cy="60" r="4" fill="#4a1d3f"/><path d="M73 70q7 7 14 0" fill="none" stroke="#4a1d3f" stroke-width="4" stroke-linecap="round"/><circle cx="24" cy="26" r="3" fill="#fff"/><circle cx="138" cy="92" r="3" fill="#fff"/><circle cx="136" cy="22" r="4" fill="#fff"/>',
};
export const pictureNames = { bus: 'Bus', mic: 'Microphone', mango: 'Mango', cake: 'Cake', book: 'Book', star: 'Star' };
export const picture = (name) => svg('0 0 160 120', scene[name] ?? scene.star);

export const face = () => svg('0 0 220 64', '<circle cx="74" cy="22" r="7" fill="#4a1d3f"/><circle cx="146" cy="22" r="7" fill="#4a1d3f"/><path d="M92 32q18 20 36 0" fill="none" stroke="#4a1d3f" stroke-width="5" stroke-linecap="round"/><ellipse cx="50" cy="40" rx="12" ry="7" fill="#ff5f9f" opacity=".55"/><ellipse cx="170" cy="40" rx="12" ry="7" fill="#ff5f9f" opacity=".55"/>');

const reel = (x) => `<g class="reel"><circle cx="${x}" cy="180" r="36" fill="#fff6e9"/><circle cx="${x}" cy="180" r="20" fill="#4a1d3f"/><path d="M${x} 156v10M${x} 194v10M${x - 24} 180h10M${x + 14} 180h10" stroke="#4a1d3f" stroke-width="7"/></g>`;

// `label` must already be escaped.
export const cassette = (label) => svg('0 0 560 370', `
  <rect x="22" y="26" width="528" height="336" rx="24" fill="#4a1d3f" opacity=".25"/>
  <rect x="8" y="8" width="528" height="336" rx="24" fill="#e23a63"/>
  <path d="M32 8h480a24 24 0 0 1 24 24v6H8v-6A24 24 0 0 1 32 8z" fill="#f7688a"/>
  <rect x="40" y="44" width="464" height="220" rx="12" fill="#fff6e9"/>
  <path d="M40 190h464v62a12 12 0 0 1-12 12H52a12 12 0 0 1-12-12z" fill="#8fd6ff"/>
  <path d="M66 108h412" stroke="#4a1d3f" stroke-opacity=".25" stroke-width="2"/>
  <text x="68" y="98" class="tape-label">${label}</text>
  <rect x="118" y="130" width="308" height="100" rx="50" fill="#4a1d3f"/>${reel(168)}${reel(376)}
  <circle cx="246" cy="172" r="7" fill="#fff"/><circle cx="298" cy="172" r="7" fill="#fff"/><path d="M256 188q16 18 32 0" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/>
  <path d="M118 344l18-58h272l18 58z" fill="#b92449"/><g fill="#4a1d3f"><circle cx="176" cy="320" r="9"/><circle cx="368" cy="320" r="9"/><circle cx="240" cy="326" r="6"/><circle cx="304" cy="326" r="6"/></g>
  <g fill="#ffb8cd"><circle cx="28" cy="28" r="6"/><circle cx="516" cy="28" r="6"/><circle cx="28" cy="324" r="6"/><circle cx="516" cy="324" r="6"/></g>`,
  `class="cassette" role="img" aria-label="Cassette tape: ${label}"`);
