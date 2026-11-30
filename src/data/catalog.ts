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
    description: 'Analyzes your brief and picks the best storytelling & 2D visual format automatically.',
    image: '/clip-types/ai-auto-director.jpg',
    symbol: '✦',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Stickman Sketch',
    tag: 'INK & COMEDY',
    description: 'Expressive hand-drawn ink stickmen, witty visual gags and relatable psychology or life stories.',
    image: '/clip-types/stickman-sketch.jpg',
    symbol: '☺',
    department: 'story',
    complexity: 'light'
  },
  {
    name: 'Character Story',
    tag: 'ILLUSTRATED CAST',
    description: 'Full-color articulated 2D characters in multi-plane worlds for fables, biographies and journeys.',
    image: '/clip-types/character-story.jpg',
    symbol: '★',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Inside-Look Cutaway',
    tag: 'CROSS-SECTION',
    description: 'Zoom inside human anatomy, biology, glaciers, volcanoes or machines with live internal flows.',
    image: '/clip-types/inside-look-cutaway.jpg',
    symbol: '◎',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Whiteboard Draw-Along',
    tag: 'MARKER & SKETCH',
    description: 'Progressive hand-drawn ink lines and highlighter accents breaking down mental models step by step.',
    image: '/clip-types/whiteboard-draw-along.jpg',
    symbol: '✎',
    department: 'learn',
    complexity: 'light'
  },
  {
    name: 'Map & Territory Doc',
    tag: 'GEOPOLITICS & HISTORY',
    description: 'Stylized coastlines, glowing invasion or trade routes, shifting borders and strategic map flyovers.',
    image: '/clip-types/map-territory-doc.jpg',
    symbol: '↗',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Dark Noir & Mystery',
    tag: 'INVESTIGATIVE NOIR',
    description: 'High-contrast obsidian silhouettes, volumetric searchlights and creeping suspense for mysteries.',
    image: '/clip-types/dark-noir-mystery.jpg',
    symbol: '?',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Data, Money & Scale',
    tag: 'VS & QUANTITIES',
    description: 'Proportional scale towers, wealth stacks, A/B comparisons and spring-animated growth trajectories.',
    image: '/clip-types/data-money-scale.jpg',
    symbol: 'VS',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Paper-Cutout Fable',
    tag: 'TACTILE DIORAMA',
    description: 'Stacked physical cut-paper planes with soft cast shadows and warm backlighting for Stoicism & myths.',
    image: '/clip-types/paper-cutout-fable.jpg',
    symbol: '◈',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Tech & Blueprint System',
    tag: 'EXPLODED ENGINEERING',
    description: 'Precision isometric assemblies, exploded mechanical layers and live signal pulses through conduits.',
    image: '/clip-types/tech-blueprint-system.jpg',
    symbol: '▱',
    department: 'engage',
    complexity: 'heavy'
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
