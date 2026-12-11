import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matchForecast, shortlist } from '../src/lib/engine/forecast.ts';

const forecast = JSON.parse(readFileSync(new URL('../src/data/auction_forecasts_2027.json', import.meta.url)));
const lot = { name: 'Test Player', base: 50, price: [70, 55, 85, 50, 130], team_prior: [0.2, 0.1] };
const player = { lot_number: 1, full_name: lot.name, base_price_lakhs: lot.base, auction_status: 'UPCOMING',
  is_overseas: true, tactical_archetypes: { FINISHER: 1 } };
const team = (code, cap, need = 0.5) => ({ code, open_slots: 1, open_overseas_slots: 1,
  max_legal_bid_overseas_lakhs: cap, max_legal_bid_indian_lakhs: cap,
  archetype_gap_urgency: { FINISHER: need } });

test('all 282 opening lots have nested price bands above reserve and normalized team priors', () => {
  assert.equal(Object.keys(forecast.lots).length, 282);
  for (const [i, x] of Object.entries(forecast.lots)) {
    assert.ok(Number(i) > 0 && x.name);
    const [center, low, high, wideLow, wideHigh] = x.price;
    assert.ok(x.base <= wideLow && wideLow <= low && low <= center && center <= high && high <= wideHigh);
    assert.ok(x.team_prior.every(p => p > 0 && p < 1));
    assert.ok(Math.abs(1 - x.team_prior.reduce((a, b) => a + b, 0)) < 0.001);
  }
  assert.equal(forecast.backtest.season, 2026);
  assert.ok(forecast.backtest.wide_hits >= forecast.backtest.typical_hits);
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
  assert.deepEqual(fits[0].typical, [55, 65]);
  assert.equal(fits[1].typical, null);
  assert.deepEqual(shortlist({ ...player, auction_status: 'SOLD' }, lot, ['A'], [team('A', 99)]), []);
  assert.equal(shortlist({ ...player, auction_status: 'ON_HAMMER' }, lot, ['A'], [team('A', 99)]).length, 1);
});
