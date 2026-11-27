import React from "react";
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { BeatTiming, CaptionChunk, ScienceShortProps } from "./types";
import {
  DishwasherThreeStage,
  project3DToScreen,
} from "./DishwasherThreeStage";

export interface CutawayShortProps extends ScienceShortProps {
  renderMode?: "threejs" | "blender";
  blenderVideoFile?: string;
}

function findActiveBeat(
  beats: BeatTiming[],
  timeSec: number
): BeatTiming | null {
  for (const b of beats) {
    if (timeSec >= b.start && timeSec < b.end) {
      return b;
    }
  }
  return beats.length > 0 ? beats[beats.length - 1] : null;
}

function findActiveChunk(
  chunks: CaptionChunk[],
  timeSec: number
): CaptionChunk | null {
  for (const c of chunks) {
    if (timeSec >= c.start - 0.04 && timeSec <= c.end + 0.14) {
      return c;
    }
  }
  return null;
}

interface CalloutDef {
  id: string;
  label: string;
  sublabel: string;
  color: string;
  startSec: number;
  endSec: number;
  worldAnchor: [number, number, number];
  offsetPx: [number, number];
}

const CALLOUTS: CalloutDef[] = [
  {
    id: "resin",
    label: "SOFTENER BEADS",
    sublabel: "RESIN SOFTENER",
    color: "#D97706",
    startSec: 0.75,
    endSec: 3.38,
    worldAnchor: [0.64, -1.68, 0.38],
    offsetPx: [-35, -110],
  },
  {
    id: "cutaway_shell",
    label: "SECTIONED TUB",
    sublabel: "CUTAWAY TUB",
    color: "#2979B5",
    startSec: 0.55,
    endSec: 3.38,
    worldAnchor: [-0.72, 0.35, 0.15],
    offsetPx: [-135, -90],
  },
  {
    id: "spray_arm",
    label: "SPRAY ARM",
    sublabel: "SELF-SPINNING ARM",
    color: "#2979B5",
    startSec: 3.42,
    endSec: 10.9,
    worldAnchor: [0.15, -0.42, 0.25],
    offsetPx: [175, -75],
  },
  {
    id: "wash_pump",
    label: "FEED PUMP",
    sublabel: "CIRCULATION PUMP",
    color: "#2979B5",
    startSec: 3.38,
    endSec: 10.9,
    worldAnchor: [-0.68, -1.62, 0.28],
    offsetPx: [-155, 85],
  },
  {
    id: "sump_filter",
    label: "RETURN FILTER",
    sublabel: "SUMP FILTER LOOP",
    color: "#0D9488",
    startSec: 6.95,
    endSec: 11.0,
    worldAnchor: [-0.15, -0.82, 0.18],
    offsetPx: [-175, -55],
  },
];

export const CutawayShort: React.FC<CutawayShortProps> = ({
  totalDuration,
  beats,
  captions,
  renderMode = "threejs",
  blenderVideoFile = "current/blender_raw.mp4",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const timeSec = frame / fps;

  const activeBeat = findActiveBeat(beats, timeSec);
  const activeChunk = findActiveChunk(captions, timeSec);

  const progressRatio = Math.min(
    1,
    Math.max(0, frame / Math.max(1, durationInFrames - 1))
  );

  // Project 3D Flow Loop points for Beat 2 & Beat 3 Yellow Directional Arrows (like toilet_041.png)
  const ptPump = project3DToScreen([-0.68, -1.62, 0.08], timeSec);
  const ptArm = project3DToScreen([0.0, -0.44, 0.02], timeSec);
  const ptFilter = project3DToScreen([-0.15, -0.78, 0.08], timeSec);
  const ptPlates = project3DToScreen([0.0, 0.28, 0.05], timeSec);

  const showUpFlowArrow = timeSec >= 3.55;
  const showReturnArrows = timeSec >= 7.05;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#DCD3C0",
        fontFamily: "'Segoe UI', 'Inter', 'Helvetica Neue', Arial, sans-serif",
        overflow: "hidden",
      }}
    >
      {/* LAYER 1: 3D Cutaway Viewport (Pipeline A = Pure Three.js | Pipeline B = Blender 5.2 LTS Video) */}
      <AbsoluteFill>
        {renderMode === "threejs" ? (
          <DishwasherThreeStage timeSec={timeSec} />
        ) : (
          <OffthreadVideo
            src={staticFile(blenderVideoFile)}
            muted
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
            }}
          />
        )}
      </AbsoluteFill>

      {/* LAYER 2: Causal Yellow Flow Arrows with Dark Outlines (Hat Dau Tri Thuc signature) */}
      <svg
        width={1080}
        height={1920}
        viewBox="0 0 1080 1920"
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          zIndex: 32,
          pointerEvents: "none",
        }}
      >
        <defs>
          <marker
            id="yellowArrowHead"
            markerWidth="12"
            markerHeight="12"
            refX="8"
            refY="6"
            orient="auto"
          >
            <path
              d="M 1 1 L 10 6 L 1 11 z"
              fill="#FBBF24"
              stroke="#181A1F"
              strokeWidth="1.8"
            />
          </marker>
        </defs>

        {showUpFlowArrow ? (
          <g>
            {/* Dark outline backing path: Pump -> Spray Arm */}
            <path
              d={`M ${ptPump.x + 28} ${ptPump.y - 12} Q ${ptPump.x + 95} ${(ptPump.y + ptArm.y) * 0.5} ${ptArm.x - 16} ${ptArm.y + 22}`}
              fill="none"
              stroke="#181A1F"
              strokeWidth="13"
              strokeLinecap="round"
            />
            <path
              d={`M ${ptPump.x + 28} ${ptPump.y - 12} Q ${ptPump.x + 95} ${(ptPump.y + ptArm.y) * 0.5} ${ptArm.x - 16} ${ptArm.y + 22}`}
              fill="none"
              stroke="#FBBF24"
              strokeWidth="8"
              strokeLinecap="round"
              markerEnd="url(#yellowArrowHead)"
            />
          </g>
        ) : null}

        {showReturnArrows ? (
          <g>
            {/* Falling water arrow: Plates -> Sump Filter */}
            <path
              d={`M ${ptPlates.x - 95} ${ptPlates.y + 30} L ${ptFilter.x - 24} ${ptFilter.y - 26}`}
              fill="none"
              stroke="#181A1F"
              strokeWidth="13"
              strokeLinecap="round"
            />
            <path
              d={`M ${ptPlates.x - 95} ${ptPlates.y + 30} L ${ptFilter.x - 24} ${ptFilter.y - 26}`}
              fill="none"
              stroke="#FBBF24"
              strokeWidth="8"
              strokeLinecap="round"
              markerEnd="url(#yellowArrowHead)"
            />

            {/* Return pipe arrow: Sump Filter -> Pump Intake */}
            <path
              d={`M ${ptFilter.x - 10} ${ptFilter.y + 26} Q ${ptFilter.x - 55} ${(ptFilter.y + ptPump.y) * 0.52} ${ptPump.x + 12} ${ptPump.y - 22}`}
              fill="none"
              stroke="#181A1F"
              strokeWidth="13"
              strokeLinecap="round"
            />
            <path
              d={`M ${ptFilter.x - 10} ${ptFilter.y + 26} Q ${ptFilter.x - 55} ${(ptFilter.y + ptPump.y) * 0.52} ${ptPump.x + 12} ${ptPump.y - 22}`}
              fill="none"
              stroke="#FBBF24"
              strokeWidth="8"
              strokeLinecap="round"
              markerEnd="url(#yellowArrowHead)"
            />
          </g>
        ) : null}
      </svg>

      {/* LAYER 3: 2D Floating Technical Callout Pills ("SPRAY ARM", "FEED PUMP", "RETURN FILTER") */}
      {CALLOUTS.map((c) => {
        if (timeSec < c.startSec || timeSec > c.endSec) return null;
        const localFrame = Math.max(0, Math.round((timeSec - c.startSec) * fps));
        const enter = spring({
          frame: localFrame,
          fps,
          config: { damping: 16, stiffness: 220 },
        });
        const anchor2D = project3DToScreen(c.worldAnchor, timeSec);
        const maxRightPx = anchor2D.y + c.offsetPx[1] > 780 ? 745 : 830;
        const pillX = Math.max(
          175,
          Math.min(maxRightPx, anchor2D.x + c.offsetPx[0])
        );
        const pillY = Math.max(
          360,
          Math.min(1420, anchor2D.y + c.offsetPx[1])
        );

        return (
          <React.Fragment key={c.id}>
            {/* Crisp leader line & anchor dot connecting 2D pill to 3D mechanism */}
            <svg
              width={1080}
              height={1920}
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                zIndex: 38,
                pointerEvents: "none",
                opacity: enter,
              }}
            >
              <line
                x1={anchor2D.x}
                y1={anchor2D.y}
                x2={pillX}
                y2={pillY}
                stroke="#181A1F"
                strokeWidth={5}
              />
              <line
                x1={anchor2D.x}
                y1={anchor2D.y}
                x2={pillX}
                y2={pillY}
                stroke="#FFFFFF"
                strokeWidth={2.5}
              />
              <circle
                cx={anchor2D.x}
                cy={anchor2D.y}
                r={7}
                fill="#FBBF24"
                stroke="#181A1F"
                strokeWidth={2.5}
              />
            </svg>

            <div
              style={{
                position: "absolute",
                left: pillX,
                top: pillY,
                transform: `translate(-50%, -50%) scale(${interpolate(
                  enter,
                  [0, 1],
                  [0.82, 1.0]
                )})`,
                opacity: enter,
                zIndex: 40,
                backgroundColor: c.color,
                border: "3px solid #181A1F",
                borderRadius: 10,
                padding: "8px 18px",
                boxShadow: "0 8px 18px rgba(0, 0, 0, 0.35)",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                pointerEvents: "none",
              }}
            >
              <span
                style={{
                  color: "#FFFFFF",
                  fontSize: 28,
                  fontWeight: 900,
                  letterSpacing: "0.04em",
                  lineHeight: 1.1,
                  textShadow: "0 2px 4px rgba(0,0,0,0.45)",
                  whiteSpace: "nowrap",
                }}
              >
                {c.label}
              </span>
              <span
                style={{
                  color: "#E0F2FE",
                  fontSize: 15,
                  fontWeight: 800,
                  letterSpacing: "0.06em",
                  lineHeight: 1.15,
                  whiteSpace: "nowrap",
                }}
              >
                {c.sublabel}
              </span>
            </div>
          </React.Fragment>
        );
      })}

      {/* LAYER 4: Top-Center White-With-Black-Outline Phrase Subtitles (y ≈ 13%, Hat Dau Tri Thuc style) */}
      <div
        style={{
          position: "absolute",
          top: 228,
          left: 64,
          right: 64,
          height: 110,
          zIndex: 52,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          pointerEvents: "none",
        }}
      >
        {activeChunk ? (
          <span
            style={{
              color: "#FFFFFF",
              fontSize: 52,
              fontWeight: 900,
              letterSpacing: "-0.01em",
              lineHeight: 1.15,
              textAlign: "center",
              WebkitTextStroke: "11px #14171F",
              paintOrder: "stroke fill",
              textShadow: "0 6px 16px rgba(0, 0, 0, 0.45)",
            }}
          >
            {activeChunk.text}
          </span>
        ) : null}
      </div>

      {/* LAYER 5: Mandatory Fixed Top-Left ODDLAW Brand Signature (top: 124px, left: 64px) + Pipeline Mode Badge */}
      <div
        style={{
          position: "absolute",
          top: 124,
          left: 64,
          right: 64,
          zIndex: 60,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "12px 24px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.88)",
            border: "2px solid rgba(56, 189, 248, 0.55)",
            boxShadow: "0 8px 24px rgba(0, 0, 0, 0.35)",
          }}
        >
          <div
            style={{
              width: 11,
              height: 11,
              borderRadius: 999,
              backgroundColor: "#38BDF8",
              boxShadow: "0 0 14px #38BDF8",
            }}
          />
          <span
            style={{
              fontSize: 25,
              fontWeight: 900,
              letterSpacing: "0.14em",
              lineHeight: 1,
            }}
          >
            <span style={{ color: "#F8FAFC" }}>ODD</span>
            <span style={{ color: "#38BDF8" }}>LAW</span>
          </span>
        </div>

        <div
          style={{
            padding: "11px 20px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.86)",
            border: "2px solid rgba(251, 191, 36, 0.55)",
            boxShadow: "0 8px 20px rgba(0, 0, 0, 0.30)",
          }}
        >
          <span
            style={{
              color: "#FBBF24",
              fontSize: 20,
              fontWeight: 800,
              letterSpacing: "0.06em",
            }}
          >
            {renderMode === "threejs"
              ? "PIPELINE A · THREE.JS"
              : "PIPELINE B · BLENDER 5.2"}
            {activeBeat ? ` · ${activeBeat.chapter_label.toUpperCase()}` : ""}
          </span>
        </div>
      </div>

      {/* LAYER 6: Subtle Bottom-Center Handle Watermark (like hatdautrithuc) + Safe-Zone Progress Bar */}
      <div
        style={{
          position: "absolute",
          top: 1465,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          zIndex: 45,
          pointerEvents: "none",
        }}
      >
        <span
          style={{
            color: "rgba(255, 255, 255, 0.78)",
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "0.06em",
            textShadow: "0 2px 6px rgba(0, 0, 0, 0.65)",
          }}
        >
          oddlaw
        </span>
      </div>

      <div
        style={{
          position: "absolute",
          top: 1516,
          left: 68,
          width: 840,
          height: 6,
          borderRadius: 999,
          backgroundColor: "rgba(15, 23, 42, 0.28)",
          overflow: "hidden",
          zIndex: 50,
        }}
      >
        <div
          style={{
            width: `${progressRatio * 100}%`,
            height: "100%",
            borderRadius: 999,
            background:
              "linear-gradient(90deg, #2979B5 0%, #38BDF8 55%, #FBBF24 100%)",
          }}
        />
      </div>

      {/* Audio Layer 1: Primary Narration */}
      <Audio src={staticFile("current/narration.wav")} volume={1.0} />

      {/* Audio Layer 2: Ducked Ambient Pad */}
      <Audio
        src={staticFile("current/ambient_pad.wav")}
        volume={(f) => {
          const sec = f / fps;
          return interpolate(
            sec,
            [Math.max(0, totalDuration - 1.0), totalDuration],
            [0.09, 0.0],
            { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
          );
        }}
      />

      {/* Audio Layer 3: Beat-Synchronized SFX */}
      {beats.map((b) => {
        if (!b.sfx) return null;
        const startFrame = Math.max(0, Math.round(b.start * fps));
        return (
          <Sequence
            key={`sfx-${b.id}`}
            from={startFrame}
            durationInFrames={45}
          >
            <Audio src={staticFile(`current/${b.sfx}.wav`)} volume={0.28} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
