// Format "Dans cette ville" : personnages en blocs, décors 3D simples, mise en scène décrite en JSON par Claude.

export type HairStyle = 'short' | 'long' | 'spiky' | 'cap' | 'bald' | 'bun';
export type Accessory = 'none' | 'glasses' | 'crown' | 'headphones' | 'mustache' | 'tophat' | 'policecap';

export type CastMember = {
  id: string;
  name: string;
  shirt: string; // couleurs CSS (#rrggbb)
  pants: string;
  skin: string;
  hair: string;
  hairStyle: HairStyle;
  gender?: "garçon" | "fille";
  accessory?: Accessory;
};

export type Action =
  | 'idle'
  | 'walk'
  | 'run'
  | 'jump'
  | 'dance'
  | 'wave'
  | 'point'
  | 'sit'
  | 'fall'
  | 'cry'
  | 'laugh'
  | 'shocked'
  | 'think';

export type Expr = 'happy' | 'sad' | 'shocked' | 'angry' | 'neutral' | 'love' | 'smug' | 'scared';

export type Actor = {
  id: string; // id d'un membre du casting
  action: Action;
  expr: Expr;
  scale?: number; // taille (1 = normale, 0.4 = minuscule, 3 = géant)
  label?: string; // étiquette au-dessus de la tête ("20/20", "1 m 90"…)
  labelColor?: string;
  fx?: Fx; // effet visuel : en or, en glace, en slime, transparent, en train de voler
};

export type Fx = 'none' | 'gold' | 'ice' | 'slime' | 'ghost' | 'fly' | 'shadow';

export type Place = 'street' | 'park' | 'classroom' | 'house' | 'shop' | 'stadium' | 'forest' | 'corridor' | 'mairie';
export type Shot = 'wide' | 'medium' | 'close' | 'low' | 'top';

export type Prop = {kind: 'none' | 'loi' | 'texte' | 'jauge'; title?: string; text?: string; stamp?: string};

export type Stage = {
  place: Place;
  time?: 'day' | 'sunset' | 'night';
  weather?: 'clear' | 'rain';
  prop?: Prop;
  shot: Shot;
  focus?: string; // id de l'acteur principal du plan
  actors: Actor[];
};

export type VilleData = {
  cast: CastMember[];
  hook_stage: Stage;
};
