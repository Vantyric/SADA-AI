const strokes = {
  expand:'<path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/>',
  chart:'<path d="M3 3v18h18M8 16v-4m5 4V6m5 10V9"/>',
  bell:'<path d="M10 21h4M4 17h16l-2-4V9a6 6 0 0 0-12 0v4Z"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  home:'<path d="m2 11 10-9 10 9M5 9v12h5v-7h4v7h5V9"/>',
  mic:'<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-3 0h6"/>',
  sound:'<path d="M3 10v4m4.5-8v12M12 2v20m4.5-16v12m4.5-8v4"/>',
  chat:'<path d="M17 10V7a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v10l4-3h2"/><path d="M12 9h7a3 3 0 0 1 3 3v9l-4-2h-6a3 3 0 0 1-3-3v-4a3 3 0 0 1 3-3Z"/>',
  book:'<path d="M12 6C9 4 6 4 2 4v15c3-1 7-1 10 1 3-2 6-2 10-1V4c-4 0-7 0-10 2v14"/>',
  globe:'<circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4" ry="10"/><path d="M2 12h20"/>',
  hand:'<path d="M8 13V5a1.5 1.5 0 0 1 3 0v6-8a1.5 1.5 0 0 1 3 0v8-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v6a8 8 0 0 1-14 5l-4-6a1.6 1.6 0 0 1 2.6-2L8 15"/>',
  protect:'<path d="M12 2c3 2 6 3 9 3v6c0 5-3 9-9 11-6-2-9-6-9-11V5c3 0 6-1 9-3Z"/><path d="m8.5 11.5 2.5 2.5 4.5-4.5"/>',
  flask:'<path d="M8 2h8m-7 0v8L3 19q-1 3 3 3h12q4 0 3-3l-6-9V2M7 14h10"/>',
  access:'<circle cx="12" cy="4" r="2"/><path d="m3 8 9 2 9-2m-9 2v5m-5 7 5-7 5 7"/>',
  moon:'<path d="M21 14A9.5 9.5 0 0 1 10 3 9.5 9.5 0 1 0 21 14Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4"/>',
  stop:'<rect x="5" y="5" width="14" height="14" rx="3" fill="currentColor"/>',
  arrow:'<path d="M20 12H4m7 7-7-7 7-7"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="3"/><path d="M16 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2"/>',
  volume:'<path d="M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8M19 5q6 7 0 14"/>',
  edit:'<path d="M11 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-6"/><path d="m17 3-9 9-1 5 5-1 9-9c2-2-2-6-4-4Zm-2 2 4 4"/>',
  text:'<path d="M4 6h16M4 12h16M9 18h11"/>',
  trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 0v10m4-10v10"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.5"/>',
  monitor:'<rect x="2" y="3" width="20" height="15" rx="3"/><path d="M8 21h8m-4-3v3"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
  idea:'<path d="M9 17c0-2-4-4-4-8a7 7 0 1 1 14 0c0 4-4 6-4 8ZM10 21h4"/>',
  search:'<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  check:'<path d="m4 12 5 5L20 6"/>',
  plus:'<path d="M12 4v16M4 12h16"/>',
  minus:'<path d="M4 12h16"/>',
}
export const icon = (name,size=21) => `<svg aria-hidden="true" class="icon ${name}" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${strokes[name]}</svg>`

// Layered interference curves for the recorder. Decorative, not input levels.
export function wave(){
  let curves=''
  for (let k=0; k<32; k++) {
    let path=''
    const t=k/31
    for(let x=0; x<=1000; x+=4) {
      const a = (x-500)/500
      const y = 125 + (24+48*Math.sin(3.14*a)**2) *
        (0.77*Math.sin(x*0.021 + 4*t) + 0.5*Math.cos(0.035*x + 1.7 - 1.9*t))
        + (t-.5)*19*Math.cos(.014*x)
      path += (x?'L':'M')+x+' '+y.toFixed(1)
    }
    curves += `<path d="${path}" opacity="${.16+.45*t}"/>`
  }
  return `<svg viewBox="0 0 1000 250" class="ripple" fill="none" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="aurora"><stop stop-color="#7b9dff" stop-opacity=".08"/><stop offset=".2" stop-color="#76bfff"/><stop offset=".49" stop-color="#79aaff" stop-opacity=".07"/><stop offset=".8" stop-color="#68fbea"/><stop offset="1" stop-color="#5adbff" stop-opacity=".14"/></linearGradient></defs>
    <g stroke="url(#aurora)" stroke-width=".85">${curves}</g></svg>`
}
