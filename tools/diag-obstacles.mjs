import { buildTrack } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';
const track = buildTrack();
for (const diff of ['rookie', 'pro', 'legend']) {
  const race = new RaceState(track, diff);
  let steps = 0, obHits = 0;
  const perCar = new Map();
  while (steps < 30 * 300 && race.phase !== 'finished') {
    const dt = 1 / 30;
    const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    race.update(dt, input);
    for (const ev of race.drainEvents()) {
      if (ev.type === 'obstacle') { obHits++; perCar.set(ev.car.name.split(' ')[0], (perCar.get(ev.car.name.split(' ')[0]) || 0) + 1); }
    }
    steps++;
  }
  console.log(`[${diff}] obstacle hits=${obHits}`, [...perCar.entries()].map(([k, v]) => `${k}:${v}`).join(' '), `| player P${race.results.position} laps=${race.results.lapTimes.map((t) => t.toFixed(1)).join('/')}`);
}
