import { NextRequest, NextResponse } from "next/server";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const events = await loadAllEvents();
  const state = rebuildAuctionState(events);

  const status = req.nextUrl.searchParams.get("status");
  const archetype = req.nextUrl.searchParams.get("archetype");
  const search = req.nextUrl.searchParams.get("search")?.toLowerCase();
  const limit = Math.min(500, Math.max(1, Number(req.nextUrl.searchParams.get("limit") ?? 300)));

  const list = Object.values(state.players)
    .sort((a, b) => a.lot_number - b.lot_number)
    .filter((p) => {
      if (status && p.auction_status !== status) return false;
      if (archetype && !(archetype in p.tactical_archetypes)) return false;
      if (search && !p.full_name.toLowerCase().includes(search)) return false;
      return true;
    })
    .slice(0, limit);

  return NextResponse.json(list);
}
