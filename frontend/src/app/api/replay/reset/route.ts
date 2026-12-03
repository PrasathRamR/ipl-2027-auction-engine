import { NextResponse } from "next/server";
import { resetAuctionStore } from "@/lib/store";

export const dynamic = "force-dynamic";

export async function POST() {
  await resetAuctionStore();
  return NextResponse.json({ status: "reset", seq_id: 0 });
}
