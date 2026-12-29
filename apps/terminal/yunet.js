// Inférence spécialisée pour le graphe fixe YuNet 2023mar (MIT).
// Entrée carrée BGR, coordonnées en pixels. Aucune image ne quitte le Worker.
export const SIDE = 224;
const sigmoid = x => 1 / (1 + Math.exp(-x));

export function detector(weights) {
  let offset = 0;
  function take(n) {
    const start = offset;
    offset += n;
    return weights.subarray(start, offset);
  }
  // Format plan par plan (CHW), somme en précision double.
  function conv(inputs, outputs, kernel, stride = 1) {
    const depthwise = kernel === 3 && stride === 1;
    const w = take(outputs * (depthwise ? 1 : inputs) * kernel * kernel);
    const bias = take(outputs);
    return ({data, size}) => {
      const n = size / stride, area = n * n;
      const out = new Float32Array(outputs * area);
      for (let c = 0; c < outputs; c++) {
        const base = c * area;
        out.fill(bias[c], base, base + area);
        if (kernel === 1) {
          for (let k = 0; k < inputs; k++) {
            const gain = w[c * inputs + k], src = k * area;
            for (let i = 0; i < area; i++) out[base+i] += gain * data[src+i];
          }
          continue;
        }
        // Noyau 3x3, remplissage nul. Seule la toute première couche
        // mélange les canaux et sous-échantillonne simultanément.
        for (let k = 0; k < (depthwise ? 1 : inputs); k++) {
          const plane = (depthwise ? c : k) * size * size;
          let index = (depthwise ? c : c * inputs + k) * 9;
          for (let dy = -1; dy <= 1; dy++) {
            for (let dx = -1; dx <= 1; dx++) {
              const gain = w[index++], right = n - Number(dx === 1 && stride === 1);
              for (let y = Number(dy === -1); y * stride + dy < size && y < n; y++) {
                const src = plane + (y * stride + dy) * size + dx, dest = base + y * n;
                for (let x = Number(dx === -1); x < right; x++)
                  out[dest+x] += gain * data[src + x * stride];
              }
            }
          }
        }
      }
      return { data: out, size: n };
    };
  }
  function block(from, to, activate = true) {
    const project = conv(from, to, 1), spatial = conv(to, to, 3);
    return x => {
      const output = spatial(project(x));
      return activate ? relu(output) : output;
    };
  }
  const first = conv(3, 16, 3, 2), stem = block(16, 16);
  const a = block(16, 16), b = block(16, 32), c = block(32, 32), d = block(32, 64);
  const stages = Array.from({length: 9}, () => block(64, 64));
  const [cls, bbox, obj, kps] = [1, 4, 1, 10].map(count =>
    Array.from({length: 3}, () => block(64, count, false)));
  if (offset !== weights.length) throw Error("YUNET_WEIGHTS");

  return rgba => {
    const area = SIDE * SIDE, data = new Float32Array(3 * area);
    for (let i = 0; i < area; i++) {
      data[i] = rgba[4*i+2];
      data[i+area] = rgba[4*i+1];
      data[i+area*2] = rgba[4*i];
    }
    const root = pool(stem(relu(first({data, size:SIDE}))));
    let feature = d(c(b(a(root))));
    const levels = [];
    for (let i = 0; i < 6; i += 2) {
      feature = stages[i+1](stages[i](pool(feature)));
      levels.push(feature);
    }
    for (let i = 2; i >= 0; i--) {
      if (i < 2) merge(levels[i], levels[i+1]);
      levels[i] = stages[8-i](levels[i]);
    }
    const boxes = [];
    levels.forEach((f, level) => {
      const n = f.size, a = n*n, step = SIDE / n;
      const scores = cls[level](f).data, quality = obj[level](f).data;
      const box = bbox[level](f).data, points = kps[level](f).data;
      for (let j = 0; j < a; j++) {
        const score = Math.sqrt(sigmoid(scores[j]) * sigmoid(quality[j]));
        if (!(score >= .80)) continue;
        const x = j % n, y = Math.floor(j/n);
        const w = Math.exp(box[2*a+j])*step, h = Math.exp(box[3*a+j])*step;
        const face = [(x+box[j])*step-w/2, (y+box[a+j])*step-h/2, w, h];
        for (let k = 0; k < 10; k++) face.push(((k%2 ? y : x) + points[k*a+j])*step);
        boxes.push([...face, score]);
      }
    });
    const kept = [];
    for (const box of boxes.sort((a,b) => b[14]-a[14])) {
      if (kept.every(face => overlap(box,face) <= .3)) kept.push(box);
    }
    return kept;
  };
}

function relu(layer) {
  const values = layer.data;
  for (let i = 0; i < values.length; i++) values[i] = Math.max(0,values[i]);
  return layer;
}
function pool({data, size}) {
  const out = new Float32Array(data.length / 4);
  for (let start = 0, dest = 0; start < data.length; start += 2*size) {
    for (let i = start; i < start+size; i += 2)
      out[dest++] = Math.max(data[i], data[i+1], data[i+size], data[i+size+1]);
  }
  return {data: out, size: size/2};
}
function merge(large, small) {
  const {size, data} = small, width = size*2;
  for (let start = 0; start < data.length; start += size) {
    for (let x = 0; x < size; x++) {
      const v = data[start+x], i = 4*start+2*x;
      large.data[i] += v;
      large.data[i+1] += v;
      large.data[i+width] += v;
      large.data[i+width+1] += v;
    }
  }
}
function overlap([x,y,w,h],[l,t,u,v]) {
  const area = Math.max(0, Math.min(x+w,l+u) - Math.max(x,l)) * Math.max(0, Math.min(y+h,t+v) - Math.max(y,t));
  return area / (w*h+u*v-area);
}
