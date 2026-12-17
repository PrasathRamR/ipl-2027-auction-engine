import { readFileSync, writeFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";

const pinned = "ca4610713b3cade15b6cc10de9f1b0c1dc73e133";
const [checkout, output] = process.argv.slice(2);
if (!checkout || !output) throw new Error("Usage: node scripts/freezeForecastAudit.mjs PINNED_CHECKOUT OUTPUT.json");
if (execFileSync("git", ["-C", checkout, "rev-parse", "HEAD"], { encoding: "utf8" }).trim() !== pinned
    || execFileSync("git", ["-C", checkout, "status", "--porcelain", "--untracked-files=no"], { encoding: "utf8" }).trim()) {
  throw new Error("Use a clean checkout of the pinned pre-auction commit");
}
const src = (file) => pathToFileURL(resolve(checkout, "frontend/src", file)).href;
registerHooks({
  resolve(specifier, context, next) {
    if (!specifier.startsWith("@/")) return next(specifier, context);
    const file = specifier.slice(2);
    return next(src(file.endsWith(".json") ? file : file + ".ts"), context);
  },
  load(url, context, next) {
    if (url.startsWith(src("data") + "/") && url.endsWith(".json")) {
      return { format: "module", source: "export default " + readFileSync(new URL(url), "utf8"), shortCircuit: true };
    }
    return next(url, context);
  },
});
const { createInitialAuctionState } = await import(src("lib/engine/reducer.ts"));
const { buildWarRoomState } = await import(src("lib/engine/analytics.ts"));
const { matchForecast, shortlist } = await import(src("lib/engine/forecast.ts"));
const forecast = JSON.parse(readFileSync(new URL(src("data/auction_forecasts_2027.json")), "utf8"));
const initial = createInitialAuctionState();
const war = buildWarRoomState(initial, [], "RCB", [], "local_fallback");
const players = new Map(Object.values(initial.players).map(p => [p.lot_number, p]));
const lots = Object.entries(forecast.lots).map(([lot, f]) => {
  const player = players.get(Number(lot));
  if (!player || !matchForecast(player, forecast)) throw new Error("Forecast identity mismatch for lot " + lot);
  return { lot: Number(lot), name: f.name, reserve: f.base, band: f.band, saleScore: f.sale_score,
    openingTeams: shortlist(player, f, war.franchises, initial.config.ideal_starter_targets).map(t => t.code) };
});
const header = { commit: pinned, maxWidth: forecast.max_width_lakhs, unsoldBelow: forecast.unsold_below, soldAbove: forecast.sold_above };
writeFileSync(output, JSON.stringify(header).slice(0, -1) + ',\n"lots":[\n' + lots.map(row => JSON.stringify(row)).join(",\n") + "\n]}\n");
