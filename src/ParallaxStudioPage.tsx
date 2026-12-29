import { useEffect, useState, type ComponentType, type FormEvent } from 'react'
import { api } from './lib/api'
import { useParallaxPreviews } from './lib/parallax-previews'
import { estimateCredits } from './data/catalog'
import { formatRenderTime } from './data/plans'
import { track } from './lib/tracking'
import type { AspectRatio, CreateProjectInput, CreditBalance, Department, Project, User, Voice } from './types'
import './styles/parallax-studio.css'

export const PARALLAX_CLIP_TYPE = 'Parallax Studio'
export const PARALLAX_PATH = '/studio/parallax'

const formats = [
  { id: 'auto', name: 'Auto', note: 'The director picks the format that fits your idea.' },
  { id: 'story', name: 'Story', note: 'A character, a want, an obstacle and a change.' },
  { id: 'explainer', name: 'Explainer', note: 'One question, answered with visible objects.' },
  { id: 'history', name: 'History', note: 'A dramatic true moment and why it matters.' },
  { id: 'motivation', name: 'Motivation', note: 'One person pushing through a real struggle.' },
  { id: 'promo', name: 'Promo', note: 'A problem, your solution and a call to action.' },
  { id: 'transformation', name: 'Transformation', note: 'One subject changing over days, with a counter.', fresh: true },
  { id: 'what_if', name: 'What if', note: 'A chain of problems and fixes in a cross-section world.', fresh: true },
  { id: 'comparison', name: 'A/B comparison', note: 'Two options side by side, changing together.', fresh: true },
  { id: 'how_it_works', name: 'How it works', note: 'Cut inside a thing and show each part.', fresh: true },
  { id: 'parallel', name: 'Parallel story', note: 'Two journeys in one scrolling world.', fresh: true },
]

const formatGroups = [
  { id: 'new', name: 'Short-form' },
  { id: 'classic', name: 'Classic' },
]
const groupOf = (id: string) => formats.find(f => f.id === id && !('fresh' in f) && f.id !== 'auto') ? 'classic' : 'new'

const stories = [
  { id: 'auto', name: 'Auto', note: 'Usually a narrator. Dialogue when characters need to talk, or a silent montage for some short-form ideas.' },
  { id: 'narrative', name: 'Narrative', note: 'A narrator tells the whole story. Characters do not speak.' },
  { id: 'dialogue', name: 'Dialogue', note: 'Characters talk to each other. There is no narrator.' },
  { id: 'montage', name: 'Montage', note: 'No voice. Short captions, motion and music carry the film.' },
]

const palettes = [
  { id: 'dusk_ember', name: 'Dusk ember', swatch: ['#3a5794', '#ffae5c', '#f4efe6', '#ff5a36'] },
  { id: 'earth_cobalt', name: 'Earth and cobalt', swatch: ['#8a5a34', '#a9dcff', '#3d7bff', '#ffcf33'] },
  { id: 'midnight_gold', name: 'Midnight gold', swatch: ['#1f2a4d', '#ffb347', '#38a3ff', '#ff6b4a'] },
  { id: 'clinic_teal', name: 'Clinic teal', swatch: ['#2f6f86', '#ffd2b0', '#ff8a4c', '#ff4d6d'] },
  { id: 'neon_grid', name: 'Neon grid', swatch: ['#2a2350', '#3fd0ff', '#ffb020', '#ff3d8b'] },
  { id: 'sunlit_grove', name: 'Sunlit grove', swatch: ['#3f7448', '#fff0b0', '#ff6a4a', '#ffd23f'] },
  { id: 'coral_sea', name: 'Coral sea', swatch: ['#1f6f9a', '#ffe0a0', '#ff6f59', '#ffe14d'] },
  { id: 'citrus_ink', name: 'Citrus ink', swatch: ['#39414f', '#ffd166', '#3ecf8e', '#ff7a1a'] },
  { id: 'rose_twilight', name: 'Rose twilight', swatch: ['#6a3f78', '#ffb36b', '#2ec4b6', '#ffd23f'] },
  { id: 'sand_indigo', name: 'Sand indigo', swatch: ['#a07e52', '#b4e0ff', '#3f35d6', '#ff3b5c'] },
]

const looks = [
  { id: 'auto', name: 'Auto', swatch: ['#7c6cf0', '#f2a93b', '#4fb39a'] },
  { id: 'vivid_ink', name: 'Vivid ink', swatch: ['#3a5794', '#ffae5c', '#ff5a36'] },
  { id: 'storybook', name: 'Storybook', swatch: ['#f3d9b1', '#e07a5f', '#81b29a'] },
  { id: 'bold_comic', name: 'Bold comic', swatch: ['#ffd23f', '#ee4266', '#1b1b1b'] },
  { id: 'flat_modern', name: 'Flat modern', swatch: ['#dfe7fd', '#4361ee', '#4cc9f0'] },
  { id: 'paper_cut', name: 'Paper cut', swatch: ['#efe6d8', '#c97b63', '#7a9e7e'] },
  { id: 'noir', name: 'Noir', swatch: ['#14151c', '#3a3d4d', '#c9a227'] },
  { id: 'stickman', name: 'Stickman', swatch: ['#fffdf8', '#2a1f2d', '#e85d4a'] },
]

const stages = [
  ['Concept', 'Three ideas are pitched and the strongest is chosen.'],
  ['Director', 'Cast, places, props and a beat-by-beat script.'],
  ['Editor', 'The spoken lines are graded and tightened.'],
  ['Choreography', 'Actions and camera moves land on spoken words.'],
  ['Render', 'Layered 2.5D scenes with music and sound effects.'],
]

export function buildParallaxStyle(format: string, look: string, captions: boolean, sound: boolean, story = 'auto', palette = 'auto') {
  const colour = palette === 'auto' ? '' : `|palette:${palette}`
  return `${PARALLAX_CLIP_TYPE}|format:${format}|look:${look}${colour}|story:${story}|captions:${captions || story === 'montage' ? 'on' : 'off'}|sound:${sound ? 'on' : 'off'}`
}

export function describeParallaxStyle(raw: string) {
  const opts = Object.fromEntries(raw.split('|').slice(1).map(part => part.split(':', 2) as [string, string]))
  const format = formats.find(f => f.id === opts.format)?.name ?? 'Auto'
  const look = looks.find(l => l.id === opts.look)?.name ?? 'Auto'
  const story = stories.find(s => s.id === opts.story)?.name ?? 'Auto'
  const palette = palettes.find(p => p.id === opts.palette)?.name
  return `${format} format · ${look} look · ${palette ? `${palette} colours · ` : ''}${story} storytelling`
}

function OptionPreview({ id, images, mix }: { id: string; images: Record<string, string>; mix: string[] }) {
  const shown = id === 'auto' ? mix : [id]
  return (
    <span className={`parallax-preview ${shown.length > 1 ? 'mix' : ''}`} aria-hidden="true">
      {shown.map(key => images[key] ? <img key={key} src={images[key]} alt="" draggable={false} /> : <i key={key} />)}
    </span>
  )
}

const PENDING_DIRECTION = 'parallax.pendingDirection'

function initialDirection() {
  const params = new URLSearchParams(location.search)
  const fromLink = ['prompt', 'format', 'look', 'story', 'palette'].some(key => params.has(key))
  const saved = fromLink ? null : sessionStorage.getItem(PENDING_DIRECTION)
  const [savedFormat, savedLook, savedStory, savedPalette] = saved?.split('|') ?? []
  const pick = (options: { id: string }[], value?: string | null) => options.find(o => o.id === value)?.id ?? 'auto'
  return {
    brief: (params.get('prompt')?.trim() || sessionStorage.getItem('parallax.pendingBrief') || '').slice(0, 1600),
    format: pick(formats, params.get('format') ?? savedFormat),
    look: pick(looks, params.get('look') ?? savedLook),
    story: pick(stories, params.get('story') ?? savedStory),
    palette: pick(palettes, params.get('palette') ?? savedPalette),
  }
}

type Props = {
  voices: Voice[]
  credits: CreditBalance
  user: User
  onCreated: (project: Project) => void
  navigate: (path: string) => void
  VoicePicker: ComponentType<{ voices: Voice[]; value: string; onChange: (id: string) => void }>
}

export function ParallaxStudioPage({ voices, credits, user, onCreated, navigate, VoicePicker }: Props) {
  const [initial] = useState(initialDirection)
  const [brief, setBrief] = useState(initial.brief)
  const [format, setFormat] = useState(initial.format)
  const [look, setLook] = useState(initial.look)
  const [story, setStory] = useState(initial.story)
  const [palette, setPalette] = useState(initial.palette)
  const [formatGroup, setFormatGroup] = useState(() => groupOf(initial.format))
  const montage = story === 'montage'
  const [captions, setCaptions] = useState(true)
  const [sound, setSound] = useState(true)
  const [language, setLanguage] = useState('English (US)')
  const [voiceId, setVoiceId] = useState('ai_auto')
  const [duration, setDuration] = useState(30)
  const [aspect, setAspect] = useState<AspectRatio>('9:16')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const previews = useParallaxPreviews(look)
  const style = buildParallaxStyle(format, look, captions, sound, story, palette)
  const cost = estimateCredits(PARALLAX_CLIP_TYPE, duration, style)
  const isFreePlan = user.plan.toLowerCase() === 'free'
  const needsUpgrade = isFreePlan || (user.subscriptionStatus !== undefined && user.subscriptionStatus !== 'active') || credits.remaining < cost
  const languages = [...new Set(voices.map(v => v.language).filter(l => l !== 'All'))]
  const family = (l: string) => l.split(' (')[0]
  const visibleVoices = voices.filter(v => v.id === 'ai_auto' || family(v.language) === family(language))
  const department: Department = ['explainer', 'history', 'how_it_works', 'comparison'].includes(format) ? 'learn' : ['promo', 'motivation', 'transformation'].includes(format) ? 'engage' : 'story'

  useEffect(() => {
    if (!visibleVoices.some(v => v.id === voiceId) && visibleVoices[0]) setVoiceId(visibleVoices[0].id)
  }, [voiceId, visibleVoices])

  function toPlans() {
    sessionStorage.setItem('parallax.pendingBrief', brief)
    sessionStorage.setItem(PENDING_DIRECTION, `${format}|${look}|${story}|${palette}`)
    navigate('/studio/credits?intent=parallax')
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    if (needsUpgrade) { toPlans(); return }
    setBusy(true)
    try {
      const input: CreateProjectInput = { brief, clipType: PARALLAX_CLIP_TYPE, department, language, voiceId, visualStyle: style, durationSeconds: duration, aspectRatio: aspect }
      const project = await api.createProject(input)
      sessionStorage.removeItem('parallax.pendingBrief')
      sessionStorage.removeItem(PENDING_DIRECTION)
      track('CreateProject', { clipType: PARALLAX_CLIP_TYPE, duration, aspect })
      onCreated(project)
      navigate(`/studio/projects/${project.id}`)
    } catch (reason) {
      if (reason instanceof Error && /(credits|render time|plan|402)/i.test(reason.message)) toPlans()
      else setError(reason instanceof Error ? reason.message : 'Could not start production')
    } finally { setBusy(false) }
  }

  return (
    <section className="studio-page create-page parallax-page">
      <div className="page-intro create-intro">
        <div>
          <p className="kicker">PARALLAX STUDIO / 2.5D ANIMATION</p>
          <h1>DEPTH IN<br /><em>EVERY FRAME.</em></h1>
        </div>
        <p>A separate studio with its own director and engine. Scenes are built in layers, the camera moves through them, and every action lands on the words being spoken.</p>
      </div>

      <ol className="parallax-stages" aria-label="How Parallax Studio works">
        {stages.map(([name, note], i) => <li key={name}><span>{String(i + 1).padStart(2, '0')}</span><b>{name}</b><small>{note}</small></li>)}
      </ol>

      {error && <div className="error-banner">{error}</div>}
      <form className="creation-form" onSubmit={submit}>
        <section className="brief-panel numbered-panel">
          <span className="panel-number">01</span>
          <div className="form-heading"><p className="kicker">THE IDEA</p><h2>WHAT SHOULD<br />WE FILM?</h2></div>
          <label className="brief-field">
            <span>Topic or brief</span>
            <textarea required minLength={10} maxLength={1600} value={brief} onChange={e => setBrief(e.target.value)} placeholder="Example: A shy lighthouse keeper and a lost robot learn to guide ships home together." />
            <small>{brief.length.toLocaleString()} / 1,600</small>
          </label>
        </section>

        <section className="direction-panel numbered-panel">
          <span className="panel-number">02</span>
          <div className="form-heading"><p className="kicker">DIRECTION</p><h2>FORMAT, LOOK<br />&amp; STORY.</h2></div>
          <div className="parallax-fields">
          <fieldset className="parallax-field">
            <legend>Format</legend>
            <div className="parallax-tabs" role="group" aria-label="Format group">
              {formatGroups.map(g => (
                <button type="button" key={g.id} aria-pressed={formatGroup === g.id} className={formatGroup === g.id ? 'active' : ''} onClick={() => setFormatGroup(g.id)}>
                  {g.name}{format !== 'auto' && groupOf(format) === g.id && formatGroup !== g.id && <span aria-label="(selected format)"> ●</span>}
                </button>
              ))}
            </div>
            <div className="parallax-grid">
              {formats.filter(f => f.id === 'auto' || groupOf(f.id) === formatGroup).map(f => (
                <button type="button" key={f.id} aria-pressed={format === f.id} className={`parallax-card ${format === f.id ? 'active' : ''}`} onClick={() => setFormat(f.id)}>
                  {previews.available && <OptionPreview id={f.id} images={previews.formats} mix={formatGroup === 'new' ? ['transformation', 'what_if', 'comparison', 'parallel'] : ['story', 'explainer', 'history', 'promo']} />}
                  <b>{f.name}</b><small>{f.note}</small>
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="parallax-field">
            <legend>Look</legend>
            <div className="parallax-grid four">
              {looks.map(l => (
                <button type="button" key={l.id} aria-pressed={look === l.id} className={`parallax-card ${look === l.id ? 'active' : ''}`} onClick={() => setLook(l.id)}>
                  {previews.available
                    ? <OptionPreview id={l.id} images={previews.looks} mix={['storybook', 'bold_comic', 'noir', 'stickman']} />
                    : <i className="parallax-swatch" aria-hidden="true">{l.swatch.map(c => <em key={c} style={{ background: c }} />)}</i>}
                  <b>{l.name}</b>
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="parallax-field">
            <legend>Colours <span className="parallax-legend-note">{palettes.find(p => p.id === palette)?.name ?? 'Picked from your topic'}</span></legend>
            <div className="parallax-palettes">
              <button type="button" aria-pressed={palette === 'auto'} className={`parallax-palette auto ${palette === 'auto' ? 'active' : ''}`} onClick={() => setPalette('auto')}>Auto</button>
              {palettes.map(p => (
                <button type="button" key={p.id} aria-pressed={palette === p.id} aria-label={p.name} title={p.name} className={`parallax-palette ${palette === p.id ? 'active' : ''}`} onClick={() => setPalette(p.id)}>
                  {p.swatch.map(c => <i key={c} style={{ background: c }} />)}
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset className="parallax-field">
            <legend>Storytelling</legend>
            <div className="parallax-grid four">
              {stories.map(s => (
                <button type="button" key={s.id} aria-pressed={story === s.id} className={`parallax-card ${story === s.id ? 'active' : ''}`} onClick={() => setStory(s.id)}>
                  <b>{s.name}</b><small>{s.note}</small>
                </button>
              ))}
            </div>
          </fieldset>
          </div>
        </section>

        <section className="direction-panel numbered-panel">
          <span className="panel-number">03</span>
          <div className="form-heading"><p className="kicker">PRODUCTION SETUP</p><h2>VOICE, SOUND<br />&amp; FRAME.</h2></div>
          <div className="direction-grid">
            <fieldset><legend>{montage ? 'Caption language' : 'Voice language'}</legend><select value={language} onChange={e => setLanguage(e.target.value)}>{languages.map(v => <option key={v}>{v}</option>)}</select></fieldset>
            {montage
              ? <fieldset><legend>Voice &amp; captions</legend><small className="parallax-note">Montage has no voice, and its captions are always on.</small></fieldset>
              : <VoicePicker voices={visibleVoices} value={voiceId} onChange={setVoiceId} />}
            {!montage && <fieldset><legend>Captions</legend><div className="choice-row">{[true, false].map(v => <button type="button" key={String(v)} aria-pressed={captions === v} className={`choice ${captions === v ? 'active' : ''}`} onClick={() => setCaptions(v)}>{v ? 'On' : 'Off'}</button>)}</div></fieldset>}
            <fieldset><legend>Music &amp; sound effects</legend><div className="choice-row">{[true, false].map(v => <button type="button" key={String(v)} aria-pressed={sound === v} className={`choice ${sound === v ? 'active' : ''}`} onClick={() => setSound(v)}>{v ? 'On' : 'Off'}</button>)}</div></fieldset>
            <fieldset><legend>Duration</legend><div className="choice-row duration-choices">{[15, 30, 45, 60].map(v => <span className="duration-choice" key={v}><button type="button" aria-pressed={duration === v} className={`choice ${duration === v ? 'active' : ''}`} onClick={() => setDuration(v)}>{v} sec</button></span>)}</div>{isFreePlan && <small className="free-duration-note">Choose a Starter, Creator, or Studio plan to generate videos.</small>}</fieldset>
            <fieldset><legend>Frame</legend><div className="choice-row frame-choices">{(['9:16', '1:1', '16:9'] as AspectRatio[]).map(v => <button type="button" key={v} aria-pressed={aspect === v} className={`choice ${aspect === v ? 'active' : ''}`} onClick={() => setAspect(v)}><i className={`frame ${v === '9:16' ? 'vertical' : v === '1:1' ? 'square' : 'wide'}`} />{v}</button>)}</div></fieldset>
          </div>
        </section>

        <section className="launch-panel">
          <div>
            <p className="kicker">READY FOR PRODUCTION</p>
            <h2>PARALLAX STUDIO<br />TAKES IT FROM HERE<span>.</span></h2>
            <p>{describeParallaxStyle(style)}. Captions {captions || montage ? 'on' : 'off'}, music and effects {sound ? 'on' : 'off'}.</p>
          </div>
          <div className="launch-ticket">
            <span>ESTIMATED RENDER TIME</span>
            <strong>{formatRenderTime(cost).toUpperCase()}</strong>
            <small>Reserved once generation starts. Automatically released if an unrecoverable error cancels the video.</small>
            <button className="lime-button" disabled={busy}>{busy ? 'Sending to studio…' : needsUpgrade ? 'Choose a plan' : 'Create 2.5D video'} <span>↗</span></button>
          </div>
        </section>
      </form>
    </section>
  )
}
