import fs from "node:fs/promises";
import path from "node:path";
import { neon } from "@neondatabase/serverless";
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
    const databaseUrl = process.env.DATABASE_URL?.trim();
    if (databaseUrl) {
      const sql = neon(databaseUrl);
      const rows = await sql`SELECT payload FROM rrg_snapshots WHERE id = 'latest' LIMIT 1;`;
      if (!rows || rows.length === 0 || !rows[0]?.payload) {
        return NextResponse.json(
          { error: "No snapshot found in Neon rrg_snapshots table" },
          { status: 404, headers: { "Cache-Control": "no-store" } }
        );
      }
      return NextResponse.json(rows[0].payload, {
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
