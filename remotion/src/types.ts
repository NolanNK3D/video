export type Word = {word: string; start: number; end: number; seg: number};

export type Segment = {
  index: number;
  kind: 'hook' | 'scene';
  scene?: number;
  text: string;
  start: number; // début de la voix (s)
  end: number; // fin de la voix (s)
  scene_start: number; // début visuel de la scène (s)
  scene_end: number; // fin visuelle de la scène (s)
  duration: number;
};

export type Stat = {icon: string; value: string; label: string};

export type Scene = {
  on_screen_text: string;
  voiceover_text: string;
  visual_hint: string;
  illustration?: string;
  stat?: Stat;
};

export type VideoScript = {
  title: string;
  hook: string;
  type: 'explication' | 'histoire';
  scenes: Scene[];
  description?: string;
  hashtags?: string[];
};

export type VideoProps = {
  script: VideoScript;
  audio: string | null; // chemin relatif au --public-dir (ex. "voice.wav")
  duration: number; // secours si l'audio est illisible
  segments: Segment[];
  words: Word[];
  showSafeZones?: boolean;
  images?: {hook: string; scenes: string[]} | null; // illustrations (relatives au --public-dir)
};
