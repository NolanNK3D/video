// Format et zones de sécurité TikTok / Shorts.
export const W = 1080;
export const H = 1920;
export const FPS = 30;

export const SAFE = {
  top: 250, // pseudo, recherche, onglets
  bottom: 420, // description, musique, barre de navigation
  right: 120, // boutons like / commentaire / partage
  left: 60,
};

// Zone de contenu : un peu de marge en plus des zones interdites.
export const CONTENT = {
  left: SAFE.left + 20,
  right: W - SAFE.right - 40,
  top: SAFE.top + 30,
  bottom: H - SAFE.bottom - 20,
};
export const CONTENT_W = CONTENT.right - CONTENT.left; // 840
export const CONTENT_H = CONTENT.bottom - CONTENT.top; // 1200

export const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** Taille de police décroissante avec la longueur du texte. */
export const fitSize = (text: string, max: number, min: number, perChar: number) =>
  Math.round(clamp(max - Math.max(0, text.length - 12) * perChar, min, max));

const EMOJI_RE = /^\s*(\p{Extended_Pictographic}(?:️|‍\p{Extended_Pictographic})*)/u;

/** "🌈 prisme qui sépare la lumière" -> "🌈" (ou le secours si pas d'emoji). */
export const leadingEmoji = (hint: string | undefined, fallback: string) => {
  const m = (hint ?? '').match(EMOJI_RE);
  return m ? m[1] : fallback;
};
