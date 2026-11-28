"use client";

import { useEffect, useMemo, useRef } from "react";
import * as echarts from "echarts";
import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { formatDisplayDate } from "../lib/rrgHelpers";

export default function RRGChart({
  sectors,
  allBenchmarkSectors,
  dates,
  frameIndex,
  onFrameChange,
  isPlaying,
  onTogglePlay,
  playbackSpeed,
  onToggleSpeed,
  theme,
  hoveredSectorId,
  onHoverSector,
  onSelectSector,
  benchmarkName,
  timeframe,
}) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);

  // Compute symmetric bounds locked across all frames of the active benchmark/timeframe
  const bounds = useMemo(() => {
    let maxDx = 2.0;
    let maxDy = 2.0;
    for (const s of allBenchmarkSectors) {
      for (const pt of s.trail || []) {
        maxDx = Math.max(maxDx, Math.abs(pt.rs_ratio - 100));
        maxDy = Math.max(maxDy, Math.abs(pt.rs_momentum - 100));
      }
    }
    const padX = Math.max(2.5, Math.ceil((maxDx + 0.5) * 2) / 2);
    const padY = Math.max(2.5, Math.ceil((maxDy + 0.5) * 2) / 2);
    return {
      minX: Number((100 - padX).toFixed(1)),
      maxX: Number((100 + padX).toFixed(1)),
      minY: Number((100 - padY).toFixed(1)),
      maxY: Number((100 + padY).toFixed(1)),
    };
  }, [allBenchmarkSectors]);

  // Initialize ECharts and ResizeObserver once
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return undefined;

    const chart = echarts.init(el, null, { renderer: "canvas" });
    chartRef.current = chart;

    const observer = new ResizeObserver(() => {
      chart.resize();
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  // Bind click & hover events
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return undefined;

    const handleClick = (params) => {
      if (params?.data?.sectorId) {
        onSelectSector(params.data.sectorId);
      } else if (params?.seriesId) {
        const sid = String(params.seriesId).replace(/^(trail|head)-/, "");
        if (sid) onSelectSector(sid);
      }
    };

    const handleMouseOver = (params) => {
      const sid = params?.data?.sectorId || String(params?.seriesId || "").replace(/^(trail|head)-/, "");
      if (sid) onHoverSector(sid);
    };

    const handleMouseOut = () => {
      onHoverSector(null);
    };

    chart.on("click", handleClick);
    chart.on("mouseover", handleMouseOver);
    chart.on("mouseout", handleMouseOut);

    return () => {
      chart.off("click", handleClick);
      chart.off("mouseover", handleMouseOver);
      chart.off("mouseout", handleMouseOut);
    };
  }, [onHoverSector, onSelectSector]);

  // Update ECharts options whenever data, frame, hover, or theme changes
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;

    const isDark = theme === "dark";
    const axisColor = isDark ? "#334155" : "#CBD5E1";
    const gridColor = isDark ? "rgba(148, 163, 184, 0.08)" : "rgba(15, 23, 42, 0.06)";
    const labelColor = isDark ? "#94A3B8" : "#475569";
    const textPrimary = isDark ? "#E5E7EB" : "#0F172A";
    const tooltipBg = isDark ? "#13171D" : "#FFFFFF";
    const tooltipBorder = isDark ? "#222831" : "#E2E8F0";

    const series = [];

    // Quadrant background zones via first helper series markArea
    series.push({
      id: "quadrant-bg",
      type: "scatter",
      data: [],
      silent: true,
      markLine: {
        silent: true,
        symbol: "none",
        lineStyle: {
          color: isDark ? "#475569" : "#94A3B8",
          type: "dashed",
          width: 1.2,
        },
        label: { show: false },
        data: [{ xAxis: 100 }, { yAxis: 100 }],
      },
      markArea: {
        silent: true,
        data: [
          [
            { xAxis: 100, yAxis: 100, itemStyle: { color: "rgba(16, 185, 129, 0.05)" } },
            { xAxis: bounds.maxX, yAxis: bounds.maxY },
          ],
          [
            { xAxis: bounds.minX, yAxis: 100, itemStyle: { color: "rgba(59, 130, 246, 0.05)" } },
            { xAxis: 100, yAxis: bounds.maxY },
          ],
          [
            { xAxis: 100, yAxis: bounds.minY, itemStyle: { color: "rgba(217, 119, 6, 0.05)" } },
            { xAxis: bounds.maxX, yAxis: 100 },
          ],
          [
            { xAxis: bounds.minX, yAxis: bounds.minY, itemStyle: { color: "rgba(239, 68, 68, 0.05)" } },
            { xAxis: 100, yAxis: 100 },
          ],
        ],
      },
    });

    for (const s of sectors) {
      const isDimmed = Boolean(hoveredSectorId && hoveredSectorId !== s.id);
      const isFocused = hoveredSectorId === s.id;
      const trail = s.activeTrail || [];
      const lineCoords = trail.map((pt, idx) => ({
        value: [pt.rs_ratio, pt.rs_momentum],
        sectorId: s.id,
        symbolSize: idx === trail.length - 1 ? 0 : 3 + Math.round((idx / Math.max(trail.length, 1)) * 3),
        itemStyle: {
          color: s.color,
          opacity: isDimmed ? 0.1 : 0.25 + (idx / Math.max(trail.length, 1)) * 0.55,
        },
      }));

      series.push({
        id: `trail-${s.id}`,
        name: s.name,
        type: "line",
        data: lineCoords,
        showSymbol: trail.length > 1,
        smooth: 0.2,
        lineStyle: {
          color: s.color,
          width: isFocused ? 2.6 : 1.6,
          opacity: isDimmed ? 0.12 : isFocused ? 1 : 0.78,
        },
        emphasis: { disabled: true },
        z: isFocused ? 12 : 4,
      });

      series.push({
        id: `head-${s.id}`,
        name: s.name,
        type: "scatter",
        data: [
          {
            value: [s.activeX, s.activeY],
            sectorId: s.id,
            sectorPayload: s,
          },
        ],
        symbolSize: isFocused ? 12 : 9,
        itemStyle: {
          color: s.color,
          borderColor: isDark ? "#0B0E11" : "#FFFFFF",
          borderWidth: 1.5,
          opacity: isDimmed ? 0.16 : 1,
        },
        label: {
          show: true,
          formatter: s.name.replace(/^NIFTY\s+/i, ""),
          position: "top",
          distance: 4,
          fontSize: 10,
          fontWeight: isFocused ? 700 : 500,
          fontFamily: "var(--font-sans), sans-serif",
          color: isDimmed ? (isDark ? "rgba(148,163,184,0.2)" : "rgba(71,85,105,0.2)") : textPrimary,
        },
        z: isFocused ? 15 : 6,
      });
    }

    const option = {
      animation: false,
      grid: {
        left: 52,
        right: 26,
        top: 28,
        bottom: 42,
      },
      xAxis: {
        type: "value",
        name: "JdK RS-Ratio",
        nameLocation: "middle",
        nameGap: 26,
        nameTextStyle: { color: labelColor, fontSize: 11, fontWeight: 600 },
        min: bounds.minX,
        max: bounds.maxX,
        axisLine: { lineStyle: { color: axisColor } },
        axisLabel: {
          color: labelColor,
          fontSize: 10,
          fontFamily: "var(--font-mono), monospace",
          formatter: (val) => val.toFixed(1),
        },
        splitLine: { lineStyle: { color: gridColor } },
      },
      yAxis: {
        type: "value",
        name: "JdK RS-Momentum",
        nameLocation: "middle",
        nameGap: 36,
        nameTextStyle: { color: labelColor, fontSize: 11, fontWeight: 600 },
        min: bounds.minY,
        max: bounds.maxY,
        axisLine: { lineStyle: { color: axisColor } },
        axisLabel: {
          color: labelColor,
          fontSize: 10,
          fontFamily: "var(--font-mono), monospace",
          formatter: (val) => val.toFixed(1),
        },
        splitLine: { lineStyle: { color: gridColor } },
      },
      labelLayout: { hideOverlap: true },
      tooltip: {
        trigger: "item",
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: textPrimary, fontSize: 12 },
        formatter: (params) => {
          const s = params?.data?.sectorPayload || sectors.find((item) => item.id === params?.data?.sectorId);
          if (!s) return "";
          const chgSign = s.day_chg_pct >= 0 ? "+" : "";
          const chgColor = s.day_chg_pct >= 0 ? "#10B981" : "#EF4444";
          return `
            <div style="min-width:210px;font-family:var(--font-sans),sans-serif;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px;">
                <strong style="font-size:12px;">${s.name}</strong>
                <span style="font-size:10px;padding:1px 6px;border-radius:3px;border:1px solid ${tooltipBorder};">${s.activeQuadrant}</span>
              </div>
              <div style="font-size:11px;color:${labelColor};margin-bottom:6px;">${s.macro_theme}</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;font-family:var(--font-mono),monospace;font-size:11px;font-variant-numeric:tabular-nums;">
                <span style="color:${labelColor};">RS-Ratio</span><span style="text-align:right;">${s.activeX.toFixed(2)}</span>
                <span style="color:${labelColor};">RS-Mom</span><span style="text-align:right;">${s.activeY.toFixed(2)}</span>
                <span style="color:${labelColor};">Heading</span><span style="text-align:right;">${s.activeHeading.toFixed(1)}°</span>
                <span style="color:${labelColor};">Velocity</span><span style="text-align:right;">${s.activeVelocity.toFixed(3)}</span>
                <span style="color:${labelColor};">Close</span><span style="text-align:right;">${Number(s.latest_close).toLocaleString("en-IN")}</span>
                <span style="color:${labelColor};">Day Chg</span><span style="text-align:right;color:${chgColor};">${chgSign}${s.day_chg_pct.toFixed(2)}%</span>
              </div>
            </div>
          `;
        },
      },
      graphic: [
        {
          type: "text",
          left: 64,
          top: 38,
          style: { text: "IMPROVING", fill: "rgba(59,130,246,0.48)", font: "600 11px var(--font-sans), sans-serif" },
          silent: true,
        },
        {
          type: "text",
          right: 38,
          top: 38,
          style: { text: "LEADING", fill: "rgba(16,185,129,0.52)", font: "600 11px var(--font-sans), sans-serif" },
          silent: true,
        },
        {
          type: "text",
          left: 64,
          bottom: 54,
          style: { text: "LAGGING", fill: "rgba(239,68,68,0.48)", font: "600 11px var(--font-sans), sans-serif" },
          silent: true,
        },
        {
          type: "text",
          right: 38,
          bottom: 54,
          style: { text: "WEAKENING", fill: "rgba(217,119,6,0.52)", font: "600 11px var(--font-sans), sans-serif" },
          silent: true,
        },
      ],
      series,
    };

    chart.setOption(option, { notMerge: true });
  }, [bounds, hoveredSectorId, sectors, theme]);

  const maxFrame = Math.max(dates.length - 1, 0);
  const activeDateLabel = formatDisplayDate(dates[frameIndex] || dates[maxFrame]);

  return (
    <section id="rotation-map" className="panel chart-section">
      <div className="chart-header">
        <div>
          <div className="chart-title">
            Relative Rotation Graph — {benchmarkName} ({timeframe === "daily" ? "Daily" : "Weekly"})
          </div>
          <div className="chart-subtitle">
            Centered at (100, 100) · Showing {sectors.length} sectors · Click any node to inspect constituents
          </div>
        </div>
        <div className="timestamp-pill tabular-nums">{activeDateLabel}</div>
      </div>

      <div ref={containerRef} className="chart-canvas-wrap" />

      <div className="playback-bar">
        <div className="control-group">
          <button
            type="button"
            className="btn btn-icon"
            onClick={() => onFrameChange(Math.max(0, frameIndex - 1))}
            disabled={frameIndex <= 0}
            aria-label="Step back"
          >
            <SkipBack size={14} />
          </button>

          <button
            type="button"
            className="btn"
            onClick={onTogglePlay}
            aria-label={isPlaying ? "Pause timeline" : "Play timeline"}
          >
            {isPlaying ? <Pause size={14} /> : <Play size={14} />}
            <span>{isPlaying ? "Pause" : "Play"}</span>
          </button>

          <button
            type="button"
            className="btn btn-icon"
            onClick={() => onFrameChange(Math.min(maxFrame, frameIndex + 1))}
            disabled={frameIndex >= maxFrame}
            aria-label="Step forward"
          >
            <SkipForward size={14} />
          </button>

          <button
            type="button"
            className="btn tabular-nums"
            onClick={onToggleSpeed}
            aria-label="Toggle playback speed"
          >
            {playbackSpeed}x
          </button>
        </div>

        <input
          type="range"
          min={0}
          max={maxFrame}
          value={frameIndex}
          onChange={(e) => onFrameChange(Number(e.target.value))}
          className="scrubber"
          aria-label="Timeline date scrubber"
        />

        <span className="tabular-nums" style={{ fontSize: 12, color: "var(--text-secondary)", minWidth: 96, textAlign: "right" }}>
          {activeDateLabel}
        </span>
      </div>
    </section>
  );
}
