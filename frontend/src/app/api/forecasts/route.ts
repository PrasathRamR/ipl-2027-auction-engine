import { NextResponse } from "next/server";
import forecast from "@/data/auction_forecasts_2027.json";

export const dynamic = "force-static";

export function GET() {
  return NextResponse.json(forecast);
}
