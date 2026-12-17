import { NextResponse } from "next/server";
import archive from "@/data/auction_results_2027.json";

export const dynamic = "force-static";

export function GET() {
  return NextResponse.json(archive);
}
