import { NextRequest, NextResponse } from "next/server";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent, loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json().catch(() => ({}))) as { actor_name?: string };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "Guest").trim();
    const events = await loadAllEvents();
    const state = rebuildAuctionState(events);

    if (!state.active_lot) {
      return NextResponse.json({ detail: "No active lot to mark unsold" }, { status: 400 });
    }
    const lot = state.active_lot;

    const res = await ingestEvent({
      event_type: "PLAYER_UNSOLD",
      source: "operator_console",
      actor_name: actor,
      player_id: lot.player_id,
      payload: { lot_number: lot.lot_number },
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Failed to mark unsold";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 500 }
    );
  }
}
