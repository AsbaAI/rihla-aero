const paths = {
  access: "M12 2a2 2 0 1 0 0 4 2 2 0 1 0 0-4M3 7l9 2 9-2m-9 2v6m0 0-5 7m5-7 5 7",
  headset: "M3 13v-2a9 9 0 0 1 18 0v5q0 6-9 5M3 12h4v6H5q-2 0-2-2zM21 12h-4v6h3",
  scan: "M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M7 10h10v5H7z",
  go: "M4 12h16m-6-6 6 6-6 6",
  back: "M20 12H4m6-6-6 6 6 6",
  flight: "M2 19h20M1 9l4 6 15-6q4-3 0-4l-7 3-7-4-2 1 5 5-4 2z",
  map: "M2 5l7-2 6 2 7-2v16l-7 2-6-2-7 2zM9 3v16m6-14v16",
  cup: "M3 8h14v5q0 6-7 6t-7-6zM17 9h2a3 3 0 0 1-2 6M7 3v2m5-2v2",
  link: "M8 13l7-7a4 4 0 1 1 5 6l-3 3M16 11l-7 7a4 4 0 1 1-5-6l3-3",
  mic: "M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0m-7 7v4",
  sound: "M3 9h4l5-5v16l-5-5H3zM16 9q3 3 0 6m3-9q6 6 0 12",
  close: "M5 5l14 14M5 19 19 5",
  play: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M10 8l6 4-6 4z",
  alert: "M12 3 2 20h20zM12 10v3m0 3v.1",
  sport:
    "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 8l4 3-1 4H9l-1-4zM12 8V3m4 8 4-2m-5 6 3 4m-9-4-3 4m2-8L4 9",
};
export function icon(el, name) {
  el.dataset.i = name;
  const ns = "http://www.w3.org/2000/svg",
    svg = document.createElementNS(ns, "svg");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", paths[name]);
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.append(p);
  el.append(svg);
  return el;
}
