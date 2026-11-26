export const BRAND_COLORS = {
  // Official CALDIM Logo Palette
  midnightNavy: '#080B2B',
  charcoalNavy: '#171A30',
  deepNavyHover: '#12163D',
  champagneGold: '#C5A56A',
  champagneGoldHover: '#B59457',
  champagneGoldDark: '#7D612C', // WCAG AA >= 4.5:1 on light Ivory/White surfaces
  champagneGoldSoft: '#FAF6EE',
  champagneGoldBorder: '#DFCCA7',
  warmIvory: '#F5F2EC',
  warmIvoryMuted: '#EDE8DE',
  stoneGrey: '#D8D3CA',
  stoneGreySubtle: '#EAE6DF',
  pureWhite: '#FFFFFF',

  // Typography Hierarchy on Light Surfaces
  textPrimary: '#080B2B',
  textSecondary: '#474B5E',
  textMuted: '#686C7E',

  // Restrained Semantic States (never used as primary brand theme)
  successText: '#1F5E3B',
  successBg: '#EFF6F2',
  successBorder: '#B9D6C5',
  warningText: '#7D5718',
  warningBg: '#FCF7EB',
  warningBorder: '#E5CFA0',
  dangerText: '#992B2B',
  dangerBg: '#FDF2F2',
  dangerBorder: '#EAC2C2',
} as const;

export const CHART_SERIES_PALETTE = [
  '#080B2B', // Midnight Navy
  '#C5A56A', // Champagne Gold
  '#2E3556', // Slate Navy
  '#7D612C', // Bronze Gold
  '#686C7E', // Muted Slate
  '#1F5E3B', // Restrained Olive-Sage (semantic series 6)
] as const;

export const MERMAID_BRAND_THEME = {
  primaryColor: '#FAF6EE',
  primaryTextColor: '#080B2B',
  primaryBorderColor: '#080B2B',
  secondaryColor: '#F5F2EC',
  secondaryTextColor: '#080B2B',
  secondaryBorderColor: '#C5A56A',
  tertiaryColor: '#FFFFFF',
  tertiaryTextColor: '#080B2B',
  tertiaryBorderColor: '#D8D3CA',
  lineColor: '#080B2B',
  textColor: '#080B2B',
  mainBkg: '#FFFFFF',
  nodeBorder: '#080B2B',
  clusterBkg: '#F5F2EC',
  clusterBorder: '#C5A56A',
  titleColor: '#080B2B',
  edgeLabelBackground: '#FAF6EE',
  fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  fontSize: '13px',
} as const;
