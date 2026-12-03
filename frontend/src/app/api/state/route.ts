import { NextRequest, NextResponse } from "next/server";
import {
  getCurrentSeq,
  getStorageMode,
  getWarRoomSnapshot,
  listOnlineUsers,
} from "@/lib/store";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const franchise = req.nextUrl.searchParams.get("franchise") || "RCB";
  const sinceSeqParam = req.nextUrl.searchParams.get("since_seq");

  if (sinceSeqParam !== null) {
    const sinceSeq = Number(sinceSeqParam);
    const currentSeq = await getCurrentSeq();
    if (!Number.isNaN(sinceSeq) && sinceSeq === currentSeq) {
      const online_users = await listOnlineUsers();
      return NextResponse.json({
        unchanged: true,
        seq_id: currentSeq,
        storage_mode: getStorageMode(),
        online_users,
      });
    }
  }

  const snapshot = await getWarRoomSnapshot(franchise);
  return NextResponse.json(snapshot);
}
