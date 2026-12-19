const paths = {
  chat:"M21 12a9 9 0 0 1-13 8l-5 1 1-5A9 9 0 1 1 21 12ZM8 11h8M8 15h5",
  memory:"M12 2 2 8l10 6 10-6-10-6ZM2 13l10 6 10-6M2 17l10 6 10-6",
  calendar:"M4 5h16v16H4ZM4 10h16M8 3v4m8-4v4M8 14h2m4 0h2m-8 3h2",
  files:"M4 4v16m5-16v16m4-15 6 15M2 20h20",
  gear:"M12 8a4 4 0 1 0 .01 0ZM9 3l1-2h4l1 3 3 1 2-1 2 4-2 2v4l2 2-2 4-3-1-2 1-1 3h-4l-1-3-3-1-2 1-2-4 2-2v-4L2 8l2-4 3 1Z",
  recent:"M3 12a9 9 0 1 0 3-7L3 8M3 3v5h5m4-1v6l4 2",
  plus:"M12 5v14M5 12h14", menu:"M3 6h18M3 12h18M3 18h18",
  sound:"M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8m3-11q7 7 0 14",
  mute:"M3 9h4l5-5v16l-5-5H3ZM16 10l5 5m0-5-5 5",
  mic:"M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8",
  clip:"M21 11 11 21A6 6 0 0 1 3 12L13 2a4 4 0 0 1 6 6L9 18a2 2 0 0 1-3-3L16 5",
  up:"M12 20V4M5 11l7-7 7 7",
  trash:"M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  good:"M7 10 12 3q3-1 2 6h6q2 0 1 4l-2 7H7ZM3 10v10",
  bad:"M7 14l5 7q3 1 2-6h6q2 0 1-4l-2-7H7ZM3 14V4",
  stop:"M6 6h12v12H6Z", close:"M6 6l12 12M6 18 18 6"
};
export function icon(name){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  const path=document.createElementNS(svg.namespaceURI,"path");
  for(const [k,v] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",
      "stroke-width":1.7,"stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":true}))
    svg.setAttribute(k,v);
  path.setAttribute("d",paths[name]); svg.append(path); return svg;
}
