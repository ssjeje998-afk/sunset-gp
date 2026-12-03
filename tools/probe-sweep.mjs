// tools/probe-sweep.mjs — chase-strength sweep (diagnostic only). Mutates
// DIFFICULTY in-process (no game-code change) and races the AI against a
// FAST player reference (AUTO skill 1.10 ≈ 4 s faster than AUTO 1.0 over 3
// laps — a skilled human who wins easily) and against AUTO 1.0 (the player
// must still be able to win). Reports position, overtakes, mistakes ahead
// of the player, max AI lead, spread, and time-to-close: the time for the
// nearest trailing rival to shrink a >3 s gap back under 0.5 s.
// Run: node tools/probe-sweep.mjs [boostPro] [boostLegend] [boostRookie]
import { buildTrack } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput, DIFFICULTY } from '../game/src/ai.js';

const track = buildTrack();
const args = process.argv.slice(2);
const boost = {
  pro: parseFloat(args[0] ?? '0.22'),
  legend: parseFloat(args[1] ?? '0.28'),
  rookie: parseFloat(args[2] ?? '0.15'),
};
for (const d of ['rookie', 'pro', 'legend']) DIFFICULTY[d].chaseBoost = boost[d];

function runRace(diff, playerSkill) {
  const race = new RaceState(track, diff);
  race.player.skill = playerSkill;
  let steps = 0;
  let gapOver3At = null;
  let closeTime = null;
  let maxGap = 0;
  while (steps < 30 * 300 && race.phase !== 'finished') {
    const dt = 1 / 30;
    const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    race.update(dt, input);
    if (race.phase === 'racing' && race.time > 3 && !race.player.finished) {
      const g = race.gapToBehind(race.player);
      const gap = g.seconds ?? 0;
      if (gap > maxGap) maxGap = gap;
      if (gapOver3At === null && gap > 3) gapOver3At = race.time;
      else if (gapOver3At !== null && closeTime === null && gap < 0.5) closeTime = race.time - gapOver3At;
    }
    steps++;
  }
  const r = race.results;
  const s = r ? r.raceStats : null;
  const rePasses = s ? s.mistakes.filter((m) => m.aheadOfPlayer).length : 0;
  console.log(
    `[${diff} skill=${playerSkill} boost=${boost[diff]}] ${r ? `P${r.position}` : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'}s ` +
    `winner=${r ? r.order[0].name : '-'} leadChanges=${s ? s.leadChanges : '-'} ` +
    `youPass=${s ? s.playerOvertakes : '-'} aiPassYou=${s ? s.aiOvertakesPlayer : '-'} ` +
    `mistakes=${s ? s.mistakes.length : '-'}(${rePasses} ahead) maxAiLead=${s ? s.maxAiLead.toFixed(1) : '-'}s ` +
    `spread=${r ? r.order[r.order.length - 1].gap.toFixed(1) : '-'}s maxGap=${maxGap.toFixed(1)}s ` +
    `close3to0.5=${closeTime === null ? 'never' : closeTime.toFixed(1) + 's'} ` +
    `contacts=${race.cars.map((c) => c.contacts).join('/')}`,
  );
}

console.log(`boosts: rookie=${boost.rookie} pro=${boost.pro} legend=${boost.legend}`);
console.log('--- FAST reference (skill 1.10) ---');
for (const d of ['rookie', 'pro', 'legend']) runRace(d, 1.1);
console.log('--- AUTO reference (skill 1.0, player must still win sometimes) ---');
for (const d of ['rookie', 'pro', 'legend']) runRace(d, 1.0);
console.log('--- FAST reference (skill 1.15, very fast human) ---');
runRace('pro', 1.15);
runRace('legend', 1.15);
