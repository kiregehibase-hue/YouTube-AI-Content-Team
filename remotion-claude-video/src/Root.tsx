import React from "react";
import { AIDocumentaryShort } from "./AIDocumentaryShort";
import {
  AbsoluteFill,
  Audio,
  Composition,
  OffthreadVideo,
  Sequence,
  staticFile,
  registerRoot,
} from "remotion";

type Segment = {
  src: string;
  startFrame?: number;
  durationInFrames: number;
  label?: string;
};

type LongFormProps = {
  videoSrc: string;
  audioSrc: string;
  segments: Segment[];
  captions: any[];
  bRollOverlays: any[];
  memeOverlays: any[];
  textPopups: any[];
  aiVisuals: any[];
};

type ShortProps = {
  videoSrc: string;
  sourceFps: number;
  startMs: number;
  endMs: number;
  captions: any[];
  hookText: string;
  totalDurationInFrames: number;
};

const LongForm: React.FC<LongFormProps> = ({
  audioSrc,
  segments,
}) => {
  let cursor = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {segments.map((segment, index) => {
        const from = cursor;
        cursor += segment.durationInFrames;

        return (
          <Sequence
            key={index}
            from={from}
            durationInFrames={segment.durationInFrames}
          >
            <OffthreadVideo
              src={staticFile(segment.src)}
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
              }}
            />
          </Sequence>
        );
      })}

      {audioSrc ? <Audio src={staticFile(audioSrc)} /> : null}
    </AbsoluteFill>
  );
};

const Short: React.FC<ShortProps> = ({
  videoSrc,
  sourceFps,
  startMs,
  endMs,
  hookText,
  totalDurationInFrames,
}) => {
  const clipFrames = Math.max(
    1,
    Math.ceil(((endMs - startMs) / 1000) * 30)
  );

  const hookFrames = Math.min(165, clipFrames);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <Sequence from={0} durationInFrames={clipFrames}>
        <AbsoluteFill style={{ overflow: "hidden" }}>
          <OffthreadVideo
            src={staticFile(videoSrc)}
            startFrom={Math.floor((startMs / 1000) * sourceFps)}
            endAt={Math.ceil((endMs / 1000) * sourceFps)}
            muted
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(35px) brightness(0.42)",
              transform: "scale(1.12)",
            }}
          />
          <AbsoluteFill
            style={{
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            <OffthreadVideo
              src={staticFile(videoSrc)}
              startFrom={Math.floor((startMs / 1000) * sourceFps)}
              endAt={Math.ceil((endMs / 1000) * sourceFps)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "contain",
              }}
            />
          </AbsoluteFill>
        </AbsoluteFill>
      </Sequence>

      {hookText ? (
        <Sequence from={0} durationInFrames={hookFrames}>
          <AbsoluteFill
            style={{
              justifyContent: "flex-start",
              alignItems: "center",
              padding: "110px 55px",
              pointerEvents: "none",
            }}
          >
            <div
              style={{
                color: "white",
                fontFamily: "Arial, sans-serif",
                fontSize: 76,
                fontWeight: 900,
                textAlign: "center",
                textShadow: "0 4px 12px rgba(0,0,0,0.9)",
                backgroundColor: "rgba(0,0,0,0.48)",
                padding: "20px 28px",
                borderRadius: 16,
                maxWidth: "95%",
              }}
            >
              {hookText}
            </div>
          </AbsoluteFill>
        </Sequence>
      ) : null}

      {totalDurationInFrames > clipFrames ? (
        <Sequence
          from={clipFrames}
          durationInFrames={totalDurationInFrames - clipFrames}
        >
          <AbsoluteFill
            style={{
              backgroundColor: "#101827",
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            <div
              style={{
                color: "white",
                fontFamily: "Arial, sans-serif",
                fontSize: 68,
                fontWeight: 800,
                textAlign: "center",
                padding: 50,
              }}
            >
              FOLLOW FOR MORE
            </div>
          </AbsoluteFill>
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};

const Root: React.FC = () => {
  const longFormDefaults: LongFormProps = {
    videoSrc: "",
    audioSrc: "",
    segments: [],
    captions: [],
    bRollOverlays: [],
    memeOverlays: [],
    textPopups: [],
    aiVisuals: [],
  };

  const shortDefaults: ShortProps = {
    videoSrc: "",
    startMs: 0,
    endMs: 30000,
    captions: [],
    hookText: "",
    totalDurationInFrames: 1065,
  };

  return (
    <>
      <Composition
        id="AIDocumentaryShort"
        component={AIDocumentaryShort}
        defaultProps={{
          videoSrc: "",
          sourceFps: 60,
          startMs: 0,
          endMs: 30000,
        }}
        durationInFrames={900}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="ReanimalLongForm"
        component={LongForm}
        defaultProps={longFormDefaults}
        durationInFrames={1}
        fps={60}
        width={1920}
        height={1080}
        calculateMetadata={({ props }: any) => {
          const duration = (props.segments || []).reduce(
            (total: number, segment: Segment) =>
              total + Math.max(1, segment.durationInFrames || 1),
            0
          );

          return {
            durationInFrames: Math.max(1, duration),
            fps: 60,
            width: 1920,
            height: 1080,
          };
        }}
      />

      {Array.from({ length: 5 }, (_, index) => (
        <Composition
          key={index}
          id={`ReanimalShort-${index + 1}`}
          component={Short}
          defaultProps={shortDefaults}
          durationInFrames={1065}
          fps={30}
          width={1080}
          height={1920}
          calculateMetadata={({ props }: any) => ({
            durationInFrames: Math.max(
              1,
              props.totalDurationInFrames || 1065
            ),
            fps: 30,
            width: 1080,
            height: 1920,
          })}
        />
      ))}
    </>
  );
};

registerRoot(Root);




