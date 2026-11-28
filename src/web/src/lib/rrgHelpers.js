export const QUADRANT_META = {
  Leading: { color: "#10B981", bg: "rgba(16, 185, 129, 0.08)" },
  Improving: { color: "#3B82F6", bg: "rgba(59, 130, 246, 0.08)" },
  Weakening: { color: "#D97706", bg: "rgba(217, 119, 6, 0.08)" },
  Lagging: { color: "#EF4444", bg: "rgba(239, 68, 68, 0.08)" },
};

export function classifyQuadrant(x, y) {
  if (x >= 100 && y >= 100) return "Leading";
  if (x >= 100 && y < 100) return "Weakening";
  if (x < 100 && y < 100) return "Lagging";
  return "Improving";
}

export function computeHeadingAndVelocity(trail) {
  if (!trail || trail.length < 2) {
    return { heading: 0, velocity: 0 };
  }
  const prev = trail[trail.length - 2];
  const curr = trail[trail.length - 1];
  const dx = curr.rs_ratio - prev.rs_ratio;
  const dy = curr.rs_momentum - prev.rs_momentum;
  const deg = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
  const velocity = Math.hypot(dx, dy);
  return {
    heading: Number(deg.toFixed(1)),
    velocity: Number(velocity.toFixed(3)),
  };
}

export function sliceSectorAtFrame(sector, frameIndex, tailLength) {
  const trail = sector.trail || [];
  if (trail.length === 0) {
    return {
      ...sector,
      activeTrail: [],
      activeX: sector.rs_ratio,
      activeY: sector.rs_momentum,
      activeQuadrant: sector.quadrant,
      activeHeading: sector.heading_angle,
      activeVelocity: sector.velocity,
    };
  }
  const clampedIdx = Math.min(Math.max(frameIndex, 0), trail.length - 1);
  const startIdx = Math.max(0, clampedIdx - tailLength + 1);
  const activeTrail = trail.slice(startIdx, clampedIdx + 1);
  const head = activeTrail[activeTrail.length - 1];
  const { heading, velocity } = computeHeadingAndVelocity(activeTrail);
  return {
    ...sector,
    activeTrail,
    activeX: head.rs_ratio,
    activeY: head.rs_momentum,
    activeQuadrant: classifyQuadrant(head.rs_ratio, head.rs_momentum),
    activeHeading: heading,
    activeVelocity: velocity,
  };
}

export function formatDisplayDate(isoDate) {
  if (!isoDate) return "—";
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatSourceLabel(rawSource) {
  if (rawSource === "nse") return "NSE";
  if (rawSource === "yfinance_index") return "Yahoo Index";
  if (rawSource === "constituent_proxy") return "Constituent Proxy";
  return "Unavailable";
}
