// tools/probe-fast.mjs — FAST player reference experiments (diagnostic only,
// not part of the game). The user's hands are faster than the AUTO brain,
// so AUTO 1.0 is a lying ground truth. This script measures what actually
// makes a player faster: (a) skill > 1.0 on the AUTO brain, (b) a "hot"
// driver that steers hard in corners to charge the drift meter (the one
// thing the AUTO brain never does — its steer gain is too gentle to trip
// the drift threshold). Run: node tools/probe-fast.mjs
import { buildTrack, trackCurvatureAt, idealLineAt } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';

const track = buildTrack();

function runRace(label, diff, playerSkill, steerGain) {
  const race = new RaceState(track, diff);
  race.player.skill = playerSkill;
  let steps = 0;
  let driftBoosts = 0;
  let offTrackTime = 0;
  while (steps < 30 * 300 && race.phase !== 'finished') {
    const dt = 1 / 30;
    let input;
    if (race.phase === 'racing') {
      input = aiInput(race.player, race, dt);
      if (steerGain) {
        // Hot driver: steer hard toward the line. In a corner the line
        // swings wide, so the steer saturates at +-1 and charges drift;
        // on a straight the line is near 0 and the steer stays small.
        const line = idealLineAt(track, race.player.s + 70);
        input = { ...input, steer: Math.max(-1, Math.min(1, (line - race.player.d) / steerGain)) };
      }
    } else {
      input = { throttle: 0, brake: 0, steer: 0, nitro: false };
    }
    race.update(dt, input);
    if (race.player.driftBoostT > 0) driftBoosts += 0; // counted via events below
    steps++;
  }
  const r = race.results;
  const boosts = race.cars[0].driftBoostFired ? 1 : 0;
  // Count drift boosts from the event log is not kept; use lap times + total.
  console.log(
    `[${label}] ${r ? `P${r.position}` : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'}s ` +
    `laps=${r ? r.lapTimes.map((t) => t.toFixed(1)).join('/') : '-'} ` +
    `best=${r && r.bestLap ? r.bestLap.toFixed(1) : '-'}s ` +
    `offTrack=${race.player.offTrackTime.toFixed(1)}s contacts=${race.player.contacts}`,
  );
  return r ? r.totalTime : null;
}

console.log('--- AUTO skill sweep (pro) ---');
runRace('auto skill=1.00', 'pro', 1.0, 0);
runRace('auto skill=1.05', 'pro', 1.05, 0);
runRace('auto skill=1.10', 'pro', 1.1, 0);
runRace('auto skill=1.15', 'pro', 1.15, 0);
console.log('--- hot driver: drift steering (pro, skill=1.0) ---');
runRace('hot gain=30', 'pro', 1.0, 30);
runRace('hot gain=25', 'pro', 1.0, 25);
runRace('hot gain=18', 'pro', 1.0, 18);
runRace('hot gain=12', 'pro', 1.0, 12);
console.log('--- hot driver on legend/rookie ---');
runRace('hot gain=18 legend', 'legend', 1.0, 18);
runRace('hot gain=18 rookie', 'rookie', 1.0, 18);
