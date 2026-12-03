import { NextRequest, NextResponse } from "next/server";
import { franchiseToView, rebuildAuctionState } from "@/lib/engine/reducer";
import { computeFranchiseGapUrgency } from "@/lib/engine/analytics";
import { loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET(
  _req: NextRequest,
  context: { params: Promise<{ code: string }> }
) {
  const { code } = await context.params;
  const upper = code.toUpperCase();
  const events = await loadAllEvents();
  const state = rebuildAuctionState(events);
  const f = state.franchises[upper];
  if (!f) {
    return NextResponse.json({ detail: `Unknown franchise: ${upper}` }, { status: 404 });
  }
  const acquired = f.acquired_player_ids
    .map((pid) => state.players[pid])
    .filter(Boolean);

  return NextResponse.json({
    franchise: franchiseToView(
      f,
      state.config,
      computeFranchiseGapUrgency(f, state.config)
    ),
    retained_players: f.retained_players,
    acquired_players: acquired,
  });
}
