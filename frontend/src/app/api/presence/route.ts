import { NextRequest, NextResponse } from "next/server";
import { listOnlineUsers, upsertPresence } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET() {
  const online_users = await listOnlineUsers();
  return NextResponse.json({ online_users });
}

export async function POST(req: NextRequest) {
  try {
    const body = (await req.json()) as {
      client_id?: string;
      user_name?: string;
      war_room_franchise?: string;
    };
    const clientId = String(body.client_id || "").trim();
    if (!clientId) {
      return NextResponse.json({ detail: "client_id is required" }, { status: 400 });
    }
    const online_users = await upsertPresence(
      clientId,
      body.user_name || req.headers.get("x-user-name") || "Guest",
      body.war_room_franchise || "RCB"
    );
    return NextResponse.json({ online_users });
  } catch (err) {
    return NextResponse.json(
      { detail: err instanceof Error ? err.message : "Invalid presence request" },
      { status: 400 }
    );
  }
}
