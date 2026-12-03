// tools/test-logic.mjs — headless tests for track / car / ai / race.
// Run: node tools/test-logic.mjs   (plain Node, no browser, no Phaser)
import { buildTrack, trackPointAt, trackCurvatureAt, cornerSpeedLimit, nitroPads, WORLD_W, WORLD_H } from '../game/src/track.js';
import { createCar, stepCar, speedKmh, resolveContact } from '../game/src/car.js';
import { RaceState, TOTAL_LAPS } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';

let pass = 0;
let fail = 0;
function check(name, cond, extra = '') {
  if (cond) { pass++; console.log(`PASS ${name}`); }
  else { fail++; console.log(`FAIL ${name} ${extra}`); }
}

const track = buildTrack();
check('track length is a real circuit (7-12 km px)', track.total > 7000 && track.total < 12000, `total=${track.total.toFixed(0)}`);
check('track stays inside the world', track.xs.every((x) => x > 120 && x < WORLD_W - 120) && track.ys.every((y) => y > 120 && y < WORLD_H - 120));
const p0 = trackPointAt(track, 0);
check('s=0 sits on the start straight (near x=1400,y=1950)', Math.abs(p0.x - 1400) < 80 && Math.abs(p0.y - 1950) < 80, `(${p0.x.toFixed(0)},${p0.y.toFixed(0)})`);
let minLimit = 1e9;
let slowCorners = 0;
for (let s = 0; s < track.total; s += 40) {
  const lim = cornerSpeedLimit(track, s, 380);
  if (lim < minLimit) minLimit = lim;
  if (lim < 480) slowCorners++;
}
check('tightest corner forces real braking', minLimit < 320, `minLimit=${minLimit.toFixed(0)}`);
check('at least 3 real corners (limit < 480)', slowCorners >= 3, `slowSamples=${slowCorners}`);
const straightLimit = cornerSpeedLimit(track, 200, 380);
check('start straight allows full speed', straightLimit >= 375, `limit=${straightLimit.toFixed(0)}`);
check('5 nitro pads', nitroPads(track).length === 5);

// Car physics: accelerate, brake, nitro, off-track, wash-wide.
const car = createCar({ name: 'T', color: 0, dark: 0, style: '', skill: 1, s: 200, d: 0 });
stepCar(car, { throttle: 1, brake: 0, steer: 0, nitro: false }, track, 1, { baseMax: 560, draft: false });
check('throttle accelerates', car.v > 300, `v=${car.v.toFixed(0)}`);
const vBefore = car.v;
stepCar(car, { throttle: 0, brake: 1, steer: 0, nitro: false }, track, 0.5, { baseMax: 560, draft: false });
check('brake slows the car', car.v < vBefore, `v=${car.v.toFixed(0)}`);
car.nitro = 100;
car.v = 300;
stepCar(car, { throttle: 1, brake: 0, steer: 0, nitro: true }, track, 0.5, { baseMax: 560, draft: false });
check('nitro burns meter and boosts', car.nitro < 100 && car.nitroActive, `nitro=${car.nitro.toFixed(0)}`);
const off = createCar({ name: 'O', color: 0, dark: 0, style: '', skill: 1, s: 200, d: 200 });
off.v = 500;
stepCar(off, { throttle: 1, brake: 0, steer: 0, nitro: false }, track, 1, { baseMax: 560, draft: false });
check('off-track scrubs speed but never stops the car', off.v > 50 && off.v < 480, `v=${off.v.toFixed(0)}`);
check('speed readout is sane km/h', speedKmh({ v: 380 }) > 200 && speedKmh({ v: 380 }) < 260);
const a = createCar({ name: 'A', color: 0, dark: 0, style: '', skill: 1, s: 1000, d: 0 });
const b = createCar({ name: 'B', color: 0, dark: 0, style: '', skill: 1, s: 1010, d: 10 });
a.v = 400; b.v = 380;
check('contact is a bump, both cars keep moving', resolveContact(a, b) && a.v > 200 && b.v > 200);

// Full races, every difficulty, player driven by the same AI brain.
for (const diff of ['rookie', 'pro', 'legend']) {
  const race = new RaceState(track, diff);
  let steps = 0;
  let finished = false;
  const playerBrain = { ...race.player, isPlayer: false, skill: 1.0, lineOffset: 0 };
  while (steps < 60 * 240 && !finished) {
    const dt = 1 / 60;
    const input = race.phase === 'racing' ? aiInput(playerBrain, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    // Drive the real player car with the AI brain's decisions.
    race.update(dt, race.phase === 'racing' ? { ...input } : input);
    // Keep the brain's shadow state in sync with the player car.
    playerBrain.s = race.player.s; playerBrain.d = race.player.d; playerBrain.v = race.player.v;
    playerBrain.progress = race.player.progress; playerBrain.lap = race.player.lap;
    steps++;
    if (race.phase === 'finished') finished = true;
  }
  const r = race.results;
  check(`[${diff}] full 3-lap race finishes`, finished && !!r, `steps=${steps} phase=${race.phase}`);
  if (r) {
    check(`[${diff}] player completed ${TOTAL_LAPS} laps`, r.lapTimes.length === TOTAL_LAPS, `laps=${r.lapTimes.length}`);
    check(`[${diff}] lap times are plausible (15-60s)`, r.lapTimes.every((t) => t > 15 && t < 60), r.lapTimes.map((t) => t.toFixed(1)).join(','));
    check(`[${diff}] results order has 5 cars`, r.order.length === 5);
    check(`[${diff}] every rival is on the final lap or finished`, race.cars.every((c) => c.lap >= TOTAL_LAPS - 1 || c.finished));
    console.log(`  [${diff}] player P${r.position} total=${r.totalTime.toFixed(1)}s best=${r.bestLap.toFixed(1)}s laps=${r.lapTimes.map((t) => t.toFixed(1)).join('/')}`);
  }
}

// Positions + gap: a car 500px behind reads a positive gap.
const race2 = new RaceState(track, 'pro');
race2.phase = 'racing';
race2.cars[0].progress = 5000; race2.cars[0].lap = 1; race2.cars[0].s = 5000 - track.total; race2.cars[0].v = 400;
race2.cars[1].progress = 5500; race2.cars[1].lap = 1; race2.cars[1].s = 5500 - track.total; race2.cars[1].v = 400;
const gap = race2.gapToAhead(race2.cars[0]);
check('gap to car ahead is positive seconds', !gap.leading && gap.seconds > 0.5 && gap.seconds < 5, `gap=${gap.seconds.toFixed(2)}s`);

// Staged mid-race (like the screenshot hook): cars straddling the line must
// not record a ~0s lap — back markers arm on their first crossing.
const race3 = new RaceState(track, 'pro');
race3.phase = 'racing';
race3.time = 21.5;
const s0 = track.total * 0.02;
race3.cars.forEach((car, i) => {
  car.s = (((s0 - i * 55) % track.total) + track.total) % track.total;
  car.v = 330;
  car.lap = 1;
  car.armed = car.s < track.total * 0.25;
  car.lapStart = race3.time;
  car.lapTimes = [21.5];
});
let steps3 = 0;
while (steps3 < 60 * 120 && race3.phase !== 'finished') {
  race3.update(1 / 60, { throttle: 1, brake: 0, steer: 0, nitro: false });
  steps3++;
}
check('staged race finishes', race3.phase === 'finished');
const allLaps = race3.cars.flatMap((c) => c.lapTimes);
check('no phantom sub-second lap in staged race', allLaps.every((t) => t > 10), `laps=${allLaps.map((t) => t.toFixed(2)).join(',')}`);
check('staged race total is consistent with its laps',
  Math.abs(race3.results.totalTime - race3.results.lapTimes.reduce((a, b) => a + b, 0)) < 1.5,
  `total=${race3.results.totalTime.toFixed(1)} laps=${race3.results.lapTimes.map((t) => t.toFixed(1)).join('/')}`);

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
