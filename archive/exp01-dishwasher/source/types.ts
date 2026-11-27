import type {VisualBeat} from "./visual-kit/VisualStage";

export interface BeatTiming {
  id: string;
  index: number;
  chapter_label: string;
  start: number;
  end: number;
  duration: number;
  speech_duration: number;
  spoken_text: string;
  display_latex: string;
  sfx: string | null;
}

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface CaptionChunk {
  text: string;
  start: number;
  end: number;
  words: WordTiming[];
}

export interface BrollHook {
  file: string;
  startSec: number;
  endSec: number;
  opacity?: number;
}

export type ScienceShortProps = {
  episodeId: string;
  title: string;
  totalDuration: number;
  beats: BeatTiming[];
  captions: CaptionChunk[];
  brollHook?: BrollHook | null;
  visualPlan?: Record<string, VisualBeat>;
};

export type EpisodeThumbnailProps = {
  episodeId: string;
  headline: string;
  subtitle?: string;
  readoutValue?: string;
  visual?: VisualBeat | null;
  progress: number;
  cropImage?: string | null;
  cropMode?: "window" | "archive";
  coverSec?: number;
};
