// Poses originales de RIHLA Live. La voix, le capteur et la session restent
// ceux de la borne. Le portrait n’est affiché que dans la scène d’accueil.
export function welcomePortrait(stage) {
  const holder = stage.querySelector(".portrait");
  const main = holder.querySelector("img");
  const photos = new Map([["01", main]]);
  let current = "01", wanted = "01";
  function display(number) {
    wanted = number;
    const next = photos.get(number);
    if (!main.complete || !main.naturalWidth || !next?.complete) return;
    if (!next.naturalWidth) return display("01");
    stage.dataset.portrait = "ready";
    if (current === number) return;
    photos.get(current).classList.remove("front");
    next.classList.add("front");
    current = number;
    holder.dataset.pose = number;
  }
  function prepare() {
    if (!main.naturalWidth) {
      stage.dataset.portrait = "unavailable";
      return;
    }
    display("01");
    for (const number of ["02", "03", "04", "11"]) {
      const picture = new Image();
      picture.alt = "";
      picture.decoding = "async";
      picture.onload = () => { if (number === wanted) display(number); };
      picture.onerror = () => { if (number === wanted) display("01"); };
      photos.set(number, picture);
      holder.append(picture);
      picture.src = "/portrait/" + number + ".webp";
    }
    update();
  }
  function update() {
    const { approach, pose } = stage.dataset;
    if (pose === "listen" || pose === "think") return display("11");
    if (pose === "wave") return display(approach === "far" ? "03" : "02");
    if (pose === "heart") return display("02");
    if (stage.classList.contains("speaking")) return display("04");
    display(approach === "middle" || approach === "near" ? "04" : "01");
  }
  if (main.complete) prepare();
  else main.onload = main.onerror = prepare;
  return update;
}
