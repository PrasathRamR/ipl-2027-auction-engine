import Link from "next/link";
import { AuctionResults } from "@/components/AuctionResults";
import type { AuctionResultsSnapshot } from "@/lib/auctionResults";
import archive from "@/data/auction_results_2027.json";

export const metadata = { title: "IPL 2027 Auction Results and Bid History" };

export default function ResultsPage() {
  return (
    <main className="mx-auto max-w-6xl space-y-4 p-4 text-slate-100">
      <Link className="text-sm text-sky-300 underline" href="/">Back to War Room</Link>
      <AuctionResults snapshot={archive as AuctionResultsSnapshot} />
    </main>
  );
}
