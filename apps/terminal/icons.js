const paths = {
  restrooms: "M5 6a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM2 15V9h6v6M5 13v9M12 3v18M19 6a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM19 8l-3.5 9h7L19 8Zm0 9v5",
  train: "M5 6q0-3 3-3h8q3 0 3 3v9q0 3-3 3H8q-3 0-3-3ZM5 11h14M12 3v8M8 14.5h.2m7.6 0h.2M9 18l-3 4m9-4 3 4",
  prayer: "M5 21h16v-8H5zM8 13c-2-4 4-5 5-8 1 3 7 4 5 8M11 21v-3a2 2 0 0 1 4 0v3M5 13V6H2v15h3M2 6l1.5-4L5 6",
  elevator: "M3 9h18v13H3zM12 9v13M8 6V1L5 4m3-3 3 3m5-3v5l-3-3m3 3 3-3",
  deaf: "M4 10a8 8 0 0 1 13.7-5.6M20 9c0 3-1.6 4.7-3.8 6.3-1.6 1.2-1.5 2-1.9 3.4a4.1 4.1 0 0 1-7.7.5M8 10a4 4 0 0 1 6.5-3.1M3 21 21 3",
  micOff: "M9 5a3 3 0 0 1 6 0v5M9 9v2a3 3 0 0 0 4 2.8M5 11a7 7 0 0 0 11.6 5.3M19 11l-.2 1.6M12 18v4m-4 0h8M2 2l20 20",
  thumbUp: "M3 10h4v11H3zM7 11c4-3 5-6 5-9 4 0 4 4 3 7h4a2 2 0 0 1 2 2.5l-1.8 7A3 3 0 0 1 16 21H7",
  thumbDown: "M3 14h4V3H3zM7 13c4 3 5 6 5 9 4 0 4-4 3-7h4a2 2 0 0 0 2-2.5l-1.8-7A3 3 0 0 0 16 3H7",
  palm: "M6 13V5a1.8 1.8 0 0 1 3.6 0v5-7a1.8 1.8 0 0 1 3.6 0v7-5a1.8 1.8 0 0 1 3.6 0v6-3a1.8 1.8 0 0 1 3.6 0v7a7 7 0 0 1-7 7h-1c-4 0-5-2-7-5L2 12c-1-2 1-3 4 1Z",
  two: "M9 12 6 4c-.5-2 2-3 3-1l4 8 2-8c.5-2 3.6-2 3.3.8L17 11c4-1 4 3 3 6-1 3-3 5-7.5 5S5 19 5 15c0-2 1-4 4-3l4 1c2 1 1 4-2 3l-2-.5M17 11l-1 4",
  fist: "M5 13V8a2 2 0 0 1 4 0v3-5a2 2 0 0 1 4 0v5-4a2 2 0 0 1 4 0v5-3a2 2 0 0 1 4 0v6a7 7 0 0 1-7 7h-3a8 8 0 0 1-8-8q0-2 2-2h6a2 2 0 0 1 0 4H8",
  finger: "M8 13V4a2 2 0 0 1 4 0v7a2 2 0 0 1 4 0v1a2 2 0 0 1 4 1v3q-1 6-7 6-4 0-6-3l-4-6q-1-4 5 0Z",
  auto: "M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3M9 9v1m6-1v1m-6 4q3 4 6 0",
  camera: "M3 7h4l2-3h6l2 3h4v13H3zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  clock: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l3 2",
  more: "M5 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0M13 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0M21 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0",
  full: "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
  pin: "M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13M12 6a3 3 0 1 0 .01 6A3 3 0 0 0 12 6",
  keyboard:
    "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M9 15h6",
  direction: "M12 21V3m-8 8 8-8 8 8",
  muted: "M3 9h4l5-5v16l-5-5H3zM16 9l6 6m0-6-6 6",
  access: "M12 2a2 2 0 1 0 0 4 2 2 0 1 0 0-4M3 7l9 2 9-2m-9 2v6m0 0-5 7m5-7 5 7",
  headset: "M3 13v-2a9 9 0 0 1 18 0v5q0 6-9 5M3 12h4v6H5q-2 0-2-2zM21 12h-4v6h3",
  scan: "M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M7 8v8M10 8v8M14 8v8M17 8v8M2 12h20",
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
