const view = document.createElement("canvas");
view.width = 960;
view.height = 540;
const ctxOut = view.getContext("2d", {alpha: false});
const raw = document.createElement("canvas");
const W = 1152, H = 648;
const dark = "#10382e", amber = "#ffce69", white = "#fcf9f3", mint = "#9cecd2";
ctxOut.scale(view.width / W, view.height / H);

function text(x, y, label, size, color = white, align = "left") {
    ctxOut.textAlign = align;
    ctxOut.fillStyle = color;
    ctxOut.font = "bold " + size + "px Arial, sans-serif";
    ctxOut.fillText(label, x, y);
}

function fill(x, y, w, h, color, radius = 0) {
    ctxOut.beginPath();
    ctxOut.roundRect(x, y, w, h, radius);
    ctxOut.fillStyle = color;
    ctxOut.fill();
}

function line(points, color, width) {
    ctxOut.beginPath();
    for (const [x, y] of points) ctxOut.lineTo(x, y);
    ctxOut.lineCap = "round";
    ctxOut.lineJoin = "round";
    ctxOut.lineWidth = width;
    ctxOut.strokeStyle = color;
    ctxOut.stroke();
}

function direction(x, y, turn) {
    ctxOut.save();
    ctxOut.translate(x, y);
    if (turn === "ok") line([[-14,1],[-4,10],[14,-10]], dark, 6);
    else {
        if (turn === "left") ctxOut.scale(-1, 1);
        if (turn === "straight") ctxOut.rotate(-Math.PI / 2);
        line([[-15,0],[14,0]], dark, 5.5);
        line([[3,-12],[15,0],[3,12]], dark, 5.5);
    }
    ctxOut.restore();
}

function nodeLabel(id) {
    return namesById[id]?.[0] || "Porte " + id.slice(5);
}

let data, scenes, zone, timing;
function setRoute(route) {
    data = route;
    zone = route.destination === "node.checkin";
    namesById["node.checkin"][0] = zone ? "Zone 1" : "Formalités";
    scenes = route.legs.map(leg => renderLeg(raw, leg, 0, false, false));
    timing = routeTimeline(route.legs, route.fps);
    return timing.total;
}

function paint(i) {
    let step = 0, k = i;
    while (k >= timing.durations[step]) k -= timing.durations[step++];
    const n = data.legs.length;
    const last = step === n - 1;
    const leg = data.legs[step];
    const d = timing.durations[step];
    const arrival = last && k >= d - timing.arrival;
    const camera = cameraAt(data.legs, timing, step, k);
    scenes[step](camera);

    fill(0, 0, W, H, dark);
    ctxOut.drawImage(raw, 0, 50, W, 504);
    text(25, 34, "NourIA", 23, mint);
    fill(122, 14, 2, 23, "#6b9998");
    text(146, 34, data.kiosk, 23);
    line([[206,25],[235,25]], mint, 2.5);
    line([[228,18],[235,25],[228,32]], mint, 2.5);
    text(255, 34, zone ? "Zone 1  ·  Formalités" : nodeLabel(data.destination), 23);
    text(W - 23, 32, "SIMULATION", 18, mint, "right");

    fill(0, 553, W, 95, dark);
    fill(23, 568, 56, 56, arrival ? mint : amber, 15);
    direction(51, 596, arrival ? "ok" : camera > .50 ? "straight" : leg.turn);
    text(98, 608, leg.to === "node.checkin" ? "Zone 1  ·  Formalités" : nodeLabel(leg.to), 34);
    text(W - 26, 606, (step + 1) + " / " + n, 26, mint, "right");
    const gap = 5, len = (W - gap * (n - 1)) / n;
    for (let j = 0; j < n; j++) {
        const x = j * (len + gap);
        fill(x, H - 8, len, 8, "#3a6968");
        if (j <= step) fill(x, H - 8, j < step ? len : len * (k + 1) / d, 8, amber);
    }
    return view.toDataURL("image/jpeg", .93);
}
