import { NextRequest, NextResponse } from "next/server";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { nextMinimumBid, RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent, loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json()) as {
      franchise_code?: string;
      bid_amount_lakhs?: number;
      actor_name?: string;
    };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "Guest").trim();
    const franchiseCode = (body.franchise_code || "").toUpperCase();
    const events = await loadAllEvents();
    const state = rebuildAuctionState(events);

    if (!state.active_lot) {
      return NextResponse.json({ detail: "No active lot on the hammer" }, { status: 400 });
    }
    const lot = state.active_lot;
    const amount =
      typeof body.bid_amount_lakhs === "number"
        ? body.bid_amount_lakhs
        : nextMinimumBid(
            lot.base_price_lakhs,
            lot.current_bid_lakhs,
            lot.bid_count,
            state.config
          );

    const res = await ingestEvent({
      event_type: "BID_PLACED",
      source: "operator_console",
      actor_name: actor,
      player_id: lot.player_id,
      franchise_code: franchiseCode,
      payload: {
        lot_number: lot.lot_number,
        bid_amount_lakhs: amount,
        previous_bid_lakhs: lot.current_bid_lakhs,
        round_type: lot.round_type,
      },
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Failed to place bid";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 500 }
    );
  }
}
