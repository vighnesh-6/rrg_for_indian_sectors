"use client";

import { Search, X } from "lucide-react";

export default function ControlBar({
  benchmarks,
  selectedBenchmark,
  onBenchmarkChange,
  timeframe,
  onTimeframeChange,
  tailLength,
  maxTailLength,
  onTailLengthChange,
  themes,
  selectedTheme,
  onThemeChange,
  totalSectorCount,
  themeCounts,
  searchQuery,
  onSearchChange,
}) {
  return (
    <section className="panel control-bar" aria-label="Dashboard controls">
      <div className="control-row">
        <div className="control-group">
          <span className="control-label">Benchmark</span>
          <div className="segmented" role="group" aria-label="Benchmark selector">
            {benchmarks.map((bench) => (
              <button
                key={bench}
                type="button"
                className={`seg-btn ${selectedBenchmark === bench ? "active" : ""}`}
                onClick={() => onBenchmarkChange(bench)}
              >
                {bench}
              </button>
            ))}
          </div>
        </div>

        <div className="control-group">
          <span className="control-label">Timeframe</span>
          <div className="segmented" role="group" aria-label="Timeframe toggle">
            <button
              type="button"
              className={`seg-btn ${timeframe === "daily" ? "active" : ""}`}
              onClick={() => onTimeframeChange("daily")}
            >
              Daily · 45D
            </button>
            <button
              type="button"
              className={`seg-btn ${timeframe === "weekly" ? "active" : ""}`}
              onClick={() => onTimeframeChange("weekly")}
            >
              Weekly · 12W
            </button>
          </div>

          <div className="tail-control">
            <span className="control-label">Tail</span>
            <input
              type="range"
              min={1}
              max={maxTailLength}
              value={tailLength}
              onChange={(e) => onTailLengthChange(Number(e.target.value))}
              className="range-input"
              aria-label="Tail length"
            />
            <span className="tabular-nums" style={{ fontSize: 12, minWidth: 34 }}>
              {tailLength}
              {timeframe === "daily" ? "D" : "W"}
            </span>
          </div>
        </div>
      </div>

      <div className="control-row">
        <div className="theme-pills" role="group" aria-label="Macro theme filter">
          <button
            type="button"
            className={`pill-btn ${selectedTheme === "ALL" ? "active" : ""}`}
            onClick={() => onThemeChange("ALL")}
          >
            All ({totalSectorCount})
          </button>
          {themes.map((theme) => (
            <button
              key={theme}
              type="button"
              className={`pill-btn ${selectedTheme === theme ? "active" : ""}`}
              onClick={() => onThemeChange(theme)}
            >
              {theme} ({themeCounts[theme] || 0})
            </button>
          ))}
        </div>

        <div className="search-box">
          <Search size={14} className="search-icon" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Filter sectors..."
            className="search-input"
            aria-label="Filter sectors"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              aria-label="Clear search"
              style={{
                position: "absolute",
                right: 6,
                background: "none",
                border: "none",
                color: "var(--text-muted)",
                cursor: "pointer",
                display: "flex",
              }}
            >
              <X size={13} />
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
