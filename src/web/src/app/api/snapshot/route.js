import fs from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

async function readLocalSnapshot() {
  const candidates = [
    path.resolve(process.cwd(), "..", "..", "data", "rrg_snapshot.json"),
    path.resolve(process.cwd(), "data", "rrg_snapshot.json"),
  ];

  for (const filePath of candidates) {
    try {
      const raw = await fs.readFile(filePath, "utf-8");
      return JSON.parse(raw);
    } catch {
      // Try next candidate path
    }
  }
  throw new Error("Local data/rrg_snapshot.json not found");
}

export async function GET() {
  try {
    const r2Url = process.env.R2_SNAPSHOT_URL?.trim();
    if (r2Url) {
      const res = await fetch(r2Url, { cache: "no-store" });
      if (!res.ok) {
        throw new Error(`R2 fetch failed with HTTP ${res.status}`);
      }
      const data = await res.json();
      return NextResponse.json(data, {
        headers: { "Cache-Control": "no-store" },
      });
    }

    const data = await readLocalSnapshot();
    return NextResponse.json(data, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (err) {
    return NextResponse.json(
      { error: err?.message || "Failed to load RRG snapshot" },
      { status: 500 }
    );
  }
}
