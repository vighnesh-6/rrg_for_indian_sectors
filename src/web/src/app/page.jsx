"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Moon, RefreshCw, Sun } from "lucide-react";
import ControlBar from "../components/ControlBar";
import QuadrantCards from "../components/QuadrantCards";
import RRGChart from "../components/RRGChart";
import SectorDrawer from "../components/SectorDrawer";
import { sliceSectorAtFrame } from "../lib/rrgHelpers";

export default function DashboardPage() {
  const [snapshot, setSnapshot] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshStatus, setRefreshStatus] = useState("");
  const [isRefreshing, setIsRefreshing] = useState(false);

  const [theme, setTheme] = useState("light");
  const [selectedBenchmark, setSelectedBenchmark] = useState("NIFTY 50");
  const [timeframe, setTimeframe] = useState("daily");
  const [tailLength, setTailLength] = useState(8);
  const [selectedTheme, setSelectedTheme] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [frameIndex, setFrameIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [hoveredSectorId, setHoveredSectorId] = useState(null);
  const [selectedSectorId, setSelectedSectorId] = useState(null);

  // Sync theme state with DOM attribute set by layout script
  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    setTheme(current);
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("rrg-theme", next);
    } catch {
      // Ignore storage errors
    }
  };

  const loadSnapshot = useCallback(async () => {
    try {
      const res = await fetch("/api/snapshot", { cache: "no-store" });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const payload = await res.json();
      setSnapshot(payload);
      setError(null);
      return payload;
    } catch (err) {
      setError(err?.message || "Failed to load snapshot");
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSnapshot();
  }, [loadSnapshot]);

  const rawBenchmarkSectors = useMemo(() => {
    return snapshot?.data?.[selectedBenchmark]?.[timeframe] || [];
  }, [snapshot, selectedBenchmark, timeframe]);

  const activeDates = useMemo(() => {
    const firstTrail = rawBenchmarkSectors[0]?.trail;
    if (firstTrail && firstTrail.length > 0) {
      return firstTrail.map((pt) => pt.date);
    }
    return snapshot?.dates || [];
  }, [rawBenchmarkSectors, snapshot]);

  // Reset timeline frame to latest date when switching benchmark/timeframe or loading snapshot
  useEffect(() => {
    setIsPlaying(false);
    setFrameIndex(Math.max(activeDates.length - 1, 0));
  }, [activeDates.length, selectedBenchmark, timeframe]);

  // Adjust tail length defaults cleanly on timeframe toggle
  const handleTimeframeChange = (nextTf) => {
    setTimeframe(nextTf);
    setTailLength(nextTf === "daily" ? 8 : 6);
  };

  // Playback animation loop
  useEffect(() => {
    if (!isPlaying || activeDates.length <= 1) return undefined;
    const intervalMs = playbackSpeed === 2 ? 150 : 300;
    const timer = setInterval(() => {
      setFrameIndex((prev) => {
        if (prev >= activeDates.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => clearInterval(timer);
  }, [isPlaying, playbackSpeed, activeDates.length]);

  const handleTogglePlay = () => {
    if (activeDates.length <= 1) return;
    if (!isPlaying && frameIndex >= activeDates.length - 1) {
      setFrameIndex(0);
    }
    setIsPlaying((prev) => !prev);
  };

  const handleRefreshData = async () => {
    setIsRefreshing(true);
    setRefreshStatus("Reloading snapshot...");
    try {
      try {
        const refreshRes = await fetch("/api/refresh", { method: "POST" });
        const payload = await refreshRes.json().catch(() => ({}));
        if (payload?.message) {
          setRefreshStatus(payload.message);
        } else if (refreshRes.ok) {
          setRefreshStatus("Sync triggered; snapshot reloaded");
        } else {
          setRefreshStatus("Snapshot reloaded");
        }
      } catch {
        setRefreshStatus("Snapshot reloaded");
      }
      await loadSnapshot();
    } finally {
      setIsRefreshing(false);
      setTimeout(() => setRefreshStatus(""), 5000);
    }
  };

  const { themes, themeCounts } = useMemo(() => {
    const counts = {};
    for (const s of rawBenchmarkSectors) {
      counts[s.macro_theme] = (counts[s.macro_theme] || 0) + 1;
    }
    return { themes: Object.keys(counts), themeCounts: counts };
  }, [rawBenchmarkSectors]);

  const filteredFramedSectors = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return rawBenchmarkSectors
      .filter((s) => {
        if (selectedTheme !== "ALL" && s.macro_theme !== selectedTheme) return false;
        if (q && !s.name.toLowerCase().includes(q) && !s.macro_theme.toLowerCase().includes(q)) {
          return false;
        }
        return true;
      })
      .map((s) => sliceSectorAtFrame(s, frameIndex, tailLength));
  }, [rawBenchmarkSectors, selectedTheme, searchQuery, frameIndex, tailLength]);

  const selectedSector = useMemo(() => {
    if (!selectedSectorId) return null;
    const match = rawBenchmarkSectors.find((s) => s.id === selectedSectorId);
    return match ? sliceSectorAtFrame(match, frameIndex, tailLength) : null;
  }, [selectedSectorId, rawBenchmarkSectors, frameIndex, tailLength]);

  return (
    <>
      <header className="top-header">
        <div className="header-inner">
          <div className="brand-group">
            <h1 className="brand-title">Indian Sector RRG</h1>
            {snapshot?.meta?.updated_at_ist && (
              <span className="timestamp-pill tabular-nums">
                Updated: {snapshot.meta.updated_at_ist}
              </span>
            )}
          </div>

          <div className="header-actions">
            <nav className="nav-links" aria-label="Section navigation">
              <a href="#rotation-map" className="nav-link">
                Rotation Map
              </a>
              <a href="#quadrant-breakdown" className="nav-link">
                Quadrant Breakdown
              </a>
            </nav>

            {refreshStatus && <span className="status-toast">{refreshStatus}</span>}

            <button
              type="button"
              className="btn"
              onClick={handleRefreshData}
              disabled={isRefreshing}
            >
              <RefreshCw size={14} className={isRefreshing ? "spin" : ""} />
              <span>Refresh Data</span>
            </button>

            <button
              type="button"
              className="btn btn-icon"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
          </div>
        </div>
      </header>

      <main className="workspace">
        {loading && (
          <div className="panel" style={{ padding: 32, textAlign: "center", fontSize: 13, color: "var(--text-secondary)" }}>
            Loading Indian Sector RRG snapshot...
          </div>
        )}

        {error && !loading && (
          <div className="panel" style={{ padding: 24, color: "var(--neg)", fontSize: 13 }}>
            Failed to load RRG data: {error}
          </div>
        )}

        {snapshot && !loading && (
          <>
            <ControlBar
              benchmarks={snapshot.meta?.benchmarks || ["NIFTY 50"]}
              selectedBenchmark={selectedBenchmark}
              onBenchmarkChange={setSelectedBenchmark}
              timeframe={timeframe}
              onTimeframeChange={handleTimeframeChange}
              tailLength={tailLength}
              maxTailLength={timeframe === "daily" ? 45 : 12}
              onTailLengthChange={setTailLength}
              themes={themes}
              selectedTheme={selectedTheme}
              onThemeChange={setSelectedTheme}
              totalSectorCount={rawBenchmarkSectors.length}
              themeCounts={themeCounts}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
            />

            <RRGChart
              sectors={filteredFramedSectors}
              allBenchmarkSectors={rawBenchmarkSectors}
              dates={activeDates}
              frameIndex={frameIndex}
              onFrameChange={(idx) => {
                setIsPlaying(false);
                setFrameIndex(idx);
              }}
              isPlaying={isPlaying}
              onTogglePlay={handleTogglePlay}
              playbackSpeed={playbackSpeed}
              onToggleSpeed={() => setPlaybackSpeed((prev) => (prev === 1 ? 2 : 1))}
              theme={theme}
              hoveredSectorId={hoveredSectorId}
              onHoverSector={setHoveredSectorId}
              onSelectSector={setSelectedSectorId}
              benchmarkName={selectedBenchmark}
              timeframe={timeframe}
            />

            <QuadrantCards
              sectors={filteredFramedSectors}
              onHoverSector={setHoveredSectorId}
              onSelectSector={setSelectedSectorId}
            />
          </>
        )}
      </main>

      <SectorDrawer
        sector={selectedSector}
        constituents={selectedSector ? snapshot?.constituents?.[selectedSector.id] : []}
        sourceKey={selectedSector ? snapshot?.meta?.sector_sources?.[selectedSector.id] : ""}
        onClose={() => setSelectedSectorId(null)}
      />
    </>
  );
}
