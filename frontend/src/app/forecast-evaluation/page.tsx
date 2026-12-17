import Link from "next/link";
import { ForecastEvaluation } from "@/components/ForecastEvaluation";
import { evaluateForecasts } from "@/lib/forecastAudit";
import type { AuctionResultsSnapshot } from "@/lib/auctionResults";
import frozen from "@/data/forecast_audit_baseline_2027.json";
import results from "@/data/auction_results_2027.json";

export const metadata = { title: "IPL 2027 Forecast vs Results | War Room" };

const archive = results as AuctionResultsSnapshot;
const audit = evaluateForecasts(frozen, archive.players);

export default function ForecastEvaluationPage() {
  return (
    <main className="mx-auto max-w-[1600px] space-y-4 p-4">
      <Link href="/" className="text-sm text-sky-300 underline">Back to War Room</Link>
      <ForecastEvaluation audit={audit} commit={frozen.commit} maxWidth={frozen.maxWidth} source={archive.sources.sold} />
    </main>
  );
}
