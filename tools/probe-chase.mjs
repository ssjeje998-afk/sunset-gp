// tools/probe-chase.mjs — race-drama measurement for the chase-pressure /
// mistake round. Runs full AUTO races (AI brain on the REAL player
// object, 1/30 s steps, exactly like ?auto=1) and prints, per race:
// position, lead changes, overtakes both ways, mistakes (driver, lap,
// was it just ahead of the player), max AI lead, field spread, contacts.
// The player-skill knob (0.94-1.0) simulates weaker human drivers: the
// AUTO brain's target is aiMax*skill, so a lower skill is a slower
// player. Run: node tools/probe-chase.mjs
import { buildTrack } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';

const track = buildTrack();

function runRace(diff, playerSkill) {
  const race = new RaceState(track, diff);
  race.player.skill = playerSkill;
  let steps = 0;
  while (steps < 30 * 300 && race.phase !== 'finished') {
    const dt = 1 / 30;
    const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    race.update(dt, input);
    steps++;
  }
  const r = race.results;
  const s = r ? r.raceStats : null;
  const winner = r ? r.order[0].name : 'DNF';
  const spread = r ? r.order[r.order.length - 1].gap : null;
  const mistakes = s ? s.mistakes.map((m) => `${m.name.split(' ')[0]}@L${m.lap}${m.aheadOfPlayer ? '*' : ''}`).join(', ') : '';
  const rePasses = s ? s.mistakes.filter((m) => m.aheadOfPlayer).length : 0;
  console.log(
    `[${diff} skill=${playerSkill}] ${r ? `P${r.position}` : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'}s ` +
    `winner=${winner} leadChanges=${s ? s.leadChanges : '-'} ` +
    `youPass=${s ? s.playerOvertakes : '-'} aiPassYou=${s ? s.aiOvertakesPlayer : '-'} ` +
    `mistakes=${s ? s.mistakes.length : '-'}(${rePasses} ahead-of-you) maxAiLead=${s ? s.maxAiLead.toFixed(1) : '-'}s ` +
    `spread=${spread !== null ? spread.toFixed(1) : '-'}s ` +
    `contacts=${race.cars.map((c) => c.contacts).join('/')}`,
  );
  if (mistakes) console.log(`    mistakes: ${mistakes}`);
  return { diff, playerSkill, race };
}

for (const diff of ['rookie', 'pro', 'legend']) runRace(diff, 1.0);
runRace('pro', 0.97);
runRace('pro', 0.94);
runRace('legend', 0.97);
