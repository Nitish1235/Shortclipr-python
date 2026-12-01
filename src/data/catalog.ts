import type { Department } from '../types'

export interface ClipTypeDefinition {
  name: string
  tag: string
  description: string
  image: string
  symbol: string
  department: Department
  complexity: 'light' | 'medium' | 'heavy'
}

export const departmentCopy: Record<Department, { index: string; title: string; subtitle: string }> = {
  learn: { index: '01', title: 'Learn & explain', subtitle: 'Knowledge in motion' },
  story: { index: '02', title: 'Story & spectacle', subtitle: 'Worlds worth watching' },
  engage: { index: '03', title: 'Engage & transform', subtitle: 'Action, play and change' }
}

export const clipTypes: ClipTypeDefinition[] = [
  {
    name: 'AI Auto',
    tag: 'SMART DIRECTOR',
    description: 'Analyzes your topic and selects the best visual cinema craft automatically.',
    image: '/clip-types/ai-auto-director.jpg',
    symbol: '✦',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Editorial 2D Cinema',
    tag: 'VECTOR CINEMA',
    description: 'Bold layered 2D silhouettes, soft volumetric shading, multi-plane parallax and scale-shifting explainers.',
    image: '/clip-types/editorial-2d-cinema.jpg',
    symbol: '◉',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Expressive Sketch / Comic-Plus',
    tag: 'INK & ACTING',
    description: 'Lively hand-drawn ink linework, expressive articulated characters, snappy comedic beats and accent pops.',
    image: '/clip-types/expressive-sketch-comic.jpg',
    symbol: '✎',
    department: 'story',
    complexity: 'light'
  },
  {
    name: 'Tactile Layered Paper Diorama',
    tag: 'CUT-PAPER DEPTH',
    description: 'Stacked physical cardstock planes with soft directional drop shadows, backlighting and parallax depth.',
    image: '/clip-types/tactile-paper-diorama.jpg',
    symbol: '◈',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Isometric Miniature Cinema',
    tag: '30° DIORAMA',
    description: 'Crisp isometric floating worlds, architectural cutaways and living miniature details with 3-face shading.',
    image: '/clip-types/isometric-miniature-cinema.jpg',
    symbol: '▱',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Graphic Novel Cinema',
    tag: 'SEQUENTIAL INK',
    description: 'Dramatic comic-book staging, bold ink contours, sculpted shadows, dynamic diagonals and close-up punch-ins.',
    image: '/clip-types/graphic-novel-cinema.jpg',
    symbol: '⚡',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Atmospheric 2.5D Illustration',
    tag: 'PAINTERLY DEPTH',
    description: 'Lush layered worlds with aerial perspective, volumetric sunbeams or mist shafts and sweeping parallax.',
    image: '/clip-types/atmospheric-25d-illustration.jpg',
    symbol: '▲',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Kinetic Editorial Motion',
    tag: 'SWISS & SCALE',
    description: 'High-contrast editorial motion graphics, spring-driven scale comparisons, maps and razor-sharp visual metaphors.',
    image: '/clip-types/kinetic-editorial-motion.jpg',
    symbol: '↗',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Cinematic Blueprint / Technical Drafting',
    tag: 'EXPLODED CRAFT',
    description: 'Precision mechanical & architectural drafting with exploded assemblies, section cutaways and live signal flows.',
    image: '/clip-types/tech-blueprint-system.jpg',
    symbol: '⊞',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Generative Art Cinema',
    tag: 'FLOW & HARMONICS',
    description: 'Mesmerizing mathematical flow-fields, harmonic wave ribbons and emergent procedural geometry synced to beats.',
    image: '/clip-types/generative-art-cinema.jpg',
    symbol: '∞',
    department: 'engage',
    complexity: 'heavy'
  },
  {
    name: 'Retro Risograph / Print Studio',
    tag: 'SPOT-INK PRINT',
    description: 'Tactile soy-ink printmaking with bold silhouettes, overprint intersections, registration offset and dot grain.',
    image: '/clip-types/retro-risograph-print.jpg',
    symbol: '◐',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Vintage Scientific Engraving',
    tag: 'ETCHED ARCHIVE',
    description: '19th-century copperplate natural-history etching with directional crosshatching and selective hand-tinted washes.',
    image: '/clip-types/vintage-scientific-engraving.jpg',
    symbol: '✶',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Watercolor Storybook',
    tag: 'WET-EDGE WASH',
    description: 'Delicate translucent pigment washes with multiply-blended wet edges, organic blooms and fine ink accents.',
    image: '/clip-types/watercolor-storybook.jpg',
    symbol: '❀',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Shadow Theatre',
    tag: 'BACKLIT SILHOUETTE',
    description: 'Theatrical articulated dark silhouettes and ornate cutout scenery against glowing backlit atmospheric screens.',
    image: '/clip-types/shadow-theatre.jpg',
    symbol: '☾',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Cinematic Pixel Art',
    tag: '16-BIT GRID',
    description: 'Crisp pixel-grid cinema with intentional pixel clusters, discrete color ramps and parallax pixel worlds.',
    image: '/clip-types/quiz-visual-puzzle.jpg',
    symbol: '▦',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Retro-Futurist Illustration',
    tag: '70S GOUACHE',
    description: 'Space-age aerodynamic curves, monumental horizons and nostalgic speculative-design poster blocking.',
    image: '/clip-types/space-scale-journey.jpg',
    symbol: '◎',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Neon Noir Motion Cinema',
    tag: 'VOLUMETRIC NOIR',
    description: 'Sleek high-contrast neo-noir cinematography with additive light blooms, wet reflections and moody silhouettes.',
    image: '/clip-types/dark-noir-mystery.jpg',
    symbol: '◆',
    department: 'story',
    complexity: 'medium'
  }
]

export interface CaptionStyleDefinition {
  id: 'off' | 'hormozi_gold' | 'pill_lime' | 'neon_cyan' | 'karaoke_coral' | 'typewriter_noir' | 'bounce_multi'
  name: string
  badge: string
  accentColor: string
}

export const captionStyles: CaptionStyleDefinition[] = [
  { id: 'off', name: 'Off (No Subtitles)', badge: 'CLEAN', accentColor: '#64748B' },
  { id: 'hormozi_gold', name: 'Hormozi Gold Pop', badge: 'POP', accentColor: '#FACC15' },
  { id: 'pill_lime', name: 'Acid Lime Pill Box', badge: 'PILL', accentColor: '#BDFF32' },
  { id: 'neon_cyan', name: 'Cyber Neon Glow', badge: 'GLOW', accentColor: '#00F0FF' },
  { id: 'karaoke_coral', name: 'Karaoke Coral Sweep', badge: 'SWEEP', accentColor: '#FF6B4A' },
  { id: 'typewriter_noir', name: 'Typewriter Terminal', badge: 'TYPE', accentColor: '#A3E635' },
  { id: 'bounce_multi', name: 'Creator Bounce Multi', badge: 'BOUNCE', accentColor: '#FB7185' }
]

export function estimateCredits(_typeName: string, durationSeconds: number, _style: string): number {
  return durationSeconds
}
