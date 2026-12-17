import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "node:test";

const archive = JSON.parse(readFileSync(new URL("../src/data/auction_results_2027.json", import.meta.url)));
const sold = archive.players.filter(p => p.outcome === "sold");
const unsold = archive.players.filter(p => p.outcome === "unsold");
const teams = new Set("CSK DC GT KKR LSG MI PBKS RCB RR SRH".split(" "));

test("archive reconciles the complete final IPL shortlist and spend", () => {
  assert.equal(archive.date, "2026-12-16");
  assert.equal(archive.players.length, 295);
  assert.equal(new Set(archive.players.map(p => p.lot)).size, 295);
  assert.equal(sold.length, 68);
  assert.equal(unsold.length, 227);
  assert.equal(sold.reduce((sum, p) => sum + p.priceLakhs, 0), 22325);
  assert.equal(archive.players.find(p => p.lot === 301).country, "Bangladesh");
  assert.ok(unsold.every(p => !("bids" in p) && !("team" in p)));
  assert.ok(!archive.players.some(p => p.name === "Kusal Mendis"));
});

test("reported bid histories reconcile with official reserves and winning bids", () => {
  assert.equal(sold.filter(p => p.bids.length === 1).length, 40);
  assert.equal(sold.reduce((sum, p) => sum + p.bids.length, 0), 1058);
  assert.equal(sold.filter(p => p.bids.length > 0).length, 68);
  for (const p of sold) {
    assert.ok(teams.has(p.team), p.name);
    assert.ok(p.priceLakhs >= p.reserveLakhs, p.name);
    if (!p.bids.length) {
      assert.equal(p.bidSource, undefined, p.name);
      continue;
    }
    if (p.bidSource.includes("hindustantimes.com")) {
      assert.equal(p.priceLakhs, p.reserveLakhs, p.name);
      assert.equal(p.bids.length, 1, p.name);
      assert.ok(p.note, p.name);
    } else {
      assert.match(p.bidSource, /^https:\/\/www\.crictracker\.com\/auction\/ipl-auction\/auction-player-[a-f0-9]{24}\/$/);
    }
    assert.equal(p.bids[0][1], p.reserveLakhs, p.name);
    assert.deepEqual(p.bids.at(-1), [p.team, p.priceLakhs], p.name);
    for (const [i, [team, price]] of p.bids.entries()) {
      assert.ok(teams.has(team) && Number.isInteger(price), p.name);
      if (i) assert.ok(price > p.bids[i - 1][1], p.name);
    }
  }
});

test("late additions and multi-team bids are independently visible", () => {
  const rana = sold.find(p => p.name === "Nahid Rana");
  assert.deepEqual([rana.team, rana.priceLakhs], ["RR", 1500]);
  const baker = sold.find(p => p.name === "Sonny Baker");
  assert.deepEqual([baker.team, baker.priceLakhs], ["DC", 2400]);
  assert.ok(baker.bids.length > 50);
  assert.deepEqual(new Set(baker.bids.map(([team]) => team)), new Set(["DC", "LSG", "RR"]));
});

test("War Room totals and franchise cards reconcile against all official purchases", async () => {
  const { summarizeAuction } = await import("../src/lib/auctionResults.ts");
  const close = JSON.parse(readFileSync(new URL("../src/data/auction_team_results_2027.json", import.meta.url)));
  const summary = summarizeAuction(archive.players);
  assert.deepEqual([summary.sold, summary.unsold, summary.spendLakhs], [68, 227, 22325]);
  assert.deepEqual([summary.topSale.name, summary.topSale.team, summary.topSale.priceLakhs], ["Matheesha Pathirana", "MI", 2800]);
  assert.equal(close.teams.length, 10);
  assert.equal(new Set(close.teams.map(t => t.code)).size, 10);
  assert.equal(close.teams.reduce((sum, t) => sum + t.purseRemainingLakhs, 0), 8805);
  for (const t of close.teams) {
    const buys = summary.purchases.get(t.code);
    assert.equal(buys.length, t.playersBought, t.code);
    assert.equal(buys.reduce((sum, p) => sum + p.priceLakhs, 0), t.auctionSpendLakhs, t.code);
  }
  const mi = close.teams.find(t => t.code === "MI");
  assert.deepEqual([mi.purseRemainingLakhs, mi.squadSize, mi.overseas], [15, 24, 7]);
});
