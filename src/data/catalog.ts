import type { Department } from '../types'

export type StyleCategoryId = 'ai_auto' | 'comic' | 'anime_more' | 'educational' | 'documentary'
export type AnimeMoreSubgroupId = 'all' | 'anime' | 'vintage' | 'comic_graphic' | 'painterly' | 'mixed_media' | 'modern_digital'

export interface ClipTypeDefinition {
  name: string
  tag: string
  description: string
  image: string
  symbol: string
  category: StyleCategoryId
  subgroup?: Exclude<AnimeMoreSubgroupId, 'all'>
  department: Department
  complexity: 'light' | 'medium' | 'heavy'
  featured?: boolean
}

export const animeMoreSubgroups: { id: AnimeMoreSubgroupId; label: string }[] = [
  { id: 'all', label: 'All (40)' },
  { id: 'anime', label: 'Anime (7)' },
  { id: 'vintage', label: 'Vintage Cartoon (6)' },
  { id: 'comic_graphic', label: 'Comic & Graphic (7)' },
  { id: 'painterly', label: 'Painterly (7)' },
  { id: 'mixed_media', label: 'Mixed Media (7)' },
  { id: 'modern_digital', label: 'Modern Digital (6)' }
]

export interface StyleCategoryDefinition {
  id: StyleCategoryId
  name: string
  tag: string
  description: string
  image: string
  symbol: string
}

export interface StyleModifierOption {
  id: string
  label: string
}

export interface StyleModifierGroup {
  key: 'expr' | 'move' | 'bg' | 'tone'
  label: string
  options: StyleModifierOption[]
}

export const departmentCopy: Record<Department, { index: string; title: string; subtitle: string }> = {
  learn: { index: '01', title: 'Learn & explain', subtitle: 'Knowledge in motion' },
  story: { index: '02', title: 'Story & spectacle', subtitle: 'Worlds worth watching' },
  engage: { index: '03', title: 'Engage & transform', subtitle: 'Action, play and change' }
}

export const styleCategories: StyleCategoryDefinition[] = [
  {
    id: 'ai_auto',
    name: '✦ AI Auto',
    tag: 'SMART DIRECTOR',
    description: 'Analyzes your topic and selects the best visual cinema craft automatically.',
    image: '/clip-types/ai-auto-director.jpg',
    symbol: '✦'
  },
  {
    id: 'comic',
    name: 'Comic & Cartoon',
    tag: '13 2D CARTOON STYLES',
    description: 'Original 2D cartoon animation — Grotesque, Wild Take, Rubber Hose, Wacky, Horror-Comedy, Surreal & more.',
    image: '/clip-types/comic/comic-genre-cover.jpg',
    symbol: '⚡'
  },
  {
    id: 'anime_more',
    name: "Anime, Characters & More",
    tag: '40 VISUAL ART STYLES',
    description: 'Anime, Manga, Vintage Cartoons, Graphic Novel, Painterly, Paper Cutout, Mixed Media, Pixel Art & Modern Digital.',
    image: '/clip-types/anime-more/anime-more-cover.jpg',
    symbol: '◈'
  },
  {
    id: 'educational',
    name: 'Educational & Explainers',
    tag: '10 EXPLAINER & DATA STYLES',
    description: 'Whiteboard Draw-Along, Vector Explainers, Cutaways, Infographics, Dark Keynote, Blueprints, Maps, Space & Quizzes.',
    image: '/clip-types/animated-explainer.jpg',
    symbol: '⊞'
  },
  {
    id: 'documentary',
    name: 'Documentary, History & Mystery',
    tag: '10 NARRATIVE & CINEMA STYLES',
    description: 'Archival History, Cyberpunk Sci-Fi, Creeping Horror, True Crime, Myths & Fables, Cut-Paper Doc & What-If Simulations.',
    image: '/clip-types/historical-story.jpg',
    symbol: '☾'
  }
]

export const comicStyleModifiers: StyleModifierGroup[] = [
  {
    key: 'expr',
    label: 'Facial expression',
    options: [
      { id: 'auto', label: 'Auto' },
      { id: 'shock', label: 'Shock' },
      { id: 'rage', label: 'Rage' },
      { id: 'panic', label: 'Extreme Panic' },
      { id: 'laughing', label: 'Laughing' },
      { id: 'deadpan', label: 'Deadpan' }
    ]
  },
  {
    key: 'move',
    label: 'Movement style',
    options: [
      { id: 'auto', label: 'Auto' },
      { id: 'squash_stretch', label: 'Squash & Stretch' },
      { id: 'smear', label: 'Smear Frames' },
      { id: 'wild_take', label: 'Wild Take' },
      { id: 'rubber_bounce', label: 'Rubber Bounce' }
    ]
  },
  {
    key: 'bg',
    label: 'Background FX',
    options: [
      { id: 'auto', label: 'Auto' },
      { id: 'radial_burst', label: 'Orange Radial Burst' },
      { id: 'speed_lines', label: 'Speed Lines' },
      { id: 'comic_panels', label: 'Comic Panels' },
      { id: 'vibrant_gradient', label: 'Vibrant Gradient' }
    ]
  },
  {
    key: 'tone',
    label: 'Comedy tone',
    options: [
      { id: 'auto', label: 'Auto' },
      { id: 'absurd', label: 'Absurd' },
      { id: 'dark', label: 'Dark Comedy' },
      { id: 'slapstick', label: 'Slapstick' },
      { id: 'surreal', label: 'Surreal' }
    ]
  }
]

export const clipTypes: ClipTypeDefinition[] = [
  {
    name: 'AI Auto',
    tag: 'SMART DIRECTOR',
    description: 'Analyzes your topic and selects the best visual cinema craft automatically.',
    image: '/clip-types/ai-auto-director.jpg',
    symbol: '✦',
    category: 'ai_auto',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Autonomous Animation Director',
    tag: 'TOPIC ONLY',
    description: 'Give a topic. The studio writes the story, voice, staging, camera, and Canvas animation itself.',
    image: '/clip-types/character-story.jpg',
    symbol: '◈',
    category: 'ai_auto',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  // 13 Original 2D Cartoon & Comic Animation Styles
  {
    name: 'Grotesque / Gross-out Cartoon',
    tag: 'TOP PICK · CHAOTIC',
    description: 'Extreme bulging bloodshot eyes, enormous mouths, thick hand-drawn outlines, orange radial bursts & wild reaction close-ups.',
    image: '/clip-types/comic/grotesque-cartoon.jpg',
    symbol: '◉',
    category: 'comic',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Tex Avery / Wild Take Cartoon',
    tag: 'TOP PICK · SLAPSTICK',
    description: 'Vintage slapstick wild-take reactions — eyes popping, jaws dropping, elongated necks, smear frames & explosive timing.',
    image: '/clip-types/comic/tex-avery-wild-take.jpg',
    symbol: '⚡',
    category: 'comic',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Wacky / Rubber-Faced Cartoon',
    tag: 'TOP PICK · ELASTIC',
    description: 'Rubbery stretched faces, oversized noses, crooked teeth, bouncy smears & off-the-rails high-energy comedic pacing.',
    image: '/clip-types/comic/wacky-rubber-faced-cartoon.jpg',
    symbol: '✎',
    category: 'comic',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Horror-Comedy Cartoon',
    tag: 'TOP PICK · SPOOKY FUN',
    description: 'Playful spooky comedy mixing cute proportions with terrified bulging eyes, eerie glows & sudden slapstick scares.',
    image: '/clip-types/comic/horror-comedy-cartoon.jpg',
    symbol: '☾',
    category: 'comic',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Surreal Absurdist Comedy',
    tag: 'TOP PICK · BIZARRE',
    description: 'Bizarre original characters, strange proportions, unconventional palettes & deadpan everyday setups turned illogical.',
    image: '/clip-types/comic/surreal-absurdist-comedy.jpg',
    symbol: '∞',
    category: 'comic',
    department: 'story',
    complexity: 'medium',
    featured: true
  },
  {
    name: 'Modern Expressive Cartoon',
    tag: 'WESTERN TV COMEDY',
    description: 'Clean digital hand-drawn comedy with bold outlines, oversized expressive eyes, vibrant colours & snappy emotional turns.',
    image: '/clip-types/comic/modern-expressive-cartoon.jpg',
    symbol: '★',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Angular / Chaotic Cartoon',
    tag: 'ALT GEOMETRIC',
    description: 'Sharp angular silhouettes, asymmetrical faces, jagged teeth, dark purples & toxic greens with abrupt chaotic energy.',
    image: '/clip-types/comic/angular-chaotic-cartoon.jpg',
    symbol: '▲',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Deadpan-to-Chaotic Comedy',
    tag: 'ESCALATION GAG',
    description: 'Simple clean characters in calm everyday moments that suddenly snap into screaming distorted chaos & rapid zooms.',
    image: '/clip-types/comic/deadpan-to-chaotic-comedy.jpg',
    symbol: '◈',
    category: 'comic',
    department: 'story',
    complexity: 'light'
  },
  {
    name: 'Elastic Comedy Cartoon',
    tag: 'VIBRANT ELASTIC',
    description: 'Colourful original elastic comedy with huge expressive eyes, detailed reaction close-ups & heavy squash-and-stretch.',
    image: '/clip-types/comic/elastic-comedy-cartoon.jpg',
    symbol: '◎',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Rubber Hose Animation',
    tag: '1930S VINTAGE',
    description: 'Classic 1930s noodle limbs, white gloves, pie-cut eyes, vintage ink grain & continuous bouncy theatrical rhythm.',
    image: '/clip-types/comic/rubber-hose-animation.jpg',
    symbol: '♪',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Bold Graphic Cartoon',
    tag: 'MODERN GRAPHIC',
    description: 'Strong geometric silhouettes, thick black outlines, flat saturated colour blocks & ultra-snappy modern TV timing.',
    image: '/clip-types/comic/bold-graphic-cartoon.jpg',
    symbol: '■',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Dark Slapstick Cartoon',
    tag: 'CUTE CHAOS',
    description: 'Deceptively adorable colourful characters caught in absurd fictional slapstick mishaps with punchy impact poses.',
    image: '/clip-types/comic/dark-slapstick-cartoon.jpg',
    symbol: '◆',
    category: 'comic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Modern Digital / Fantasy Cartoon',
    tag: 'STYLIZED FANTASY',
    description: 'Polished imaginative 2D digital fantasy with unusual silhouettes, luminous lighting, magical FX & expressive faces.',
    image: '/clip-types/comic/modern-digital-fantasy-cartoon.jpg',
    symbol: '✧',
    category: 'comic',
    department: 'story',
    complexity: 'heavy'
  },
  // 40 Anime, Characters & More Styles (14–53)
  // Anime & Japanese-inspired (7)
  {
    name: 'Retro 80s Anime',
    tag: 'ANIME · 80S CEL',
    description: 'Hand-painted backgrounds, detailed eyes, dramatic shadows, vintage cel colours & nostalgic Japanese animation.',
    image: '/clip-types/anime-more/retro-80s-anime.jpg',
    symbol: '★',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Shonen Action Anime',
    tag: 'ANIME · TOP PICK',
    description: 'Intense expressions, dynamic poses, energy effects, speed lines, impact frames & dramatic action compositions.',
    image: '/clip-types/anime-more/shonen-action-anime.jpg',
    symbol: '⚡',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Shoujo / Romantic Anime',
    tag: 'ANIME · PASTEL',
    description: 'Soft pastel colours, large sparkling eyes, flowing hair, floral motifs, glowing particles & dreamy environments.',
    image: '/clip-types/anime-more/shoujo-romantic-anime.jpg',
    symbol: '❀',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Chibi Animation',
    tag: 'ANIME · TOP PICK',
    description: 'Tiny bodies, oversized rounded heads, miniature limbs, bright pastel colours & cute exaggerated expressions.',
    image: '/clip-types/anime-more/chibi-animation.jpg',
    symbol: '◉',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'light',
    featured: true
  },
  {
    name: 'Black-and-White Manga',
    tag: 'ANIME · MANGA INK',
    description: 'Hand-inked characters, screentone textures, cross-hatching, speed lines & high-contrast monochrome panel action.',
    image: '/clip-types/anime-more/bw-manga.jpg',
    symbol: '◐',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Watercolor Anime',
    tag: 'ANIME · TOP PICK',
    description: 'Hand-painted watercolor backgrounds, visible brush textures, organic colour bleeding & dreamy atmospheric light.',
    image: '/clip-types/anime-more/watercolor-anime.jpg',
    symbol: '☁',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Dark Seinen Anime',
    tag: 'ANIME · MATURE',
    description: 'Mature character proportions, intense psychological expressions, muted colours, hard shadows & cinematic tension.',
    image: '/clip-types/anime-more/dark-seinen-anime.jpg',
    symbol: '◆',
    category: 'anime_more',
    subgroup: 'anime',
    department: 'story',
    complexity: 'heavy'
  },
  // Vintage & Classic Cartoons (6)
  {
    name: 'UPA / Mid-Century Modern',
    tag: 'VINTAGE · 1950S',
    description: 'Minimalist geometric characters, flat colour blocks, abstract backgrounds & stylish mid-century limited animation.',
    image: '/clip-types/anime-more/upa-mid-century-modern.jpg',
    symbol: '◈',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Fleischer-Era Vintage Cartoon',
    tag: 'VINTAGE · 1930S',
    description: 'Early 1930s hand-inked outlines, theatrical expressions, bouncy motion cycles & nostalgic aged film charm.',
    image: '/clip-types/anime-more/fleischer-vintage-cartoon.jpg',
    symbol: '♪',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: '60s Saturday Morning Cartoon',
    tag: 'VINTAGE · 1960S',
    description: 'Clean thick outlines, simple character designs, bold flat colours, playful gestures & cheerful retro TV energy.',
    image: '/clip-types/anime-more/60s-saturday-morning.jpg',
    symbol: '◎',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'light'
  },
  {
    name: 'Psychedelic Cartoon',
    tag: 'VINTAGE · TOP PICK',
    description: '1970s vibrating colours, swirling surreal patterns, fluid morphing shapes & kaleidoscopic hypnotic transitions.',
    image: '/clip-types/anime-more/psychedelic-cartoon.jpg',
    symbol: '∞',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: '90s TV Cartoon',
    tag: 'VINTAGE · TOP PICK',
    description: 'Strong silhouettes, bold black outlines, punchy expressions, saturated digital cel & fast 90s TV comedy.',
    image: '/clip-types/anime-more/90s-tv-cartoon.jpg',
    symbol: '⚡',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'medium',
    featured: true
  },
  {
    name: 'Silent-Era Monochrome Cartoon',
    tag: 'VINTAGE · SILENT',
    description: 'Black-and-white hand-drawn characters, theatrical gestures, vintage film flicker & classic physical comedy.',
    image: '/clip-types/anime-more/silent-era-monochrome.jpg',
    symbol: '☾',
    category: 'anime_more',
    subgroup: 'vintage',
    department: 'story',
    complexity: 'light'
  },
  // Comic Book & Graphic Illustration (7)
  {
    name: 'Pop Art Comic',
    tag: 'GRAPHIC · TOP PICK',
    description: 'Ben-Day halftone dots, bright primary colours, bold ink outlines, speech bubbles & graphic impact bursts.',
    image: '/clip-types/anime-more/pop-art-comic.jpg',
    symbol: '✦',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'engage',
    complexity: 'medium',
    featured: true
  },
  {
    name: 'Graphic Novel',
    tag: 'GRAPHIC · CINEMATIC',
    description: 'Detailed hand-inked characters, dramatic lighting, sculpted shadows & sophisticated cinematic panel transitions.',
    image: '/clip-types/anime-more/graphic-novel.jpg',
    symbol: '■',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Ligne Claire / Clear Line',
    tag: 'GRAPHIC · EUROPEAN',
    description: 'Precise uniform black outlines, clean flat colour fills, crisp illustrated worlds & elegant readable storytelling.',
    image: '/clip-types/anime-more/ligne-claire.jpg',
    symbol: '▱',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Noir Comic',
    tag: 'GRAPHIC · NOIR',
    description: 'Heavy black ink shadows, high-contrast monochrome chiaroscuro lighting, silhouettes & mysterious suspense.',
    image: '/clip-types/anime-more/noir-comic.jpg',
    symbol: '◐',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Risograph Print Animation',
    tag: 'GRAPHIC · RISO',
    description: 'Grainy spot-colour printed layers, imperfect colour registration, rough ink textures & handmade paper charm.',
    image: '/clip-types/anime-more/risograph-print.jpg',
    symbol: '◈',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Woodcut / Linocut',
    tag: 'GRAPHIC · PRINT',
    description: 'Bold carved-looking black outlines, rough handmade ink textures, engraving marks & earthy high-contrast shapes.',
    image: '/clip-types/anime-more/woodcut-linocut.jpg',
    symbol: '✶',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Newspaper Comic Strip',
    tag: 'GRAPHIC · TOP PICK',
    description: 'Vintage hand-inked comic strip characters, sequential panels, subtle newsprint texture & classic visual gags.',
    image: '/clip-types/anime-more/newspaper-comic-strip.jpg',
    symbol: '✎',
    category: 'anime_more',
    subgroup: 'comic_graphic',
    department: 'story',
    complexity: 'light',
    featured: true
  },
  // Hand-Painted & Artistic (7)
  {
    name: 'Gouache Painting Animation',
    tag: 'PAINTERLY · GOUACHE',
    description: 'Opaque layered paint textures, rich saturated colours, visible brushwork & warm illustrated backgrounds.',
    image: '/clip-types/anime-more/gouache-painting.jpg',
    symbol: '▲',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Chalk / Pastel Animation',
    tag: 'PAINTERLY · PASTEL',
    description: 'Soft dusty colours, visible chalk strokes, smudged edges, textured paper & gentle hand-drawn flicker.',
    image: '/clip-types/anime-more/chalk-pastel.jpg',
    symbol: '❀',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Ink Wash Animation',
    tag: 'PAINTERLY · SUMI-E',
    description: 'East Asian flowing black ink brushwork, watercolor diffusion on rice paper, atmospheric mist & poetic motion.',
    image: '/clip-types/anime-more/ink-wash.jpg',
    symbol: '〜',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Storybook Illustration',
    tag: 'PAINTERLY · FABLE',
    description: 'Whimsical hand-painted characters, warm pastel palettes, decorative environments & magical storybook warmth.',
    image: '/clip-types/anime-more/storybook-illustration.jpg',
    symbol: '✧',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Art Nouveau Animation',
    tag: 'PAINTERLY · ORNATE',
    description: 'Flowing organic outlines, decorative floral motifs, ornate borders, muted jewel tones & graceful silhouettes.',
    image: '/clip-types/anime-more/art-nouveau.jpg',
    symbol: '⚜',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Folk Art Animation',
    tag: 'PAINTERLY · FOLK',
    description: 'Handcrafted decorative flat characters, repeating geometric patterns, vibrant motifs & symmetrical staging.',
    image: '/clip-types/anime-more/folk-art.jpg',
    symbol: '❖',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Pencil Sketch Animation',
    tag: 'PAINTERLY · TOP PICK',
    description: 'Visible graphite strokes, loose construction lines, monochrome shading, paper texture & sketchy line boil.',
    image: '/clip-types/anime-more/pencil-sketch.jpg',
    symbol: '✎',
    category: 'anime_more',
    subgroup: 'painterly',
    department: 'story',
    complexity: 'light',
    featured: true
  },
  // Experimental & Mixed Media (7)
  {
    name: 'Paper Cutout Animation',
    tag: 'MIXED · TOP PICK',
    description: 'Layered coloured paper characters, scissor-cut edges, jointed puppet movement & tactile soft cast shadows.',
    image: '/clip-types/anime-more/paper-cutout.jpg',
    symbol: '◈',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'story',
    complexity: 'medium',
    featured: true
  },
  {
    name: 'Silhouette / Shadow Puppet',
    tag: 'MIXED · SHADOW',
    description: 'Dark flat character silhouettes, intricate cutout scenery, luminous backlit colours & theatrical shadow play.',
    image: '/clip-types/anime-more/silhouette-shadow-puppet.jpg',
    symbol: '☾',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Mixed-Media Collage',
    tag: 'MIXED · TOP PICK',
    description: 'Torn paper, vintage magazine clippings, photographic textures, masking tape & playful stop-motion collage.',
    image: '/clip-types/anime-more/mixed-media-collage.jpg',
    symbol: '⊞',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'engage',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Rotoscope Animation',
    tag: 'MIXED · TECHNIQUE',
    description: 'Natural human movement translated into stylized hand-drawn 2D illustration with fluid body mechanics.',
    image: '/clip-types/anime-more/rotoscope-animation.jpg',
    symbol: '◉',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Pixel Art Animation',
    tag: 'MIXED · 16-BIT',
    description: 'Crisp pixel grids, limited retro colour palettes, expressive sprite characters & nostalgic 16-bit game motion.',
    image: '/clip-types/anime-more/pixel-art-animation.jpg',
    symbol: '▦',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Doodle / Scribble Animation',
    tag: 'MIXED · DOODLE',
    description: 'Spontaneous black marker lines, loose sketchy characters, playful scribbles & energetic hand-drawn transforms.',
    image: '/clip-types/anime-more/doodle-scribble.jpg',
    symbol: '✎',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'engage',
    complexity: 'light'
  },
  {
    name: 'Pop-Up Book Animation',
    tag: 'MIXED · POP-UP',
    description: 'Layered folded cardboard scenes, hinged paper characters emerging from pages & theatrical unfolding reveals.',
    image: '/clip-types/anime-more/pop-up-book.jpg',
    symbol: '▱',
    category: 'anime_more',
    subgroup: 'mixed_media',
    department: 'story',
    complexity: 'heavy'
  },
  // Modern Digital & Stylized (6)
  {
    name: 'Lineless Cartoon',
    tag: 'DIGITAL · MODERN',
    description: 'Characters built from clean coloured shapes with zero black outlines, soft shadows & fluid editorial motion.',
    image: '/clip-types/anime-more/lineless-cartoon.jpg',
    symbol: '◎',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Isometric Cartoon',
    tag: 'DIGITAL · 30° ISO',
    description: 'Fixed 30-degree isometric miniature worlds, geometric architecture, vibrant vector shapes & living details.',
    image: '/clip-types/anime-more/isometric-cartoon.jpg',
    symbol: '▱',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Cel-Shaded Animation',
    tag: 'DIGITAL · CEL',
    description: 'Dimensional characters with crisp flat colour regions, sharp shadow boundaries, graphic highlights & contours.',
    image: '/clip-types/anime-more/cel-shaded-animation.jpg',
    symbol: '◆',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: '2.5D Parallax Animation',
    tag: 'DIGITAL · 2.5D DEPTH',
    description: 'Illustrated 2D layers arranged in cinematic depth with atmospheric perspective & sweeping multi-plane parallax.',
    image: '/clip-types/anime-more/25d-parallax-animation.jpg',
    symbol: '▲',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'story',
    complexity: 'heavy'
  },
  {
    name: 'Abstract Motion Graphics',
    tag: 'DIGITAL · KINETIC',
    description: 'Geometric shapes, morphing objects, flowing lines, vibrant colours & rhythmic kinetic motion (no characters needed).',
    image: '/clip-types/anime-more/abstract-motion-graphics.jpg',
    symbol: '∞',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Stick-Figure Animation',
    tag: 'DIGITAL · ACTION',
    description: 'Minimal black line characters with circular heads, exaggerated poses, fluid action choreography & punchy timing.',
    image: '/clip-types/anime-more/stick-figure-animation.jpg',
    symbol: '↗',
    category: 'anime_more',
    subgroup: 'modern_digital',
    department: 'engage',
    complexity: 'light'
  },
  // 10 Educational & Explainer Styles
  {
    name: 'Whiteboard Draw-Along',
    tag: 'EDU · MARKER DRAW',
    description: 'Real-time hand-drawn black marker diagrams & highlighter accents on crisp white paper for effortless teaching.',
    image: '/clip-types/whiteboard-draw-along.jpg',
    symbol: '✎',
    category: 'educational',
    department: 'learn',
    complexity: 'light',
    featured: true
  },
  {
    name: 'Animated Vector Explainer',
    tag: 'EDU · TOP PICK',
    description: 'Kurzgesagt-inspired clean layered vector science & concept explainer with bold colour coding and smooth flows.',
    image: '/clip-types/animated-explainer.jpg',
    symbol: '◉',
    category: 'educational',
    department: 'learn',
    complexity: 'medium',
    featured: true
  },
  {
    name: 'Inside-Look Cutaway',
    tag: 'EDU · CROSS-SECTION',
    description: 'Sliced-open anatomical & mechanical cutaways with live internal flows, rotating parts & magnifying zoom lenses.',
    image: '/clip-types/inside-look-cutaway.jpg',
    symbol: '◎',
    category: 'educational',
    department: 'learn',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Data, Money & Infographics',
    tag: 'EDU · SWISS DATA',
    description: 'High-contrast animated charts, bar/line races, scale comparisons & kinetic stat callouts with crisp grids.',
    image: '/clip-types/data-money-scale.jpg',
    symbol: '↗',
    category: 'educational',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Dark Keynote Motion',
    tag: 'EDU · KINETIC DARK',
    description: 'Obsidian dark-mode motion graphics with frosted glass cards, glowing connectors & premium product-launch polish.',
    image: '/clip-types/kinetic-editorial-motion.jpg',
    symbol: '✦',
    category: 'educational',
    department: 'engage',
    complexity: 'medium'
  },
  {
    name: 'Technical Blueprint & Systems',
    tag: 'EDU · CAD DRAFTING',
    description: 'Prussian-blue engineering blueprint drafting with exploded assemblies, circuit signal flows & schematic gauges.',
    image: '/clip-types/tech-blueprint-system.jpg',
    symbol: '⊞',
    category: 'educational',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Animated Maps & Geography',
    tag: 'EDU · CARTOGRAPHY',
    description: 'Stylized continents, glowing animated travel/trade routes, territory highlights & sweeping geographic zooms.',
    image: '/clip-types/maps-geography.jpg',
    symbol: '◈',
    category: 'educational',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'Space & Cosmic Scale',
    tag: 'EDU · COSMIC',
    description: 'Continuous scale journeys from atoms to galaxy clusters with luminous planetary atmospheres & orbital light.',
    image: '/clip-types/space-scale-journey.jpg',
    symbol: '∞',
    category: 'educational',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Visual Quiz & Brain Teaser',
    tag: 'EDU · INTERACTIVE',
    description: 'High-retention visual quiz cards, ticking countdown bars, A/B/C reveals & celebratory answer spotlight bursts.',
    image: '/clip-types/quiz-visual-puzzle.jpg',
    symbol: '★',
    category: 'educational',
    department: 'engage',
    complexity: 'light'
  },
  {
    name: 'Sports & Tactical Breakdown',
    tag: 'EDU · TACTICS',
    description: 'Overhead pitch & court diagrams with animated player movement vectors, passing triangles & highlighted press zones.',
    image: '/clip-types/sports-tactics.jpg',
    symbol: '▲',
    category: 'educational',
    department: 'engage',
    complexity: 'medium'
  },
  // 10 Documentary, History & Mystery Styles
  {
    name: 'Archival Parchment History',
    tag: 'DOC · TOP PICK',
    description: 'Textured archival parchment, ink-and-wash historical scenes, earthy tones, side-lighting & documentary timelines.',
    image: '/clip-types/historical-story.jpg',
    symbol: '✶',
    category: 'documentary',
    department: 'learn',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Engraved Science & Archive',
    tag: 'DOC · 19TH CENTURY',
    description: 'Copperplate crosshatching, antique botanical/astronomical plates, sepia ink & delicate hand-tinted washes.',
    image: '/clip-types/vintage-scientific-engraving.jpg',
    symbol: '⚜',
    category: 'documentary',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Cyberpunk & Neon Sci-Fi',
    tag: 'DOC · TOP PICK',
    description: 'Rain-soaked neon megacities, cyan & magenta holographic UIs, wet reflections & sleek futuristic cel motion.',
    image: '/clip-types/dark-noir-mystery.jpg',
    symbol: '⚡',
    category: 'documentary',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Creeping Horror & Dread',
    tag: 'DOC · TOP PICK',
    description: 'Claustrophobic chiaroscuro shadows, flickering flashlight beams, eerie blue-green tones & slow suspense zooms.',
    image: '/clip-types/horror-short.jpg',
    symbol: '☾',
    category: 'documentary',
    department: 'story',
    complexity: 'heavy',
    featured: true
  },
  {
    name: 'Unsolved Mystery & True Crime',
    tag: 'DOC · NOIR CRIME',
    description: 'Moody investigative noir with pinned evidence boards, red-string clue threads, desk spotlights & misty streets.',
    image: '/clip-types/mystery-suspense.jpg',
    symbol: '◐',
    category: 'documentary',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Myth, Folklore & Fable',
    tag: 'DOC · EPIC FABLE',
    description: 'Timeless illustrated mythic worlds, warm golden-hour light, legendary silhouettes, glowing embers & poetic pace.',
    image: '/clip-types/mini-story-fable.jpg',
    symbol: '✧',
    category: 'documentary',
    department: 'story',
    complexity: 'medium'
  },
  {
    name: 'Cut-Paper Documentary',
    tag: 'DOC · PAPER DEPTH',
    description: 'Stacked tactile cardstock planes with crisp directional drop shadows, backlit depth & editorial documentary feel.',
    image: '/clip-types/paper-cutout-fable.jpg',
    symbol: '◈',
    category: 'documentary',
    department: 'learn',
    complexity: 'medium'
  },
  {
    name: 'What-If Science Simulation',
    tag: 'DOC · SIMULATION',
    description: 'High-stakes hypothetical scenarios, dramatic planetary/environmental shifts & crisp before-and-after splits.',
    image: '/clip-types/what-if-simulation.jpg',
    symbol: '◉',
    category: 'documentary',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'Architecture & City Evolution',
    tag: 'DOC · TIME-LAPSE',
    description: 'Isometric & elevation cityscapes rising and transforming across historical eras with shifting skies & living streets.',
    image: '/clip-types/architecture-transformation.jpg',
    symbol: '▱',
    category: 'documentary',
    department: 'learn',
    complexity: 'heavy'
  },
  {
    name: 'News & Event Recap',
    tag: 'DOC · EDITORIAL',
    description: 'Punchy magazine-broadcast motion graphics, animated timeline milestones, callout brackets & crisp headline cuts.',
    image: '/clip-types/news-event-recap.jpg',
    symbol: '■',
    category: 'documentary',
    department: 'engage',
    complexity: 'medium'
  }
]

/** Formats that passed the live 2D still-frame look check. AI Auto stays selectable separately. */
export const passingFormatNames = [
  'Grotesque / Gross-out Cartoon',
  'Tex Avery / Wild Take Cartoon',
  'Modern Expressive Cartoon',
  'Angular / Chaotic Cartoon',
  'Deadpan-to-Chaotic Comedy',
  'Bold Graphic Cartoon',
  'Horror-Comedy Cartoon',
  'Dark Slapstick Cartoon',
  'Modern Digital / Fantasy Cartoon',
  'Black-and-White Manga',
  'Psychedelic Cartoon',
  '90s TV Cartoon',
  'Silent-Era Monochrome Cartoon',
  'Graphic Novel',
  'Ligne Claire / Clear Line',
  'Risograph Print Animation',
  'Storybook Illustration',
  'Folk Art Animation',
  'Pencil Sketch Animation',
  'Paper Cutout Animation',
  'Pixel Art Animation',
  'Doodle / Scribble Animation',
  'Cel-Shaded Animation',
  '2.5D Parallax Animation',
  'Abstract Motion Graphics',
  'Animated Vector Explainer',
  'Inside-Look Cutaway',
  'Dark Keynote Motion',
  'Technical Blueprint & Systems',
  'Animated Maps & Geography',
  'Space & Cosmic Scale',
  'Visual Quiz & Brain Teaser',
  'Sports & Tactical Breakdown',
  'Archival Parchment History',
  'Cyberpunk & Neon Sci-Fi',
  'Creeping Horror & Dread',
  'Unsolved Mystery & True Crime',
  'Cut-Paper Documentary',
  'Architecture & City Evolution',
  'News & Event Recap'
] as const

const passingFormatNameSet = new Set<string>(passingFormatNames)

export const selectableClipTypes: ClipTypeDefinition[] = clipTypes.filter(
  (format) => format.name === 'AI Auto' || format.name === 'Autonomous Animation Director' || passingFormatNameSet.has(format.name)
)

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

export function buildVisualStyleString(
  formatName: string,
  captionStyle: string,
  modifiers?: Partial<Record<'expr' | 'move' | 'bg' | 'tone', string>>
): string {
  const parts: string[] = [formatName]
  if (modifiers) {
    for (const key of ['expr', 'move', 'bg', 'tone'] as const) {
      const val = modifiers[key]
      if (val && val !== 'auto') {
        parts.push(`${key}:${val}`)
      }
    }
  }
  parts.push(`captions:${captionStyle}`)
  return parts.join('|')
}

export function estimateCredits(_typeName: string, durationSeconds: number, _style: string): number {
  return durationSeconds
}
