import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { evaluateForecasts } from "../src/lib/forecastAudit.ts";

const json = file => JSON.parse(readFileSync(new URL("../src/data/" + file, import.meta.url)));
const baseline = json("forecast_audit_baseline_2027.json");
const actual = json("auction_results_2027.json").players;
const { rows, stats } = evaluateForecasts(baseline, actual);

test("frozen scorecard reproduces the pre-auction audit without scoring unmatched lots", () => {
  assert.equal(baseline.commit, "ca4610713b3cade15b6cc10de9f1b0c1dc73e133");
  assert.equal(baseline.lots.length, 282);
  assert.deepEqual([stats.matched, stats.notFinal, stats.noForecast], [276, 6, 19]);
  assert.deepEqual([stats.sales, stats.hits, stats.above, stats.below], [67, 49, 18, 0]);
  assert.equal(stats.medianAbsError, 30);
  assert.equal(stats.unbought, 209);
  assert.deepEqual([stats.topOne, stats.topThree], [8, 27]);
  assert.deepEqual(stats.matrix,{
    "Likely sold": {sold: 9, unsold: 9},
    "Uncertain": {sold: 34, unsold: 30},
    "Likely unsold": {sold: 24, unsold: 170},
  });
});

test("major price miss, late auction addition, and withdrawn forecast are distinct", () => {
  const pathirana = rows.find(p => p.name === "Matheesha Pathirana");
  assert.equal(pathirana.actual.priceLakhs, 2800);
  assert.deepEqual(pathirana.forecast.band.slice(1), [200, 400]);
  assert.equal(pathirana.comparison.missBy, 2400);
  assert.equal(pathirana.comparison.position, "Above band");
  const rana = rows.find(p => p.name === "Nahid Rana");
  assert.equal(rana.kind, "no-forecast");
  assert.equal(rana.comparison, null);
  const mendis = rows.find(p => p.name === "Kusal Mendis");
  assert.equal(mendis.kind, "not-final");
  assert.equal(mendis.actual, null);
});

test("identity uses lot, normalized name and reserve; price endpoints are inclusive", () => {
  const f = { lot: 1, name: "A. Singh", reserve: 30, band: [45, 40, 50], saleScore: 0.6, openingTeams: ["RCB","MI"] };
  const p = { lot: 1, name: "A Singh", country: "India", set: 1, reserveLakhs: 30, outcome: "sold", team: "MI", priceLakhs: 50, bids: [] };
  const calc = official => evaluateForecasts({ ...baseline, lots: [f] }, [official]);
  const match=calc(p);
  assert.equal(match.stats.hits, 1);
  assert.equal(match.rows[0].comparison.error, 5);
  assert.equal(match.rows[0].comparison.teamRank, 2);
  assert.equal(match.rows[0].outlook, "Likely sold");
  assert.equal(calc({...p,priceLakhs:40}).stats.hits, 1);
  assert.equal(calc({...p,priceLakhs:39}).rows[0].comparison.position, "Below band");
  for (const mismatch of [{reserveLakhs: 40},{name:"B Singh"},{lot:2}]) {
    const bad=calc({...p,...mismatch});
    assert.equal(bad.stats.matched,0);
    assert.deepEqual(new Set(bad.rows.map(r => r.kind)),new Set(["no-forecast","not-final"]));
  }
});
