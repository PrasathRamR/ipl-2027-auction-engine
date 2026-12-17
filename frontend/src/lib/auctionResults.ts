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
