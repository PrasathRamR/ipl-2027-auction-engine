import { NextRequest, NextResponse } from "next/server";
import { stepReplayOnce } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json().catch(() => ({}))) as { actor_name?: string };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "").trim() || null;
    const { record, seq_id } = await stepReplayOnce(actor);
    return NextResponse.json({
      event: record,
      done: record === null,
      seq_id,
    });
  } catch (err) {
    return NextResponse.json(
      { detail: err instanceof Error ? err.message : "Replay step failed" },
      { status: 400 }
    );
  }
}
