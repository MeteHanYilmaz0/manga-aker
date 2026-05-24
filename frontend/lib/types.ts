export interface Panel {
  id: string;
  localId: string;
  filename: string;
  previewUrl: string;
}

export interface AudioFile {
  audioId: string;
  filename: string;
  sizeBytes: number;
  localUrl: string;
}

export interface ProgressState {
  step: number;
  total: number;
  percent: number;
  message: string;
}

export interface VideoInfo {
  fps: number;
  frame_count: number;
  width: number;
  height: number;
  duration_sec: number;
}

export type AppStep = "upload" | "configure" | "processing" | "result";
