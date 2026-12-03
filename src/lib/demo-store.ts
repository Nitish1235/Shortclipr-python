import type { AdminJob, CreateProjectInput, CreditBalance, Project, ShowcaseClip, User, Voice } from '../types'
import { estimateCredits } from '../data/catalog'

const PROJECTS_KEY = 'shortclipr.projects.v2'
const SHOWCASE_KEY = 'shortclipr.showcase.v2'
const CREDITS_KEY = 'shortclipr.render-time.v5'

const now = () => new Date().toISOString()
const read = <T,>(key: string, fallback: T): T => {
  try { return JSON.parse(localStorage.getItem(key) ?? '') as T } catch { return fallback }
}
const write = (key: string, value: unknown) => localStorage.setItem(key, JSON.stringify(value))

const starterProjects: Project[] = [
  { id:'demo-job-gps', title:'How GPS Satellites Bend Time', brief:'Explain how atomic clocks on GPS satellites adjust for relativity every day.', clipType:'Animated Explainer', department:'learn', language:'English (US)', voiceId:'af_bella', visualStyle:'Editorial 2D Cinema', durationSeconds:45, aspectRatio:'9:16', status:'complete', progress:100, creditsReserved:45, posterUrl:'/clip-types/animated-explainer.jpg', createdAt:now(), updatedAt:now() },
  { id:'demo-job-cosmos', title:'Zoom From a Cell to the Universe', brief:'Continuous cosmic scale journey from a single human cell out to galaxy clusters.', clipType:'Space & Scale Journey', department:'learn', language:'English (US)', voiceId:'am_adam', visualStyle:'Isometric Miniature Cinema', durationSeconds:58, aspectRatio:'9:16', status:'complete', progress:100, creditsReserved:58, posterUrl:'/clip-types/space-scale-journey.jpg', createdAt:now(), updatedAt:now() },
  { id:'demo-job-shadow', title:'The Shadow That Moved Alone', brief:'A moody horror short where a hallway shadow steps out of sync with its owner.', clipType:'Horror Short', department:'story', language:'English (US)', voiceId:'bm_george', visualStyle:'Dark Noir Mystery', durationSeconds:49, aspectRatio:'9:16', status:'complete', progress:100, creditsReserved:49, posterUrl:'/clip-types/horror-short.jpg', createdAt:now(), updatedAt:now() },
  { id:'demo-job-press', title:'The 3-Pass Triangle Breaking a Press', brief:'Tactical breakdown of how a three-pass triangle splits a high defensive press.', clipType:'Sports Tactics', department:'engage', language:'English (US)', voiceId:'am_michael', visualStyle:'Cinematic Blueprint', durationSeconds:38, aspectRatio:'9:16', status:'complete', progress:100, creditsReserved:38, posterUrl:'/clip-types/sports-tactics.jpg', createdAt:now(), updatedAt:now() }
]

const starterClips: ShowcaseClip[] = [
  { id:'specimen-moon', title:'One Night. No Moon.', description:'A suspense layout specimen. Replace it from Admin with a real exported film.', department:'story', aspectRatio:'9:16', videoUrl:'', posterUrl:'/clip-types/horror-short.jpg', published:true, featured:true, landingVisible:true, sortOrder:1, createdAt:now() },
  { id:'specimen-forever', title:'How Far Is Forever?', description:'A scale-journey specimen for the studio reel.', department:'learn', aspectRatio:'9:16', videoUrl:'', posterUrl:'/clip-types/space-scale-journey.jpg', published:true, featured:false, sortOrder:2, createdAt:now() }
]

export const demoStore = {
  user(): User { return { id:'demo-user', email:'studio@shortclipr.com', fullName:'Nitish', plan:'free', isAdmin:true } },
  projects(): Project[] { return read(PROJECTS_KEY, starterProjects) },
  adminJobs(): AdminJob[] { return this.projects().filter(project=>project.status==='complete').map(project=>({...project,ownerEmail:'creator@shortclipr.com',ownerName:'ShortClipr creator'})) },
  saveProjects(projects: Project[]) { write(PROJECTS_KEY, projects) },
  project(id: string): Project | undefined { return this.projects().find((project) => project.id === id) },
  createProject(input: CreateProjectInput): Project {
    const title = input.brief.split(/[.!?\n]/)[0].slice(0, 76) || 'Untitled production'
    const project: Project = { id:crypto.randomUUID(), title, ...input, status:'queued', progress:2, creditsReserved:estimateCredits(input.clipType,input.durationSeconds,input.visualStyle), createdAt:now(), updatedAt:now() }
    const projects = [project, ...this.projects()]
    write(PROJECTS_KEY, projects)
    const credits = this.credits(); credits.used = Math.min(credits.total, credits.used + project.creditsReserved); credits.remaining = Math.max(0, credits.total - credits.used); write(CREDITS_KEY, credits)
    return project
  },
  credits(): CreditBalance { const value=read(CREDITS_KEY,{total:0,used:0,remaining:0}); return {...value,remaining:Math.max(0,value.total-value.used)} },
  voices(): Voice[] { return [
    {id:'ai_auto',name:'✦ AI Auto (Smart Multi-Voice Cast)',language:'All',gender:'Auto',ageGroup:'Auto',accent:'Auto',description:'AI automatically casts the best narrator + distinct character voices matching your story.'},
    {id:'flux-hannah-en',name:'Hannah',language:'English (US)',gender:'Female',ageGroup:'Young',accent:'American',description:'Clear, confident, thoughtful, pleasant — storytelling & casual narration'},
    {id:'flux-brooke-en',name:'Brooke',language:'English (US)',gender:'Female',ageGroup:'Young',accent:'American',description:'Energetic, intelligent, fast-paced — comedy & lively characters'},
    {id:'flux-sienna-en',name:'Sienna',language:'English (US)',gender:'Female',ageGroup:'Young Adult',accent:'American',description:'Warm, caring, clear & modern — versatile narrator and lead'},
    {id:'flux-haley-en',name:'Haley',language:'English (US)',gender:'Female',ageGroup:'Young Adult',accent:'American',description:'Warm, expressive & precise — engaging narrative and dialogue'},
    {id:'flux-alexis-en',name:'Alexis',language:'English (US)',gender:'Female',ageGroup:'Adult',accent:'American',description:'Calm, clear, authoritative & empathetic — adult lead or explainer'},
    {id:'flux-cole-en',name:'Cole',language:'English (US)',gender:'Male',ageGroup:'Young',accent:'American',description:'Friendly, clear, energetic & engaging — young heroes & comedy'},
    {id:'flux-drew-en',name:'Drew',language:'English (US)',gender:'Male',ageGroup:'Young',accent:'American',description:'Confident, relaxed, smooth & calm — cool young lead'},
    {id:'flux-kit-en',name:'Kit',language:'English (UK)',gender:'Male',ageGroup:'Young Adult',accent:'British',description:'Friendly, energetic British voice — witty narrator & storytelling'},
    {id:'flux-jack-en',name:'Jack',language:'English (UK)',gender:'Male',ageGroup:'Adult',accent:'British',description:'Confident, thoughtful British voice — documentary & cinema'},
    {id:'flux-cliff-en',name:'Cliff',language:'English (US)',gender:'Male',ageGroup:'Mature',accent:'American',description:'Deep, confident, calm & raspy — dramatic narrator, mentor or parent'},
    {id:'aura-2-celeste-es',name:'Celeste',language:'Spanish',gender:'Female',ageGroup:'Young Adult',accent:'Colombian',description:'Expressive Spanish female — lively storytelling'},
    {id:'aura-2-diana-es',name:'Diana',language:'Spanish',gender:'Female',ageGroup:'Adult',accent:'Latin American',description:'Clear bilingual Spanish/English female narrator'},
    {id:'aura-2-javier-es',name:'Javier',language:'Spanish',gender:'Male',ageGroup:'Adult',accent:'Latin American',description:'Confident bilingual Spanish/English male narrator'},
    {id:'aura-2-agathe-fr',name:'Agathe',language:'French',gender:'Female',ageGroup:'Adult',accent:'French',description:'Clear, expressive French female narrator'},
    {id:'aura-2-julius-de',name:'Julius',language:'German',gender:'Male',ageGroup:'Adult',accent:'German',description:'Confident, articulate German male narrator'},
    {id:'aura-2-melia-it',name:'Melia',language:'Italian',gender:'Female',ageGroup:'Young Adult',accent:'Italian',description:'Warm, expressive Italian female narrator'},
    {id:'aura-2-beatrix-nl',name:'Beatrix',language:'Dutch',gender:'Female',ageGroup:'Adult',accent:'Dutch',description:'Clear, composed Dutch female narrator'},
    {id:'aura-2-uzume-ja',name:'Uzume',language:'Japanese',gender:'Female',ageGroup:'Young Adult',accent:'Japanese',description:'Expressive Japanese female — anime & storytelling'}
  ] },
  showcase(): ShowcaseClip[] { return read(SHOWCASE_KEY, starterClips) },
  saveShowcase(clips: ShowcaseClip[]) { write(SHOWCASE_KEY, clips) }
}
