import { buildTrack } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';
const track = buildTrack();
const race = new RaceState(track, 'rookie');
let steps = 0;
const pairCount = new Map();
while (steps < 30 * 300 && race.phase !== 'finished') {
  const dt = 1 / 30;
  const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
  race.update(dt, input);
  for (const ev of race.drainEvents()) {
    if (ev.type === 'contact') {
      const k = [ev.a.name.split(' ')[0], ev.b.name.split(' ')[0]].sort().join('-');
      pairCount.set(k, (pairCount.get(k) || 0) + 1);
    }
  }
  steps++;
}
console.log('rookie contacts by pair:', [...pairCount.entries()].map(([k, v]) => `${k}:${v}`).join(' '));
console.log('total per car:', race.cars.map((c) => `${c.name.split(' ')[0]}:${c.contacts}`).join(' '));
console.log('positions:', race.results.order.map((c) => c.name.split(' ')[0]).join('>'), 'spread:', race.results.order[4].gap.toFixed(1));
