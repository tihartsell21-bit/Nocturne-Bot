/** Shared visual language. Dark by default — this is a night-reading app. */

export const colors = {
  bg: '#0B0A0F',
  surface: '#15131C',
  surfaceHi: '#1E1B29',
  border: '#2A2635',
  text: '#F2EFF7',
  textDim: '#9A93AC',
  textFaint: '#655E78',
  accent: '#B5303A',
  accentSoft: '#7A2028',
  gold: '#D4A94A',
  overlay: 'rgba(11,10,15,0.82)',
  scrim: 'rgba(0,0,0,0.55)',
} as const;

export const space = (n: number) => n * 4;

export const radius = {
  sm: 8,
  md: 14,
  lg: 22,
  pill: 999,
} as const;

export const type = {
  display: { fontSize: 30, fontWeight: '700' as const, letterSpacing: -0.5 },
  title: { fontSize: 21, fontWeight: '700' as const, letterSpacing: -0.3 },
  heading: { fontSize: 17, fontWeight: '600' as const },
  body: { fontSize: 15, fontWeight: '400' as const, lineHeight: 22 },
  small: { fontSize: 13, fontWeight: '400' as const },
  micro: { fontSize: 11, fontWeight: '600' as const, letterSpacing: 0.8 },
} as const;
