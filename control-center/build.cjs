// Génère un fichier autonome. Aucun serveur ou paquet supplémentaire.
const fs = require("node:fs");
const path = require("node:path");
const read = (file, encoding = "utf8") => fs.readFileSync(path.join(__dirname, file), encoding);
const font = read("../apps/terminal/fonts/manrope.woff2", "base64");
const license = read("../apps/terminal/fonts/manrope.LICENSE");
const css = read("style.css").replace(
  /url\([^)]+manrope\.woff2[^)]*\)/,
  "url(data:font/woff2;base64," + font + ")",
);
let html = read("index.html").replace(
  /<link rel="stylesheet" href="style.css"\s*\/?>/,
  () => "<style>" + css + "</style>",
);
for (const name of ["fleet.js", "panel.js"])
  html = html.replace(
    '<script src="' + name + '"></script>',
    () => "<script>" + read(name) + "</script>",
  );
if (/<script src=|<link rel="stylesheet"|url\([^)]*\.woff2/.test(html))
  throw Error("Ressource externe inattendue");
const dest = path.resolve(__dirname, "dist");
fs.mkdirSync(dest, { recursive: true });
fs.writeFileSync(path.join(dest, "Control-Center.html"), html + "\n<!--\n" + license + "\n-->");
