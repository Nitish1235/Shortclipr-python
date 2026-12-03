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
