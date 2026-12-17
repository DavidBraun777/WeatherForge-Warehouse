// Decorative illustration. Coastlines are hand-sketched in longitude/latitude,
// independent of the measured county boundaries and report coordinates.
function initOrbit() {
  const canvas = document.getElementById('world');
  const control = document.getElementById('motion');
  const ctx = canvas.getContext('2d');
  if (!ctx) { control.hidden = true; return; }

  const pi = Math.PI, tau = 2 * pi, rad = pi / 180;
  const {sin, cos, sqrt} = Math;
  const radius = 89, tilt = 28 * rad;
  const W = 1440, H = W / 2;
  const surface = document.createElement('canvas');
  surface.width = W;
  surface.height = H;
  const ink = surface.getContext('2d');
  ink.setTransform(W / 360, 0, 0, -H / 180, W / 2, H / 2);
  ink.fillStyle = '#fff';
  function land(...pairs) {
    ink.beginPath();
    for (let i = 0; i < pairs.length; i += 2) ink.lineTo(pairs[i], pairs[i + 1]);
    ink.closePath();
    ink.fill();
  }
  // North America, Greenland, Arctic islands and the Caribbean
  land(-168,66,-162,66,-165,70,-155,72,-140,69,-132,70,-126,68,-117,69,-112,68,-108,69,-106,73,
       -95,73,-94,67,-88,70,-82,67,-87,64,-93,62,-95,59,-92,57,-86,55,-82,55,-80,51,-78,54,-79,57,
       -75,62,-71,63,-67,59,-64,61,-58,54,-56,52,-64,50,-68,49,-70,47,-64,49,-65,47,-60,46,-65,44,
       -67,45,-71,42,-70,41,-74,40,-76,36,-75,35,-81,31,-80,26,-81,25,-83,27,-83,29,-86,30,-90,29,
       -94,30,-97,27,-98,23,-96,19,-92,18,-90,21,-87,22,-88,16,-84,15,-83,11,-81,9,-78,9,-77,7,
       -80,8,-83,8,-88,13,-93,15,-97,16,-101,17,-105,20,-106,23,-110,27,-112,31,-114,32,-112,26,
       -110,23,-112,24,-116,29,-117,33,-121,35,-124,40,-124,48,-123,49,-127,51,-133,55,-137,58,
       -142,60,-149,60,-154,58,-164,55,-158,58,-163,59,-166,62,-162,64);
  land(-73,78,-60,81,-35,84,-15,81,-21,77,-19,73,-23,70,-22,68,-38,65,-44,60,-48,61,-54,68,-50,70,-58,74,-68,76);
  land(-91,72,-84,74,-75,73,-66,68,-64,62,-72,64,-79,67,-76,70);
  land(-120,72,-117,77,-108,77,-101,73,-109,70);
  land(-94,76,-87,82,-70,83,-65,80,-79,75);
  land(-59,48,-56,51,-53,48,-54,46);
  land(-85,22,-83,23,-78,22,-74,20,-80,21);
  land(-74,20,-68,19,-72,18);
  // South America
  land(-81,8,-77,9,-74,11,-70,12,-65,10,-61,10,-58,7,-54,5,-51,3,-50,0,-46,-1,-42,-3,-36,-5,-35,-9,
       -39,-15,-40,-20,-44,-23,-48,-24,-49,-29,-54,-34,-58,-35,-57,-38,-63,-41,-67,-46,-65,-48,
       -68,-52,-65,-55,-72,-54,-75,-48,-74,-40,-71,-32,-70,-23,-72,-17,-76,-14,-80,-6,-81,-3,-79,1,-77,5);
  // Northern Europe, Asia and the Middle East
  land(-10,36,-9,43,-2,43,-5,48,2,50,8,54,11,57,14,54,21,56,24,60,18,65,16,59,8,57,5,62,15,68,
       26,71,39,68,36,65,46,67,53,69,64,68,70,73,75,70,92,77,105,76,111,73,123,74,132,71,142,73,
       158,69,167,70,180,66,178,63,163,61,161,55,156,51,156,58,145,59,139,54,141,50,136,44,
       129,41,129,36,126,34,124,39,119,39,122,35,121,29,116,24,108,21,106,17,109,11,105,9,103,13,
       100,13,103,2,99,7,97,16,92,22,88,22,81,16,78,8,75,11,72,21,69,23,66,25,60,25,56,27,50,30,
       55,23,58,24,60,21,56,17,48,14,43,13,39,21,34,28,36,35,31,36,26,39,21,37,17,42,13,44,16,39,
       15,37,10,43,4,43,2,41,-1,37);
  land(-6,50,-4,54,-6,58,-3,59,2,52,0,51);
  land(-11,52,-8,55,-6,54,-6,52);
  land(-24,66,-15,66,-14,64,-22,63);
  land(130,32,133,34,139,36,142,41,145,43,143,45,139,40,137,37,131,35);
  // Africa, Oceania and Antarctica
  land(-17,15,-16,22,-10,29,-5,35,3,37,11,37,11,34,17,31,22,33,30,31,33,29,36,22,42,13,45,11,
       51,12,49,7,43,1,40,-3,39,-11,41,-15,36,-19,35,-25,31,-29,27,-33,19,-35,16,-30,13,-22,
       12,-16,13,-9,9,-4,9,3,5,5,-1,5,-7,4,-12,7,-14,12);
  land(49,-12,50,-17,47,-25,44,-24,44,-17);
  land(113,-23,116,-20,123,-16,128,-14,131,-11,137,-12,137,-16,141,-17,143,-10,147,-18,153,-26,
       152,-32,147,-38,140,-36,134,-32,127,-32,117,-35,114,-31);
  land(145,-40,149,-42,146,-44);
  land(95,6,100,4,106,-6,104,-6,100,-2);
  land(105,-6,115,-8,113,-9,107,-8);
  land(109,1,116,7,119,5,117,-3,111,-3);
  land(120,18,123,17,125,6,123,8);
  land(131,0,138,-2,144,-3,151,-8,148,-10,142,-7,138,-8);
  land(173,-34,178,-39,175,-41,167,-47,166,-45,174,-40);
  land(-180,-82,-148,-76,-88,-72,-59,-63,-65,-71,-35,-79,0,-71,48,-68,86,-70,142,-68,166,-76,180,-82,180,-90,-180,-90);
  ink.globalCompositeOperation = 'destination-out';
  land(-92,47,-88,49,-84,47,-87,46);
  land(-88,46,-86,46,-86,42,-87,42);
  land(-84,46,-82,46,-81,44,-83,43);
  land(-83,42,-78,43,-80,42,-83,41);
  land(-79,44,-76,44,-78,43);
  land(28,42,33,45,40,44,40,42,35,41);
  land(47,45,51,47,52,37,49,37);
  const mask = ink.getImageData(0, 0, W, H).data;
  // Cache the inverse orthographic projection. Rotating the globe only
  // changes the texture's longitude offset, never the projection itself.
  const size = radius * 4;
  surface.width = surface.height = size;
  const texture = ink.createImageData(size, size);
  const lookup = new Int32Array(size * size).fill(-1);
  for (let i = 0; i < lookup.length; ++i) {
    const x = (i % size + 0.5) * 2 / size - 1;
    const y = 1 - (Math.floor(i / size) + 0.5) * 2 / size;
    if (x*x + y*y > 1) continue;
    const z = sqrt(1 - x*x - y*y);
    const lon = Math.atan2(x, z*cos(tilt) - y*sin(tilt));
    const lat = Math.asin(y*cos(tilt) + z*sin(tilt));
    lookup[i] = Math.floor((.5 - lat/pi) * H) * W + Math.floor((.5 + lon/tau) * W) % W;
    texture.data.set([95, 213, 191, 0], i * 4);
  }
  function rotate(offset) {
    const delta = Math.floor(offset), t = offset - delta;
    for (let i = 0; i < lookup.length; i++) {
      const loc = lookup[i];
      if (loc === -1) continue;
      const a = loc % W, b = (a + delta + W) % W, start = loc - a;
      const left = mask[4 * (start + b) + 3];
      const right = mask[4 * (start + (b+1) % W) + 3];
      texture.data[i*4+3] = left + (right - left) * t;
    }
    ink.putImageData(texture, 0, 0);
    ctx.drawImage(surface, -radius, -radius, radius * 2, radius * 2);
  }
  function arc(x, y, r, color, fill = false, width = 1) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, tau);
    if (fill) { ctx.fillStyle = color; ctx.fill(); }
    else { ctx.lineWidth = width; ctx.strokeStyle = color; ctx.stroke(); }
  }
  function projection(lon, lat) {
    const d = cos(lat) * cos(lon);
    return [radius*cos(lat)*sin(lon), radius*(d*sin(tilt)-sin(lat)*cos(tilt)),
            sin(tilt)*sin(lat) + cos(tilt)*d];
  }
  function earth(time) {
    const center = (-102 + time * 3.2) % 360;
    arc(0, 0, radius+7, '#7dded82a', false, .7);
    const glow = ctx.createRadialGradient(0, 0, radius-3, 0, 0, radius+26);
    glow.addColorStop(0, '#66f1e688'); glow.addColorStop(1, '#309eb100');
    arc(0, 0, radius+26, glow, true);
    arc(0, 0, radius, '#145770', true);
    ctx.save();
    ctx.clip();
    rotate(center * W / 360);
    ctx.beginPath();
    function line(lon, lat, dx, dy, steps) {
      let visible = false;
      for (let i = 0; i <= steps; i++) {
        const [x,y,z] = projection((lon + dx*i)*rad, (lat + dy*i)*rad);
        if (z >= 0) { if (visible) ctx.lineTo(x,y); else ctx.moveTo(x,y); }
        visible = z >= 0;
      }
    }
    for (let lon = 0; lon < 360; lon += 20) line(lon-center, -90, 0, 5, 36);
    for (let lat = -80; lat <= 80; lat += 20) line(-180, lat, 5, 0, 72);
    ctx.strokeStyle = '#d4fff84f'; ctx.lineWidth = .55; ctx.stroke();
    const shade = ctx.createRadialGradient(-45, -57, 3, -20, -30, 127);
    shade.addColorStop(0, '#c8fff92f'); shade.addColorStop(.36, '#22577200');
    shade.addColorStop(.73, '#081f3c81'); shade.addColorStop(1, '#021629ef');
    arc(0, 0, radius, shade, true);
    const edge = ctx.createRadialGradient(0, 0, radius * .84, 0, 0, radius);
    edge.addColorStop(0, '#89f7ff00'); edge.addColorStop(.85, '#89f7ff20'); edge.addColorStop(1, '#95ebff7a');
    arc(0, 0, radius, edge, true);
    const [x,y,z] = projection((-92.5-center)*rad,47.5*rad);
    if (z > 0) {
      ctx.globalAlpha = Math.min(z * 7, 1);
      arc(x, y, 5, '#5a3820', true);
      arc(x, y, 3.8, '#ffad47', true);
      arc(x, y, 2, '#fff8d6', true);
      arc(x, y, 8, '#fff5ce', false, .9);
      const phase = (time / 3 + .25) % 1;
      ctx.globalAlpha *= 1 - phase;
      arc(x, y, 9 + phase * 20, '#fff5ce', false, 1.25);
    }
    ctx.restore();
    arc(0, 0, radius, '#bcf6f6ac', false, 1);
  }
  function satellite(angle) {
    ctx.save();
    ctx.translate(186*cos(angle), 43*sin(angle));
    const k = 1 + .14*sin(angle);
    ctx.scale(k, k);
    ctx.rotate(-.16 + .28 * sin(angle));
    ctx.fillStyle='#f3ce86'; ctx.fillRect(-14,-1,28,2);
    for (const dir of [-1, 1]) {
      ctx.save(); ctx.scale(dir,1);
      ctx.fillStyle = '#143d6f'; ctx.fillRect(12,-7,21,14);
      ctx.strokeStyle = '#94c7fc'; ctx.lineWidth = .7;
      ctx.strokeRect(12,-7,21,14);
      ctx.fillStyle = '#4a94c9';
      for(let i=0;i<4;i++) for (const y of [-6, .6]) {
        ctx.fillRect(13+i*5, y, 4, 5.5);
      }
      ctx.restore();
    }
    ctx.fillStyle = '#f4ae47'; ctx.fillRect(-8,-9,16,17);
    ctx.fillStyle = '#fff0c1'; ctx.fillRect(-8,-9,16,4);
    ctx.fillStyle = '#bb722e'; ctx.fillRect(4,-5,4,13);
    ctx.fillStyle = '#e4f6ff'; ctx.fillRect(-5,8,10,4);
    ctx.beginPath(); ctx.arc(0,10,9,0,pi);
    ctx.fillStyle = '#c7e5ee'; ctx.fill();
    ctx.fillStyle = '#fcffed'; ctx.fillRect(-1,14,2,7);
    arc(0,21,1.6,'#ffc475',true);
    ctx.restore();
  }
  function draw(time) {
    const factor = canvas.width / 470;
    ctx.setTransform(factor, 0, 0, factor, canvas.width/2, canvas.height/2);
    ctx.clearRect(-235,-110,470,220);
    for (let i = 1; i <= 59; ++i) {
      const x = 220*sin(i*162.1), y = 104*sin(i*71.7);
      arc(x,y,i%4 ? .56 : 1, i%4 ? '#bdecff66' : '#9ddde6a6', true);
      if (i % 14 === 0) {
        ctx.fillStyle = '#b0fff3a1';
        ctx.fillRect(x-3,y-.45,6,.9); ctx.fillRect(x-.45,y-3,.9,6);
      }
    }
    const angle = (.27 + time*tau/35) % tau;
    for (const front of [false, true]) {
      ctx.save();
      ctx.rotate(-.34);
      ctx.beginPath();
      ctx.ellipse(0, 0, 186, 43, 0, front ? 0 : pi, front ? pi : tau);
      ctx.lineWidth = front ? 1.2 : .9;
      ctx.strokeStyle = front ? '#ffe2a8ce' : '#b6ebe48c';
      ctx.setLineDash(front ? [] : [3,4]);
      ctx.stroke();
      ctx.setLineDash([]);
      if ((angle < pi) === front) satellite(angle);
      ctx.restore();
      if (!front) earth(time);
    }
  }
  const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
  let playing = !preference.matches, visible = false;
  let request = 0, last = null, time = 0;
  function frame(now) {
    if (last === null) last = now;
    if (now - last >= 1000/30 - .5) {
      time += Math.min((now - last) / 1000, .1);
      draw(time);
      last = now;
    }
    request = requestAnimationFrame(frame);
  }
  function sync() {
    cancelAnimationFrame(request);
    last = null;
    const label = playing ? 'Pause motion' : 'Play motion';
    control.textContent = label;
    control.setAttribute('aria-label', label);
    if (visible && playing && !document.hidden) request = requestAnimationFrame(frame);
  }
  function resize() {
    const width = canvas.getBoundingClientRect().width;
    if (!width) return;
    const unit = Math.ceil(Math.min(2, window.devicePixelRatio || 1) * width / 47);
    canvas.width = unit * 47;
    canvas.height = unit * 22;
    draw(time);
  }
  control.onclick = () => { playing = !playing; sync(); };
  preference.addEventListener('change', () => { playing = !preference.matches; sync(); });
  document.addEventListener('visibilitychange', sync);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; sync(); }).observe(canvas);
  new ResizeObserver(resize).observe(canvas);
  resize();
  sync();
}
