import { NextRequest, NextResponse } from "next/server";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent, loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json().catch(() => ({}))) as {
      player_id?: string;
      lot_number?: number;
      round_type?: string;
      actor_name?: string;
    };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "Guest").trim();
    const events = await loadAllEvents();
    const state = rebuildAuctionState(events);

    let playerId = body.player_id ?? null;
    if (!playerId && typeof body.lot_number === "number") {
      const match = Object.values(state.players).find(
        (p) => p.lot_number === body.lot_number
      );
      if (match) playerId = match.id;
    }
    if (!playerId) {
      const nextUp = Object.values(state.players)
        .filter((p) => p.auction_status === "UPCOMING" || p.auction_status === "RECALLED")
        .sort((a, b) => a.lot_number - b.lot_number)[0];
      if (!nextUp) {
        return NextResponse.json(
          { detail: "No upcoming or recalled players remaining in pool" },
          { status: 400 }
        );
      }
      playerId = nextUp.id;
    }

    const res = await ingestEvent({
      event_type: "LOT_OPENED",
      source: "operator_console",
      actor_name: actor,
      player_id: playerId,
      payload: { round_type: body.round_type || "REGULAR" },
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Failed to open lot";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 500 }
    );
  }
}
