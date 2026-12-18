export const KSHAN_PALETTE = {
  ivory: '#F3F0E8',
  ivoryElevated: '#FAF8F3',
  ivoryRecessed: '#EAE5D9',
  charcoal: '#20211F',
  graphite: '#30312E',
  cobalt: '#526B91',
  orange: '#C56C45',
  sage: '#89947D',
  warmGrey: '#B9B5AB',
} as const;

export const KSHAN_SEMANTIC = {
  surface: KSHAN_PALETTE.ivory,
  surfaceElevated: KSHAN_PALETTE.ivoryElevated,
  surfaceRecessed: KSHAN_PALETTE.ivoryRecessed,
  ink: KSHAN_PALETTE.charcoal,
  inkMuted: KSHAN_PALETTE.graphite,
  border: 'rgba(32, 33, 31, 0.14)',
  retailAccent: KSHAN_PALETTE.orange,
  logisticsAccent: KSHAN_PALETTE.cobalt,
  committedAccent: KSHAN_PALETTE.sage,
  neutralStone: KSHAN_PALETTE.warmGrey,
} as const;
