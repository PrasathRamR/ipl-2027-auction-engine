import { NextRequest, NextResponse } from "next/server";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent, loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json().catch(() => ({}))) as {
      franchise_code?: string;
      sold_price_lakhs?: number;
      actor_name?: string;
    };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "Guest").trim();
    const events = await loadAllEvents();
    const state = rebuildAuctionState(events);

    if (!state.active_lot) {
      return NextResponse.json({ detail: "No active lot to sell" }, { status: 400 });
    }
    const lot = state.active_lot;
    const winner = (body.franchise_code || lot.leading_franchise || "").toUpperCase();
    const price =
      typeof body.sold_price_lakhs === "number"
        ? body.sold_price_lakhs
        : lot.current_bid_lakhs;

    const res = await ingestEvent({
      event_type: "PLAYER_SOLD",
      source: "operator_console",
      actor_name: actor,
      player_id: lot.player_id,
      franchise_code: winner,
      payload: { lot_number: lot.lot_number, sold_price_lakhs: price },
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Failed to sell lot";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 500 }
    );
  }
}
