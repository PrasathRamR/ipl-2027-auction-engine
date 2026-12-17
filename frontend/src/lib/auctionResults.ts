export type Bid = readonly [team: string, amountLakhs: number];
type ResultBase = { lot: number; name: string; country: string; set: number; reserveLakhs: number };
export type SoldResult = ResultBase & {
  outcome: "sold";
  team: string;
  priceLakhs: number;
  bidSource?: string;
  bids: Bid[];
  note?: string;
  crossCheckSource?: string;
};
export type AuctionResult = SoldResult | (ResultBase & { outcome: "unsold" });
export type AuctionResultsSnapshot = {
  season: number;
  date: string;
  sources: { sold: string; unsold: string; shortlist: string; bidding: string };
  players: AuctionResult[];
};

export function summarizeAuction(players: AuctionResult[]) {
  const sold = players.filter((p): p is SoldResult => p.outcome === "sold");
  const purchases = new Map<string, SoldResult[]>();
  let spendLakhs = 0;
  let topSale: SoldResult | undefined;
  for (const p of sold) {
    spendLakhs += p.priceLakhs;
    if (!topSale || p.priceLakhs > topSale.priceLakhs) topSale = p;
    const buys = purchases.get(p.team) ?? [];
    buys.push(p);
    purchases.set(p.team, buys);
  }
  for (const buys of purchases.values()) {
    buys.sort((a, b) => b.priceLakhs - a.priceLakhs || a.lot - b.lot);
  }
  return { sold: sold.length, unsold: players.length - sold.length, spendLakhs, topSale, purchases };
}
