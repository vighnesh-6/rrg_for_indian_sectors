import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const COOLDOWN_MS = 120 * 1000;
let lastTriggeredAtMs = 0;

function getRemainingCooldownSec() {
  if (!lastTriggeredAtMs) return 0;
  const elapsed = Date.now() - lastTriggeredAtMs;
  if (elapsed >= COOLDOWN_MS) return 0;
  return Math.ceil((COOLDOWN_MS - elapsed) / 1000);
}

export async function GET() {
  const retryAfterSec = getRemainingCooldownSec();
  if (retryAfterSec > 0) {
    return NextResponse.json(
      {
        status: "cooldown",
        retry_after_sec: retryAfterSec,
        message: `Recently refreshed. Try again in ${retryAfterSec}s.`,
      },
      { headers: { "Cache-Control": "no-store" } }
    );
  }
  return NextResponse.json(
    { status: "ready", retry_after_sec: 0 },
    { headers: { "Cache-Control": "no-store" } }
  );
}

export async function POST() {
  const remaining = getRemainingCooldownSec();
  if (remaining > 0) {
    return NextResponse.json(
      {
        status: "cooldown",
        retry_after_sec: remaining,
        message: `Recently refreshed. Try again in ${remaining}s.`,
      },
      { status: 429, headers: { "Cache-Control": "no-store" } }
    );
  }

  const token = process.env.GITHUB_TOKEN?.trim();
  const repo = process.env.GITHUB_REPO?.trim();
  const branch = process.env.GITHUB_BRANCH?.trim() || "main";

  if (!token || !repo) {
    return NextResponse.json(
      {
        status: "local_mode",
        message:
          "Local mode: reloaded snapshot from disk. Configure GITHUB_TOKEN & GITHUB_REPO on Vercel to trigger remote syncs.",
      },
      { status: 200, headers: { "Cache-Control": "no-store" } }
    );
  }

  try {
    const dispatchUrl = `https://api.github.com/repos/${repo}/actions/workflows/sync_rrg.yml/dispatches`;
    const ghRes = await fetch(dispatchUrl, {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${token}`,
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ ref: branch }),
      cache: "no-store",
    });

    if (!ghRes.ok) {
      return NextResponse.json(
        {
          status: "error",
          message: `GitHub workflow dispatch failed (HTTP ${ghRes.status}).`,
        },
        { status: 502, headers: { "Cache-Control": "no-store" } }
      );
    }

    lastTriggeredAtMs = Date.now();
    return NextResponse.json(
      {
        status: "triggered",
        message: "Live NSE/yfinance sync started. Fresh snapshot will land in ~2 minutes.",
      },
      { status: 202, headers: { "Cache-Control": "no-store" } }
    );
  } catch {
    return NextResponse.json(
      {
        status: "error",
        message: "Unable to reach GitHub Actions API.",
      },
      { status: 502, headers: { "Cache-Control": "no-store" } }
    );
  }
}
