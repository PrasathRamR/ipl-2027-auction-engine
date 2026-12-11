import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matchForecast, predictedOutcome, shortlist } from '../src/lib/engine/forecast.ts';

const forecast = JSON.parse(readFileSync(new URL('../src/data/auction_forecasts_2027.json', import.meta.url)));
const lot = { name: 'Test Player', base: 50, band: [70, 55, 85], sale_score: 0.25, team_prior: [0.2, 0.1] };
const player = { lot_number: 1, full_name: lot.name, base_price_lakhs: lot.base, auction_status: 'UPCOMING',
  is_overseas: true, tactical_archetypes: { FINISHER: 1 } };
const team = (code, cap, need = 0.5) => ({ code, open_slots: 1, open_overseas_slots: 1,
  max_legal_bid_overseas_lakhs: cap, max_legal_bid_indian_lakhs: cap,
  archetype_gap_urgency: { FINISHER: need } });

test('all 282 forecasts respect the 200-lakh cap, reserve, and explanation invariants', () => {
  assert.equal(Object.keys(forecast.lots).length, 282);
  assert.equal(forecast.max_width_lakhs, 200);
  assert.equal(forecast.backtest.season, 2026);
  assert.equal(forecast.backtest.n_shortlisted, 369);
  assert.equal(forecast.backtest.n_sold, 77);
  for (const [i, x] of Object.entries(forecast.lots)) {
    assert.ok(Number(i) > 0 && x.name);
    const [center, low, high] = x.band;
    assert.ok(x.base <= low && low <= center && center <= high && high - low <= 200, x.name);
    assert.ok(x.sale_score >= 0 && x.sale_score <= 1);
    assert.ok(x.reason.role && x.reason.group && x.reason.age > 0);
    assert.ok(x.reason.peer_sold <= x.reason.peer_count);
    assert.ok(x.team_prior.every(p => p > 0 && p < 1));
    assert.ok(Math.abs(1 - x.team_prior.reduce((a, b) => a + b, 0)) < 0.001);
  }
  assert.ok(Object.values(forecast.lots).some(x => predictedOutcome(x, forecast) === 'Likely unsold'));
});

test('labels unsold, uncertain and sold predictions at the documented thresholds', () => {
  assert.equal(predictedOutcome(lot, forecast), 'Likely unsold');
  assert.equal(predictedOutcome({ ...lot, sale_score: 0.30 }, forecast), 'Uncertain');
  assert.equal(predictedOutcome({ ...lot, sale_score: 0.60 }, forecast), 'Likely sold');
});

test('rejects forecast mapping for a changed player or reserve', () => {
  const mock = { lots: { 1: lot } };
  assert.equal(matchForecast(player, mock), lot);
  assert.equal(matchForecast({ ...player, full_name: 'Replacement' }, mock), null);
  assert.equal(matchForecast({ ...player, base_price_lakhs: 60 }, mock), null);
});

test('filters illegal fits and clips the market band at the franchise cap', () => {
  const fits = shortlist(player, lot, ['A', 'B'], [
    team('A', 65, 1), team('B', 52),
    { ...team('OS', 150, 1), open_overseas_slots: 0 },
    { ...team('FULL', 150, 1), open_slots: 0 }, team('LOW', 49, 1),
  ]);
  assert.deepEqual(fits.map(f => f.code), ['A', 'B']);
  assert.deepEqual(fits[0].affordableBand, [55, 65]);
  assert.equal(fits[1].affordableBand, null);
  assert.deepEqual(shortlist({ ...player, auction_status: 'SOLD' }, lot, ['A'], [team('A', 99)]), []);
  assert.equal(shortlist({ ...player, auction_status: 'ON_HAMMER' }, lot, ['A'], [team('A', 99)]).length, 1);
});
