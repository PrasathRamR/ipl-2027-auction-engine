import { NextRequest, NextResponse } from "next/server";
import { RuleViolationError } from "@/lib/engine/rules";
import { ingestEvent } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST(
  req: NextRequest,
  context: { params: Promise<{ eventId: string }> }
) {
  try {
    const { eventId } = await context.params;
    const body = (await req.json().catch(() => ({}))) as {
      reason?: string;
      actor_name?: string;
    };
    const actor = (body.actor_name || req.headers.get("x-user-name") || "Guest").trim();

    const res = await ingestEvent({
      event_type: "EVENT_VOIDED",
      source: "operator_console",
      actor_name: actor,
      supersedes_event_id: eventId,
      payload: { reason: body.reason || "Operator undo" },
    });
    return NextResponse.json({ status: res.status, event: res.record });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Failed to void event";
    return NextResponse.json(
      { detail: msg },
      { status: err instanceof RuleViolationError ? 400 : 500 }
    );
  }
}
