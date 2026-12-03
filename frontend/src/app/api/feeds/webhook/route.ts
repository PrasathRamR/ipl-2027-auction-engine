import { NextRequest, NextResponse } from "next/server";
import type { EventType } from "@/types/auction";
import { rebuildAuctionState } from "@/lib/engine/reducer";
import { RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent, loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const raw = (await req.json()) as Record<string, unknown>;
    const etype = String(raw.event_type || "").toUpperCase() as EventType;
    const events = await loadAllEvents();
    const state = rebuildAuctionState(events);

    let playerId = raw.player_id ? String(raw.player_id) : null;
    if (!playerId && raw.lot_number !== undefined) {
      const lotN = Number(raw.lot_number);
      const found = Object.values(state.players).find((p) => p.lot_number === lotN);
      if (found) playerId = found.id;
    } else if (!playerId && raw.player_name) {
      const needle = String(raw.player_name).trim().toLowerCase();
      const found = Object.values(state.players).find(
        (p) => p.full_name.toLowerCase() === needle
      );
      if (found) playerId = found.id;
    }

    const payload: Record<string, unknown> = {
      ...((raw.payload as Record<string, unknown>) ?? {}),
    };
    if (raw.bid_amount_lakhs !== undefined) {
      payload.bid_amount_lakhs = Number(raw.bid_amount_lakhs);
    }
    if (raw.sold_price_lakhs !== undefined) {
      payload.sold_price_lakhs = Number(raw.sold_price_lakhs);
    }

    const res = await ingestEvent({
      event_type: etype,
      source: "external_webhook",
      actor_name: raw.actor_name ? String(raw.actor_name) : "External Feed",
      player_id: playerId,
      franchise_code: raw.franchise_code ? String(raw.franchise_code).toUpperCase() : null,
      payload,
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Invalid webhook payload";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 400 }
    );
  }
}
