import React from "react";
import {
  AbsoluteFill,
  OffthreadVideo,
  Sequence,
  staticFile,
} from "remotion";

export type AIDocumentaryShortProps = {
  videoSrc: string;
  sourceFps: number;
  startMs: number;
  endMs: number;
};

export const AIDocumentaryShort: React.FC<AIDocumentaryShortProps> = ({
  videoSrc,
  sourceFps,
  startMs,
  endMs,
}) => {
  const startFrame = Math.floor((startMs / 1000) * sourceFps);
  const endFrame = Math.ceil((endMs / 1000) * sourceFps);
  const duration = Math.max(1, Math.ceil(((endMs - startMs) / 1000) * 30));

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <Sequence from={0} durationInFrames={duration}>
        <AbsoluteFill style={{ overflow: "hidden" }}>
          <OffthreadVideo
            src={staticFile(videoSrc)}
            startFrom={startFrame}
            endAt={endFrame}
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
              startFrom={startFrame}
              endAt={endFrame}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "contain",
              }}
            />
          </AbsoluteFill>
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};
