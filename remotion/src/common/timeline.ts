import {useCurrentFrame, useVideoConfig} from 'remotion';
import type {Segment, VideoProps, Word} from '../types';

export type Timeline = {
  t: number; // temps courant (s)
  frame: number;
  fps: number;
  total: number; // durée totale (frames)
  seg: Segment; // segment actif (hook ou scène)
  segFrame: number; // frames écoulées depuis le début visuel du segment
  segWords: Word[];
};

export const useTimeline = (props: VideoProps): Timeline => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const segs = props.segments;
  let seg = segs[0];
  for (const s of segs) {
    if (t >= s.scene_start) seg = s;
  }
  const segFrame = frame - Math.round(seg.scene_start * fps);
  const segWords = props.words.filter((w) => w.seg === seg.index);
  return {t, frame, fps, total: durationInFrames, seg, segFrame, segWords};
};

/** Découpe les mots d'un segment en "pages" de sous-titres courtes. */
export const paginate = (words: Word[], maxWords = 3, maxChars = 16): Word[][] => {
  const pages: Word[][] = [];
  let cur: Word[] = [];
  let chars = 0;
  for (const w of words) {
    const len = w.word.length;
    if (cur.length && (cur.length >= maxWords || chars + len > maxChars)) {
      pages.push(cur);
      cur = [];
      chars = 0;
    }
    cur.push(w);
    chars += len + 1;
    if (/[.!?;:…,]$/.test(w.word)) {
      pages.push(cur);
      cur = [];
      chars = 0;
    }
  }
  if (cur.length) pages.push(cur);
  return pages;
};

/** Index du dernier mot déjà commencé (-1 si aucun). */
export const activeWordIndex = (words: Word[], t: number) => {
  let idx = -1;
  for (let i = 0; i < words.length; i++) if (words[i].start <= t) idx = i;
  return idx;
};
