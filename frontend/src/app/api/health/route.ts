import { NextResponse } from "next/server";
import { getCurrentSeq, getStorageMode, listOnlineUsers } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET() {
  const [seq_id, online_users] = await Promise.all([
    getCurrentSeq(),
    listOnlineUsers(),
  ]);
  return NextResponse.json({
    status: "ok",
    storage_mode: getStorageMode(),
    seq_id,
    online_users,
  });
}
