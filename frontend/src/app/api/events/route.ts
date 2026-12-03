import { NextRequest, NextResponse } from "next/server";
import { loadAllEvents } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const sinceSeq = Number(req.nextUrl.searchParams.get("since_seq") ?? 0);
  const actor = req.nextUrl.searchParams.get("actor_name")?.trim().toLowerCase();
  const limit = Math.min(1000, Math.max(1, Number(req.nextUrl.searchParams.get("limit") ?? 200)));

  let events = (await loadAllEvents()).filter((e) => e.seq_id > sinceSeq);
  if (actor) {
    events = events.filter((e) => (e.actor_name ?? "").toLowerCase() === actor);
  }
  return NextResponse.json(events.slice(-limit));
}
