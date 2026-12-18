import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { api, apiConfigured, demoMode } from './lib/api'
import { animeMoreSubgroups, buildVisualStyleString, captionStyles, clipTypes, comicStyleModifiers, departmentCopy, estimateCredits, styleCategories, type AnimeMoreSubgroupId, type StyleCategoryId } from './data/catalog'
import { allPlans, formatRenderTime, paidPlans, type PaidPlanId } from './data/plans'
import { track, trackPage } from './lib/tracking'
import type { AdminJob, AspectRatio, CreateProjectInput, CreditBalance, Department, FormatPromptItem, FormatPromptPlaceholder, LandingMedia, LandingMediaRevision, LandingMediaSlot, Project, ShowcaseClip, User, Voice, WorkerFleetStatus } from './types'

declare global {
  interface Window {
    google?: { accounts: { id: { initialize(input:{client_id:string;callback:(result:{credential:string})=>void}):void; renderButton(element:HTMLElement,options:Record<string,unknown>):void; disableAutoSelect():void } } }
  }
}

const navItems = [
  ['/studio','⌂','Overview'],['/studio/create','✦','Create video'],['/studio/projects','▤','My projects'],['/studio/screening','▶','Screening room'],['/studio/credits','◒','Render time & plan']
] as const

const statusName = (status:Project['status']) => ({queued:'Queued',planning:'Planning',rendering:'Rendering',complete:'Complete',failed:'Cancelled',cancelled:'Cancelled',draft:'Draft'}[status])
const departmentName = (department:Department) => departmentCopy[department].title

function usePathname(){
  const [path,setPath]=useState(location.pathname)
  useEffect(()=>{const handler=()=>setPath(location.pathname);addEventListener('popstate',handler);return()=>removeEventListener('popstate',handler)},[])
  return path
}

function go(path:string){history.pushState({},'',path);dispatchEvent(new PopStateEvent('popstate'))}

function Link({to,children,className}: {to:string;children:ReactNode;className?:string}){
  return <a href={to} className={className} onClick={(event)=>{if(!event.metaKey&&!event.ctrlKey){event.preventDefault();go(to)}}}>{children}</a>
}

function LoginPage({onLogin}:{onLogin:(user:User)=>void}){
  const [error,setError]=useState('')
  const googleSlotRef=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    const clientId=import.meta.env.VITE_GOOGLE_CLIENT_ID
    if(!clientId)return
    let script:HTMLScriptElement|undefined
    const drawButton=()=>{const slot=googleSlotRef.current;if(!slot||!window.google?.accounts.id)return;slot.replaceChildren();window.google.accounts.id.renderButton(slot,{theme:'filled_black',size:'large',shape:'rectangular',width:Math.max(240,Math.min(320,Math.floor(slot.clientWidth||320)))} )}
    const initialise=()=>{window.google?.accounts.id.initialize({client_id:clientId,callback:async({credential})=>{try{onLogin(await api.authenticateGoogle(credential));track('SignUp',{method:'google'})}catch(reason){setError(reason instanceof Error?reason.message:'Sign-in failed')}}});requestAnimationFrame(drawButton)}
    if(window.google?.accounts.id)initialise();else{script=document.createElement('script');script.src='https://accounts.google.com/gsi/client';script.async=true;script.onload=initialise;document.head.append(script)}
    addEventListener('resize',drawButton)
    return()=>{removeEventListener('resize',drawButton);script?.remove()}
  },[onLogin])
  return <main className="auth-screen"><section className="auth-art"><span>SHORTCLIPR / CREATIVE STUDIO</span><h1>IDEA IN.<br/>FILM OUT.</h1><b>A STORY MACHINE FOR EVERYONE.</b></section><section className="auth-card"><img src="/logo.svg?v=20261201" width="42" height="42" alt=""/><h2>ENTER THE<br/>STUDIO.</h2><p>Sign in to create, track and collect your animated shorts. Your existing ShortClipr Google account stays the same.</p>{error&&<div className="error-banner">{error}</div>}{!apiConfigured&&!demoMode&&<div className="error-banner">This build is missing its API connection. Set VITE_API_URL before release.</div>}<div className="google-slot" ref={googleSlotRef}>{!import.meta.env.VITE_GOOGLE_CLIENT_ID&&<span>Google login becomes available when VITE_GOOGLE_CLIENT_ID is configured.</span>}</div>{demoMode&&<button className="lime-button demo-enter" onClick={()=>onLogin({id:'demo',email:'studio@shortclipr.com',fullName:'Nitish',plan:'free',isAdmin:false})}>Enter local demo <span>↗</span></button>}</section></main>
}

const mobileNavLabels: Record<string, string> = {
  '/studio': 'Home',
  '/studio/create': 'Create',
  '/studio/projects': 'Projects',
  '/studio/screening': 'Screen',
  '/studio/credits': 'Plan',
}

function StudioShell({path,user,credits,children,onSignOut}:{path:string;user:User;credits:CreditBalance;children:ReactNode;onSignOut:()=>void}){
  const [open,setOpen]=useState(false)
  const [accountOpen,setAccountOpen]=useState(false)
  const accountRef=useRef<HTMLDivElement>(null)
  const active=(to:string)=>to==='/studio'?path==='/studio':path.startsWith(to)
  const creditRatio=credits.total?credits.remaining/credits.total*100:0
  const initials=user.fullName.split(' ').map(value=>value[0]).join('').slice(0,2).toUpperCase()
  const closeAccount=()=>setAccountOpen(false)
  const openAccountRoute=(to:string)=>{closeAccount();setOpen(false);go(to)}
  const signOut=()=>{api.signOut();window.google?.accounts.id.disableAutoSelect();closeAccount();setOpen(false);onSignOut();go('/studio')}
  useEffect(()=>{
    setOpen(false)
    setAccountOpen(false)
  },[path])
  useEffect(()=>{
    if(!open)return
    const prevOverflow=document.body.style.overflow
    document.body.style.overflow='hidden'
    const onKeyDown=(event:KeyboardEvent)=>{if(event.key==='Escape')setOpen(false)}
    document.addEventListener('keydown',onKeyDown)
    return()=>{document.body.style.overflow=prevOverflow;document.removeEventListener('keydown',onKeyDown)}
  },[open])
  useEffect(()=>{
    if(!accountOpen)return
    const onPointerDown=(event:PointerEvent)=>{if(accountRef.current&&!accountRef.current.contains(event.target as Node))closeAccount()}
    const onKeyDown=(event:KeyboardEvent)=>{if(event.key==='Escape')closeAccount()}
    document.addEventListener('pointerdown',onPointerDown)
    document.addEventListener('keydown',onKeyDown)
    return()=>{document.removeEventListener('pointerdown',onPointerDown);document.removeEventListener('keydown',onKeyDown)}
  },[accountOpen])
  return <div className="studio-shell">{open&&<div className="drawer-backdrop" aria-hidden="true" onClick={()=>setOpen(false)}/>}<aside className={`rail ${open?'open':''}`} aria-label="Studio sidebar"><div className="rail-head"><a className="wordmark" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt=""/><span>ShortClipr<i>.</i></span></a><button type="button" className="rail-close" onClick={()=>setOpen(false)} aria-label="Close menu">×</button></div><Link className="new-film" to="/studio/create"><span>+</span> Start a new film</Link><nav className="rail-nav" aria-label="Studio navigation"><p>Control room</p>{navItems.slice(0,4).map(([to,icon,label],index)=><Link key={to} to={to} className={active(to)?'active':''}><span className="nav-mark">{icon}</span>{label}<small>0{index+1}</small></Link>)}<p>Studio account</p>{navItems.slice(4).map(([to,icon,label],index)=><Link key={to} to={to} className={active(to)?'active':''}><span className="nav-mark">{icon}</span>{label}<small>0{index+5}</small></Link>)}{user.isAdmin&&<Link to="/admin"><span className="nav-mark">⚙</span>Owner console<small>ADM</small></Link>}</nav><div className="rail-foot"><div className="mini-credit"><span><b>{formatRenderTime(credits.remaining)}</b> render time left</span><i><em style={{width:`${creditRatio}%`}}/></i></div><Link className="profile-button" to="/studio/credits"><span>{initials}</span><b>{user.fullName}</b><small>{user.plan} plan</small><i>→</i></Link></div></aside><div className="workbench"><header className="topbar"><button type="button" className="menu-button" onClick={()=>setOpen(true)} aria-label="Open menu" aria-expanded={open}>☰</button><div className="topbar-brand"><span className="live-dot"/><b>SHORTCLIPR / CREATIVE STUDIO</b><small>{path.replaceAll('/',' / ').toUpperCase()}</small></div><div className="top-actions"><Link className="search-button" to="/studio/projects"><span aria-hidden="true">⌕</span><span>Find a project</span><kbd>Ctrl K</kbd></Link><Link className="top-credit-link" to="/studio/credits" aria-label={`View render time and plan; ${formatRenderTime(credits.remaining)} remaining`}><b>{formatRenderTime(credits.remaining)}</b><small>render time</small></Link><div className="account-menu" ref={accountRef}><button className="account-trigger" type="button" aria-expanded={accountOpen} aria-haspopup="menu" aria-label={`Account menu for ${user.fullName}`} onClick={()=>setAccountOpen(value=>!value)}><span className="top-avatar">{initials}</span><span className="account-trigger-copy"><b>{user.fullName}</b><small>{user.plan} plan</small></span><span className="account-chevron" aria-hidden="true">⌄</span></button>{accountOpen&&<div className="account-popover" role="menu"><div className="account-popover-head"><span className="account-avatar-large">{initials}</span><div><b>{user.fullName}</b><small>{user.email}</small></div></div><div className="account-plan"><span>Current plan</span><b>{user.plan}</b><small>{formatRenderTime(credits.remaining)} render time remaining</small></div><button type="button" role="menuitem" onClick={()=>openAccountRoute('/studio/credits')}>Plan &amp; render time <span>→</span></button><button type="button" role="menuitem" onClick={()=>openAccountRoute('/studio/create')}>Create a video <span>↗</span></button><button className="sign-out-button" type="button" role="menuitem" onClick={signOut}>Sign out <span>↗</span></button></div>}</div></div></header><main id="studio-main">{children}</main><nav className="mobile-bottom-nav" aria-label="Mobile studio navigation">{navItems.map(([to,icon,label])=><Link key={to} to={to} className={`mobile-bottom-link ${active(to)?'active':''} ${to==='/studio/create'?'is-create':''}`}><span className="mobile-bottom-icon" aria-hidden="true">{icon}</span><span>{mobileNavLabels[to]??label}</span></Link>)}</nav></div></div>
}


type AdminSectionId = 'overview' | 'jobs' | 'library' | 'sections' | 'thumbnails' | 'assets' | 'prompts' | 'workers' | 'voices'

const adminNavItems: ReadonlyArray<{ id: AdminSectionId; icon: string; label: string; group: 'content' | 'landing' | 'system' }> = [
  { id: 'overview', icon: '⌂', label: 'Overview', group: 'content' },
  { id: 'jobs', icon: '▶', label: 'Video history', group: 'content' },
  { id: 'library', icon: '▤', label: 'Video library', group: 'content' },
  { id: 'sections', icon: '◫', label: 'Landing sections', group: 'landing' },
  { id: 'thumbnails', icon: '⊞', label: 'Landing thumbnails', group: 'landing' },
  { id: 'assets', icon: '◈', label: 'Public page assets', group: 'landing' },
  { id: 'prompts', icon: '✦', label: 'Format prompts', group: 'system' },
  { id: 'workers', icon: '⚡', label: 'Worker capacity', group: 'system' },
  { id: 'voices', icon: '♫', label: 'Voice previews', group: 'system' },
]

function isAdminSectionId(value: string | null): value is AdminSectionId {
  return Boolean(value && adminNavItems.some(item => item.id === value))
}

function AdminShell({user,activeSection,onSelectSection,children,onSignOut}:{user:User;activeSection:AdminSectionId;onSelectSection:(id:AdminSectionId)=>void;children:ReactNode;onSignOut:()=>void}){
  const [mobileOpen,setMobileOpen]=useState(false)
  const signOut=()=>{api.signOut();window.google?.accounts.id.disableAutoSelect();setMobileOpen(false);onSignOut();go('/login')}
  const activeMeta=adminNavItems.find(item=>item.id===activeSection)??adminNavItems[0]
  const pick=(id:AdminSectionId)=>{onSelectSection(id);setMobileOpen(false);window.scrollTo({top:0,behavior:'smooth'})}
  useEffect(()=>{
    if(!mobileOpen)return
    const prevOverflow=document.body.style.overflow
    document.body.style.overflow='hidden'
    const onKeyDown=(event:KeyboardEvent)=>{if(event.key==='Escape')setMobileOpen(false)}
    document.addEventListener('keydown',onKeyDown)
    return()=>{document.body.style.overflow=prevOverflow;document.removeEventListener('keydown',onKeyDown)}
  },[mobileOpen])
  return <div className="admin-console">
    {mobileOpen&&<div className="drawer-backdrop" aria-hidden="true" onClick={()=>setMobileOpen(false)}/>}
    <aside className={`admin-console-sidebar ${mobileOpen?'is-open':''}`}>
      <div className="admin-sidebar-top">
        <a className="admin-console-brand" href="/animation-maker/"><img src="/logo.svg?v=20261201" alt=""/><span>ShortClipr <small>OWNER</small></span></a>
        <button type="button" className="admin-mobile-close" onClick={()=>setMobileOpen(false)} aria-label="Close admin menu">×</button>
      </div>
      <nav className="admin-console-nav" aria-label="Admin sections">
        <p className="admin-nav-group-label">Media &amp; Clips</p>
        {adminNavItems.filter(i=>i.group==='content').map(item=><button type="button" key={item.id} className={activeSection===item.id?'active':''} onClick={()=>pick(item.id)}><span className="admin-nav-icon">{item.icon}</span><b>{item.label}</b></button>)}
        <p className="admin-nav-group-label">Landing &amp; Public Site</p>
        {adminNavItems.filter(i=>i.group==='landing').map(item=><button type="button" key={item.id} className={activeSection===item.id?'active':''} onClick={()=>pick(item.id)}><span className="admin-nav-icon">{item.icon}</span><b>{item.label}</b></button>)}
        <p className="admin-nav-group-label">Engine &amp; Operations</p>
        {adminNavItems.filter(i=>i.group==='system').map(item=><button type="button" key={item.id} className={activeSection===item.id?'active':''} onClick={()=>pick(item.id)}><span className="admin-nav-icon">{item.icon}</span><b>{item.label}</b></button>)}
      </nav>
      <div className="admin-console-sidebar-foot">
        <Link to="/studio">Creator studio ↗</Link>
        <a href="/animation-maker/">View public site ↗</a>
        <button type="button" onClick={signOut}>Sign out ↗</button>
      </div>
    </aside>
    <div className="admin-console-main">
      <header className="admin-console-topbar">
        <div className="admin-topbar-left">
          <button type="button" className="admin-mobile-toggle" onClick={()=>setMobileOpen(true)} aria-label="Open admin menu">☰</button>
          <div>
            <strong>{activeMeta.label}</strong>
            <small>Owner Console · {user.fullName} ({user.email})</small>
          </div>
        </div>
        <div className="admin-console-topbar-actions">
          <a href="/animation-maker/" target="_blank" rel="noreferrer">Live landing page ↗</a>
          <button type="button" onClick={signOut}>Sign out</button>
        </div>
      </header>
      <main className="admin-console-content">{children}</main>
    </div>
  </div>
}

function ProjectRows({projects,limit}:{projects:Project[];limit?:number}){
  const shown=limit?projects.slice(0,limit):projects
  if(!shown.length)return <div className="empty-row">No productions in this view yet.</div>
  return <div className="project-table">{shown.map(project=><article className="project-row" key={project.id} onClick={()=>go(`/studio/projects/${project.id}`)}><div className="project-thumb">{project.clipType.slice(0,2).toUpperCase()}</div><div className="project-title"><b>{project.title}</b><small>{project.clipType}</small></div><div className="project-cell">{project.aspectRatio}<small>{project.durationSeconds} sec</small></div><div className="project-cell">{new Date(project.updatedAt).toLocaleDateString()}<small>Last updated</small></div><div><span className={`status-pill ${project.status}`}>{statusName(project.status)}</span>{project.status!=='complete'&&<div className="progress-track"><i style={{width:`${project.progress}%`}}/></div>}</div><button className="row-more" aria-label="Project actions">•••</button></article>)}</div>
}

function Poster({clip,className='video-poster'}:{clip:ShowcaseClip;className?:string}){
  return <div className={className} style={clip.posterUrl?{backgroundImage:`url(${clip.posterUrl})`}:undefined}><span className="play-mini">▶</span>{!clip.posterUrl&&<b className="poster-generated">{clip.title}</b>}</div>
}

function OverviewPage({projects,credits,showcase}:{projects:Project[];credits:CreditBalance;showcase:ShowcaseClip[]}){
  const ratio=credits.total?credits.remaining/credits.total*100:0
  return <section className="studio-page overview-page"><div className="page-intro overview-intro"><div><p className="kicker">01 / THE CONTROL ROOM</p><h1>GOOD MORNING.<br/><em>WHAT ARE WE MAKING?</em></h1></div><p className="hand-note">Your idea.<br/>Our whole studio. ↙</p></div><div className="command-grid"><article className="quick-create"><div className="panel-label"><span>NEW PRODUCTION</span><small>FINAL OUTPUT ONLY</small></div><h2>PUT AN IDEA<br/>IN MOTION<span>.</span></h2><p>Start with a topic or brief. The studio handles scenes, voice, animation and final assembly.</p><Link className="ink-button" to="/studio/create">Open the creation desk <span>↗</span></Link><div className="orbit-art" aria-hidden="true"><i/><i/><i/><b>60<small>SEC</small></b></div></article><article className="credit-card"><div className="panel-label"><span>RENDER TIME</span><small>{credits.cycleEndsAt?'CURRENT CYCLE':'DEMO ACCOUNT'}</small></div><div className="credit-number"><strong>{formatRenderTime(credits.remaining)}</strong><span>render time<br/>remaining</span></div><div className="credit-meter"><i style={{width:`${ratio}%`}}/></div><div className="credit-split"><span><small>USED</small><b>{formatRenderTime(credits.used)}</b></span><span><small>MONTHLY TOTAL</small><b>{formatRenderTime(credits.total)}</b></span></div><Link to="/studio/credits">See usage & plan <span>→</span></Link></article></div><section className="recent-block"><div className="section-heading"><div><p className="kicker">ON THE EDITING TABLE</p><h2>RECENT PRODUCTIONS.</h2></div><Link to="/studio/projects">View every project <span>↗</span></Link></div><ProjectRows projects={projects} limit={3}/></section><section className="dashboard-pricing"><div className="dashboard-pricing-copy"><p className="kicker">MONTHLY RENDER TIME</p><h2>MAKE ROOM<br/><em>FOR THE NEXT CUT.</em></h2><p>Every plan is a clear monthly render-time allowance. Choose Starter, Creator, or Studio through verified secure checkout to start generating.</p></div>{paidPlans.map(plan=><article className={plan.featured?'dash-plan-featured':''} key={plan.id}><span>{plan.name.toUpperCase()} / ${plan.price} MONTHLY</span><b>{formatRenderTime(plan.monthlySeconds).toUpperCase()}<br/>RENDER TIME</b><small>{plan.description}</small><Link to="/studio/credits">Choose {plan.name} <i>↗</i></Link></article>)}</section><section className="screening-peek"><div className="screening-copy"><p className="kicker">NOW SCREENING</p><h2>REAL CLIPS.<br/><em>FROM THE STUDIO.</em></h2><p>Published work from the Admin media desk appears here automatically—ready to play, study and share.</p><Link className="paper-button" to="/studio/screening">Enter the screening room <span>↗</span></Link></div><div className="screening-stack">{showcase.slice(0,3).map(clip=><button key={clip.id} className="stack-card" style={clip.posterUrl?{backgroundImage:`url(${clip.posterUrl})`}:undefined}><span>{departmentName(clip.department)} / {clip.aspectRatio}</span><i>▶</i><b>{clip.title}</b></button>)}</div></section></section>
}

function VoicePicker({voices,value,onChange}:{voices:Voice[];value:string;onChange:(voiceId:string)=>void}){
  const [open,setOpen]=useState(false)
  const [playingId,setPlayingId]=useState('')
  const [genderFilter,setGenderFilter]=useState('All')
  const [ageFilter,setAgeFilter]=useState('All')
  const rootRef=useRef<HTMLDivElement>(null)
  const audioRef=useRef<HTMLAudioElement|null>(null)
  const selected=voices.find(voice=>voice.id===value)??voices[0]
  const filtered=voices.filter(v=>v.id==='ai_auto'||((genderFilter==='All'||v.gender===genderFilter)&&(ageFilter==='All'||v.ageGroup===ageFilter)))
  const ages=['All',...new Set(voices.map(v=>v.ageGroup).filter((a):a is string=>Boolean(a)&&a!=='Auto'))]

  const stopPreview=useCallback(()=>{
    if(audioRef.current){audioRef.current.pause();audioRef.current.currentTime=0;audioRef.current=null}
    setPlayingId('')
  },[])

  const togglePreview=useCallback(async(voice:Voice)=>{
    if(!voice.previewUrl)return
    if(playingId===voice.id){stopPreview();return}
    stopPreview()
    const audio=new Audio(voice.previewUrl)
    audioRef.current=audio
    setPlayingId(voice.id)
    audio.onended=()=>{audioRef.current=null;setPlayingId('')}
    audio.onerror=()=>{audioRef.current=null;setPlayingId('')}
    try{await audio.play()}catch{audioRef.current=null;setPlayingId('')}
  },[playingId,stopPreview])

  useEffect(()=>{
    const close=(event:PointerEvent)=>{if(rootRef.current&&!rootRef.current.contains(event.target as Node))setOpen(false)}
    const escape=(event:KeyboardEvent)=>{if(event.key==='Escape')setOpen(false)}
    document.addEventListener('pointerdown',close)
    document.addEventListener('keydown',escape)
    return()=>{document.removeEventListener('pointerdown',close);document.removeEventListener('keydown',escape)}
  },[])
  useEffect(()=>()=>{audioRef.current?.pause()},[])

  const metaTag=(v?:Voice)=>v&&v.id!=='ai_auto'?[v.gender,v.ageGroup,v.accent].filter(Boolean).join(' · '):''
  return <fieldset className="voice-picker-field"><legend>Narration &amp; character voices</legend><div className={`voice-picker ${open?'open':''}`} ref={rootRef}><div className="voice-picker-control"><button type="button" className="voice-picker-trigger" aria-haspopup="listbox" aria-expanded={open} onClick={()=>setOpen(current=>!current)}><span><b>{selected?.name??'Choose a voice'}</b><small>{metaTag(selected)?`${metaTag(selected)} — ${selected?.description??''}`:(selected?.description??selected?.language??'Select from Deepgram Flux voices')}</small></span><i aria-hidden="true">⌄</i></button>{selected?.previewUrl&&<button type="button" className={`voice-selected-play ${playingId===selected.id?'playing':''}`} onClick={()=>togglePreview(selected)} aria-label={`${playingId===selected.id?'Stop':'Preview'} ${selected.name}`}>{playingId===selected.id?'■':'▶'}</button>}</div>{open&&<div className="voice-options" role="listbox" aria-label="Deepgram Flux voices"><div className="voice-filter-bar">{(['All','Female','Male'] as const).map(g=><button key={g} type="button" className={`voice-filter-chip ${genderFilter===g?'is-active':''}`} onClick={()=>setGenderFilter(g)}>{g}</button>)}{ages.length>1&&ages.map(a=><button key={a} type="button" className={`voice-filter-chip is-secondary ${ageFilter===a?'is-active':''}`} onClick={()=>setAgeFilter(a)}>{a==='All'?'All ages':a}</button>)}</div>{filtered.map(voice=><div className={`voice-option ${voice.id===selected?.id?'selected':''}`} role="option" aria-selected={voice.id===selected?.id} key={voice.id}><button type="button" className="voice-option-select" onClick={()=>{onChange(voice.id);setOpen(false)}}><b>{voice.name}{metaTag(voice)&&<span className="voice-option-meta">{metaTag(voice)}</span>}</b><small>{voice.description||voice.language}</small></button><button type="button" className={`voice-option-play ${playingId===voice.id?'playing':''}`} onClick={()=>togglePreview(voice)} disabled={!voice.previewUrl} aria-label={voice.previewUrl?`${playingId===voice.id?'Stop':'Preview'} ${voice.name}`:`Preview unavailable for ${voice.name}`} title={voice.previewUrl?'Play voice preview':'Preview not generated yet'}>{voice.previewUrl?(playingId===voice.id?'■':'▶'):'—'}</button></div>)}</div>}</div></fieldset>
}

const GENRE_PLACEHOLDERS: Record<StyleCategoryId, string> = {
  ai_auto: 'Example: Explain how our kidneys filter blood non-stop, or tell a witty story about why people procrastinate.',
  comic: 'Example: A dramatic toaster has a full meltdown when someone puts a cold bagel inside it at 7 AM.',
  anime_more: 'Example: A lone courier dashes across rain-soaked rooftops in 1988 Neo-Tokyo to deliver a mysterious cassette tape.',
  educational: 'Example: Explain how GPS satellites use Einstein’s relativity so your phone map never drifts by kilometers.',
  documentary: 'Example: The true unsolved mystery of the lighthouse keepers who vanished without leaving a single clue.'
}

function CreatePage({voices,credits,user,onCreated}:{voices:Voice[];credits:CreditBalance;user:User;onCreated:(project:Project)=>void}){
  const initialQuery=useMemo(()=>{
    const params=new URLSearchParams(location.search)
    const qPrompt=params.get('prompt')??''
    const qGenre=params.get('genre') as StyleCategoryId|null
    const validGenre=qGenre&&styleCategories.some(c=>c.id===qGenre)?qGenre:(qPrompt?'ai_auto':null)
    const qStyle=params.get('style')
    const matchedStyle=qStyle?clipTypes.find(t=>t.name.toLowerCase()===qStyle.toLowerCase()):undefined
    const resolvedGenre:StyleCategoryId|null=matchedStyle?matchedStyle.category:validGenre
    const resolvedClipType=matchedStyle?matchedStyle.name:(resolvedGenre&&resolvedGenre!=='ai_auto'?(clipTypes.find(t=>t.category===resolvedGenre)?.name??clipTypes[0].name):clipTypes[0].name)
    return {prompt:qPrompt||sessionStorage.getItem('shortclipr.pendingBrief')||'',genre:resolvedGenre,clipType:resolvedClipType}
  },[])
  const [brief,setBrief]=useState(initialQuery.prompt);const [category,setCategory]=useState<StyleCategoryId|null>(initialQuery.genre);const [animeSubgroup,setAnimeSubgroup]=useState<AnimeMoreSubgroupId>('all');const [clipType,setClipType]=useState(initialQuery.clipType);const [modifiers,setModifiers]=useState<Record<'expr'|'move'|'bg'|'tone',string>>({expr:'auto',move:'auto',bg:'auto',tone:'auto'});const [captionStyle,setCaptionStyle]=useState<string>('hormozi_gold');const [language,setLanguage]=useState('English (US)');const [voiceId,setVoiceId]=useState('ai_auto');const [duration,setDuration]=useState(30);const [aspect,setAspect]=useState<AspectRatio>('9:16');const [busy,setBusy]=useState(false);const [error,setError]=useState('')
  const activeCategoryMeta=category?styleCategories.find(c=>c.id===category):undefined
  const categoryStyles=category?clipTypes.filter(type=>type.category===category&&(category!=='anime_more'||animeSubgroup==='all'||type.subgroup===animeSubgroup)):[]
  const selectedFormat=clipTypes.find(type=>type.name===clipType)??clipTypes[0];const department:Department=selectedFormat.department;const style=buildVisualStyleString(selectedFormat.name,captionStyle,category&&category!=='ai_auto'?modifiers:undefined)
  function selectCategory(nextCat:StyleCategoryId){
    setCategory(nextCat)
    setAnimeSubgroup('all')
    if(nextCat==='ai_auto'){setClipType('AI Auto');return}
    const matching=clipTypes.filter(t=>t.category===nextCat)
    if(!matching.some(s=>s.name===clipType)&&matching[0])setClipType(matching[0].name)
    window.scrollTo({top:0,behavior:'smooth'})
  }
  const isFreePlan=user.plan.toLowerCase()==='free';const durationOptions=[15,30,45,60];const cost=estimateCredits(clipType,duration,style);const visibleVoices=voices.filter(voice=>voice.id==='ai_auto'||voice.language===language);const languages=[...new Set(voices.map(voice=>voice.language).filter(l=>l!=='All'))]
  useEffect(()=>{if(!visibleVoices.some(voice=>voice.id===voiceId)&&visibleVoices[0])setVoiceId(visibleVoices[0].id)},[language,voiceId,visibleVoices])
  const needsUpgrade=isFreePlan||(user.subscriptionStatus!==undefined&&user.subscriptionStatus!=='active')||credits.remaining<cost
  async function submit(event:FormEvent){event.preventDefault();setError('');if(needsUpgrade){sessionStorage.setItem('shortclipr.pendingBrief',brief);go('/studio/credits?intent=create');return}setBusy(true);try{const input:CreateProjectInput={brief,clipType,department,language,voiceId,visualStyle:style,durationSeconds:duration,aspectRatio:aspect};const project=await api.createProject(input);sessionStorage.removeItem('shortclipr.pendingBrief');track('CreateProject',{clipType,duration,aspect});onCreated(project);go(`/studio/projects/${project.id}`)}catch(reason){if(reason instanceof Error&&/(credits|render time|plan|402)/i.test(reason.message)){sessionStorage.setItem('shortclipr.pendingBrief',brief);go('/studio/credits?intent=create')}else setError(reason instanceof Error?reason.message:'Could not start production')}finally{setBusy(false)}}

  if(category===null){
    return (
      <section className="studio-page create-page genre-landing-page">
        <div className="page-intro create-intro">
          <div><p className="kicker">02 / THE CREATION DESK</p><h1>CHOOSE YOUR<br/><em>ANIMATION WORLD.</em></h1></div>
          <p>Select one of the 5 genres below to open its dedicated visual styles, animation controls, and production brief.</p>
        </div>
        <div className="genre-chooser-grid">
          {styleCategories.map((cat,index)=>(
            <button type="button" key={cat.id} className="type-card genre-card genre-entry-card" onClick={()=>selectCategory(cat.id)}>
              <img className="clip-type-art" src={cat.image} alt="" aria-hidden="true" loading="lazy"/>
              <span>{String(index+1).padStart(2,'0')} / {cat.tag}</span>
              <b>{cat.name}</b>
              <small>{cat.description}</small>
              <em className="genre-enter-cta">{cat.id==='ai_auto'?'Start with AI Auto →':'Open styles →'}</em>
            </button>
          ))}
        </div>
      </section>
    )
  }

  return (
    <section className="studio-page create-page">
      <div className="create-genre-bar">
        <button type="button" className="topbar-back genre-back-btn" onClick={()=>setCategory(null)}>← All 5 genres</button>
        <div className="active-genre-chip">
          <span>ACTIVE GENRE</span>
          <b>{activeCategoryMeta?.name}</b>
        </div>
      </div>
      <div className="page-intro create-intro"><div><p className="kicker">02 / {activeCategoryMeta?.name.toUpperCase()}</p><h1>ONE BRIEF.<br/><em>ONE FINISHED FILM.</em></h1></div><p>{activeCategoryMeta?.description}</p></div>
      {error&&<div className="error-banner">{error}</div>}
      <form className="creation-form" onSubmit={submit}>
        <section className="brief-panel numbered-panel"><span className="panel-number">01</span><div className="form-heading"><p className="kicker">THE SPARK</p><h2>WHAT SHOULD<br/>THE FILM SAY?</h2></div><label className="brief-field"><span>Topic or creative brief</span><textarea required maxLength={1600} value={brief} onChange={event=>setBrief(event.target.value)} placeholder={GENRE_PLACEHOLDERS[category]}/><small>{brief.length.toLocaleString()} / 1,600</small></label></section>
        <section className="library-panel numbered-panel">
          <span className="panel-number">02</span>
          <div className="form-heading">
            <p className="kicker">{category==='ai_auto'?'SMART DIRECTOR':`${activeCategoryMeta?.name.toUpperCase()} · ${activeCategoryMeta?.tag}`}</p>
            <h2>{category==='ai_auto'?'AUTOMATIC VISUAL\nDIRECTION':'CHOOSE YOUR\nVISUAL STYLE.'}</h2>
            <p>{category==='ai_auto'?'AI Auto reads your brief and chooses the best visual craft, lighting, palette, and animation style automatically.':'Every card uses a dedicated art prompt and bespoke Canvas 2D motion direction tailored to your brief.'}</p>
          </div>
          {category==='ai_auto'?(
            <div className="ai-auto-active-card">
              <img src="/clip-types/ai-auto-director.jpg" alt="" aria-hidden="true"/>
              <div>
                <span>✦ AI AUTO DIRECTOR ACTIVE</span>
                <b>Smart Visual Selection</b>
                <p>Analyzes your topic and automatically crafts the best visual style, lighting, palette, and motion choreography.</p>
              </div>
              <button type="button" className="choice" onClick={()=>setCategory(null)}>Switch genre</button>
            </div>
          ):(
            <div className="substyle-section">
              <div className="substyle-header">
                <span className="substyle-selected-pill">Selected style: <b>{selectedFormat.name}</b></span>
                <span className="substyle-count">{categoryStyles.length} style{categoryStyles.length===1?'':'s'}</span>
              </div>
              {category==='anime_more'&&(
                <div className="choice-row subgroup-filter-row" role="tablist" aria-label="Filter visual style sub-categories">
                  {animeMoreSubgroups.map(sg=><button type="button" key={sg.id} role="tab" aria-selected={animeSubgroup===sg.id} className={`choice ${animeSubgroup===sg.id?'active':''}`} onClick={()=>setAnimeSubgroup(sg.id)}>{sg.label}</button>)}
                </div>
              )}
              <div className="substyle-grid">
                {categoryStyles.map((type,index)=>{
                  const isSelected=clipType===type.name
                  return (
                    <button type="button" key={type.name} className={`substyle-card ${isSelected?'selected':''}`} onClick={()=>setClipType(type.name)}>
                      <div className="substyle-media">
                        <img src={type.image} alt={type.name} loading="lazy"/>
                        <span className="substyle-tag">{String(index+1).padStart(2,'0')} · {type.tag}</span>
                        {isSelected&&<span className="substyle-check">SELECTED ✓</span>}
                      </div>
                      <div className="substyle-body">
                        <b>{type.name}</b>
                        <p>{type.description}</p>
                      </div>
                    </button>
                  )
                })}
              </div>
              <div className="comic-modifiers-panel">
                <div className="substyle-header">
                  <div><p className="kicker">OPTIONAL · REUSABLE PROMPT ENGINE</p><h4>FINE-TUNE EXPRESSION, MOVEMENT, BACKDROP &amp; TONE</h4></div>
                </div>
                <div className="comic-modifiers-grid">
                  {comicStyleModifiers.map(group=>(
                    <fieldset key={group.key} className="modifier-group">
                      <legend>{group.label}</legend>
                      <div className="choice-row">
                        {group.options.map(opt=><button type="button" key={opt.id} className={`choice ${modifiers[group.key]===opt.id?'active':''}`} onClick={()=>setModifiers(prev=>({...prev,[group.key]:opt.id}))}>{opt.label}</button>)}
                      </div>
                    </fieldset>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>
        <section className="direction-panel numbered-panel">
          <span className="panel-number">03</span><div className="form-heading"><p className="kicker">THE DIRECTION</p><h2>VOICE, SUBTITLES<br/>&amp; TIMING.</h2></div>
          <div className="direction-grid">
            <fieldset><legend>Voice language</legend><select value={language} onChange={event=>setLanguage(event.target.value)}>{languages.map(value=><option key={value}>{value}</option>)}</select></fieldset>
            <VoicePicker voices={visibleVoices} value={voiceId} onChange={setVoiceId}/>
            <fieldset className="style-field"><legend>Subtitles &amp; caption style</legend><div className="choice-row">{captionStyles.map(cap=><button type="button" key={cap.id} className={`choice ${captionStyle===cap.id?'active':''}`} onClick={()=>setCaptionStyle(cap.id)}><span aria-hidden="true" style={{display:'inline-block',width:8,height:8,borderRadius:'50%',background:cap.accentColor,marginRight:6}}/>{cap.name}</button>)}</div></fieldset>
            <fieldset><legend>Duration</legend><div className="choice-row duration-choices">{durationOptions.map(value=><span className="duration-choice" key={value}><button type="button" className={`choice ${duration===value?'active':''}`} onClick={()=>setDuration(value)}>{value} sec</button></span>)}</div>{isFreePlan&&<small className="free-duration-note">Choose a Starter, Creator, or Studio plan to generate videos.</small>}</fieldset>
            <fieldset><legend>Frame</legend><div className="choice-row frame-choices">{(['9:16','1:1','16:9'] as AspectRatio[]).map(value=><button type="button" key={value} className={`choice ${aspect===value?'active':''}`} onClick={()=>setAspect(value)}><i className={`frame ${value==='9:16'?'vertical':value==='1:1'?'square':'wide'}`}/>{value}</button>)}</div></fieldset>
          </div>
        </section>
        <section className="launch-panel"><div><p className="kicker">READY FOR PRODUCTION</p><h2>THE STUDIO TAKES IT<br/>FROM HERE<span>.</span></h2><p>Scene planning, narration, animation, sound and final assembly happen behind the screen.</p></div><div className="launch-ticket"><span>ESTIMATED RENDER TIME</span><strong>{formatRenderTime(cost).toUpperCase()}</strong><small>Reserved once generation starts. Automatically released if an unrecoverable error cancels the video.</small><button className="lime-button" disabled={busy}>{busy?'Sending to studio…':needsUpgrade?'Choose a plan':'Create final video'} <span>↗</span></button></div></section>
      </form>
    </section>
  )
}

function ProjectsPage({projects}:{projects:Project[]}){
  const [filter,setFilter]=useState('all');const [search,setSearch]=useState('');const filtered=projects.filter(project=>(filter==='all'||(filter==='in-production'?['queued','planning','rendering'].includes(project.status):filter==='cancelled'?['cancelled','failed'].includes(project.status):project.status===filter))&&`${project.title} ${project.clipType}`.toLowerCase().includes(search.toLowerCase()))
  return <section className="studio-page projects-page"><div className="page-intro"><div><p className="kicker">03 / THE PRODUCTION ARCHIVE</p><h1>EVERY FILM.<br/><em>ONE PLACE.</em></h1></div><Link className="lime-button compact" to="/studio/create">+ New production</Link></div><div className="project-toolbar"><div className="filter-row">{[['all','All'],['in-production','In production'],['complete','Complete'],['cancelled','Cancelled']].map(([value,label])=><button key={value} className={filter===value?'active':''} onClick={()=>setFilter(value)}>{label}</button>)}</div><label><span>⌕</span><input type="search" value={search} onChange={event=>setSearch(event.target.value)} placeholder="Search the archive"/></label></div><ProjectRows projects={filtered}/></section>
}

function progressStageLabel(project:Project):string{
  if(project.status==='complete')return 'Complete'
  if(project.status==='cancelled'||project.status==='failed')return statusName(project.status)
  if(project.status==='queued')return 'Queued in studio'
  const p=project.progress
  if(p<16)return 'Writing story'
  if(p<22)return 'Writing narration & style'
  if(p<30)return 'Designing scenes'
  if(p<39)return 'Generating visuals & voice'
  if(p<48)return 'Building animation'
  if(p<55)return 'Preparing renderer'
  if(p<89)return 'Rendering frames'
  if(p<94)return 'Mixing audio'
  return 'Finalizing video'
}

function nextMilestoneCeiling(project:Project):number{
  if(project.status==='complete')return 100
  if(project.status==='cancelled'||project.status==='failed')return 0
  if(project.status==='queued')return Math.min(9,project.progress+4)
  const p=project.progress
  const milestones=[15,21,25,29,38,45,47,53,87,91,96,98]
  const next=milestones.find(m=>m>p)??98
  return Math.min(next,p+6)
}

function useSmoothProgress(project?:Project):number{
  const id=project?.id??''
  const status=project?.status??'queued'
  const realProgress=project?.progress??0
  const [displayed,setDisplayed]=useState(realProgress)
  const prevIdRef=useRef(id)

  useEffect(()=>{
    if(prevIdRef.current!==id){prevIdRef.current=id;setDisplayed(realProgress);return}
    if(status==='complete'){setDisplayed(100);return}
    if(status==='cancelled'||status==='failed'){setDisplayed(0);return}
    setDisplayed(current=>Math.max(current,realProgress))
  },[id,status,realProgress])

  useEffect(()=>{
    if(!project||status==='complete'||status==='cancelled'||status==='failed')return
    const ceiling=nextMilestoneCeiling(project)
    const timer=window.setInterval(()=>{
      setDisplayed(current=>{
        if(current<realProgress)return Math.min(realProgress,current+2)
        if(current<ceiling)return current+1
        return current
      })
    },1800)
    return()=>window.clearInterval(timer)
  },[project,status,realProgress])

  return status==='complete'?100:status==='cancelled'||status==='failed'?0:Math.max(realProgress,Math.min(99,displayed))
}

function ProjectPage({project}:{project?:Project;onUpdated:()=>Promise<void>}){
  const [downloadBusy,setDownloadBusy]=useState(false)
  const shownProgress=useSmoothProgress(project)
  const mediaUrl=project?.outputUrl?api.projectMediaUrl(project.id):undefined
  if(!project)return <section className="studio-page"><div className="error-banner">This production could not be found.</div><Link to="/studio/projects">← Back to projects</Link></section>
  const isCancelled=project.status==='cancelled'||project.status==='failed'
  const isInProgress=!isCancelled&&project.status!=='complete'
  const stageText=progressStageLabel(project)
  const download=async()=>{setDownloadBusy(true);try{let url='';try{const resolved=await api.projectDownload(project.id);if(resolved&&/^https?:\/\//i.test(resolved))url=resolved}catch{/* Fall back to authenticated media route */}if(!url)url=api.projectMediaUrl(project.id,true);if(!url)throw new Error('A download link could not be prepared');const anchor=document.createElement('a');anchor.href=url;anchor.download=`${project.title}.mp4`;anchor.rel='noopener';document.body.appendChild(anchor);anchor.click();anchor.remove()}catch(reason){alert(reason instanceof Error?reason.message:'Could not prepare the final download')}finally{setDownloadBusy(false)}}
  return <section className="studio-page"><div className="page-intro project-detail-intro"><div><p className="kicker">PRODUCTION / {project.id.slice(0,8).toUpperCase()}</p><h1 className="project-detail-title">{project.title.toUpperCase()}<em>.</em></h1></div><Link className="topbar-back" to="/studio/projects">← Production archive</Link></div><div className="project-detail-grid"><div className="project-stage-column"><div className={`project-stage project-stage-${isCancelled?'cancelled':project.status}`} data-aspect-ratio={project.aspectRatio}>{project.outputUrl?(mediaUrl?<div className="project-video-shell"><video controls playsInline preload="metadata" src={mediaUrl}/></div>:<span>LOADING<br/><small>FINAL VIDEO</small></span>):<><div className="project-stage-orb" aria-hidden="true"><i/><i/><i/></div><span>{isCancelled?'0':shownProgress}%<br/><small>{stageText}</small></span></>}</div>{isInProgress&&<div className="project-wait-note"><strong>⏱ Usually takes 3–4 minutes</strong><p>You can safely close or leave this page — we'll email you as soon as your video is ready.</p></div>}</div><aside className="project-aside"><p className="kicker">PRODUCTION TICKET</p><h2>{statusName(project.status).toUpperCase()}.</h2><div className="big-meter"><i style={{width:`${isCancelled?0:shownProgress}%`}}/></div>{isInProgress&&<div className="project-aside-notice"><strong>⏱ 3–4 min · Safe to exit</strong><p>We'll email you when your video is ready, and it stays saved in your Production Archive.</p></div>}<dl><div><dt>TYPE</dt><dd>{project.clipType}</dd></div><div><dt>FRAME</dt><dd>{project.aspectRatio}</dd></div><div><dt>DURATION</dt><dd>{project.durationSeconds}s</dd></div><div><dt>VOICE</dt><dd>{project.voiceId}</dd></div><div><dt>STYLE</dt><dd>{project.visualStyle}</dd></div><div><dt>RESERVED TIME</dt><dd>{isCancelled?'Released':formatRenderTime(project.creditsReserved)}</dd></div></dl><p>{project.status==='complete'?'Your finished video is ready to watch and download.':isCancelled?'This production could not be completed and was automatically cancelled. Your reserved render time has been returned.':'Productions run automatically in the cloud once started.'}</p>{project.outputUrl&&<button type="button" className="ink-button project-download" disabled={downloadBusy} onClick={download}>{downloadBusy?'Preparing download…':'Download final MP4'} <span>↓</span></button>}</aside></div></section>
}

function ScreeningPage({clips}:{clips:ShowcaseClip[]}){
  const published=clips.filter(clip=>clip.published);const featured=published.find(clip=>clip.featured)??published[0]
  return <section className="studio-page screening-page"><div className="page-intro screening-intro"><div><p className="kicker">04 / THE SCREENING ROOM</p><h1>WATCH WHAT<br/><em>THE STUDIO CAN DO.</em></h1></div><p>Real exported clips live here. Admin curates the shelves without a code change.</p></div>{featured?<><section className="premiere-stage"><Poster clip={featured} className="premiere-visual"/><div className="premiere-info"><span>STUDIO PREMIERE / {featured.aspectRatio}</span><h2>{featured.title}</h2><p>{featured.description}</p><div className="premiere-meta"><span>{departmentName(featured.department).toUpperCase()}</span><span>REAL UPLOAD</span></div></div></section><section className="reel-section"><div className="section-heading"><div><p className="kicker">FRESH OUT OF THE STUDIO</p><h2>THE LATEST CUTS.</h2></div><span className="hand-note">Press play. Stay curious. ↘</span></div><div className="video-rail">{published.map(clip=><button className="video-card" key={clip.id} onClick={()=>clip.videoUrl&&window.open(clip.videoUrl,'_blank')}><Poster clip={clip}/><div><b>{clip.title}</b><small>{departmentName(clip.department).toUpperCase()} · {clip.aspectRatio}</small></div></button>)}</div></section></>:<div className="screening-empty"><h2>THE ROOM IS READY.</h2><p>Publish the first real clip from Admin.</p></div>}<section className="reel-section"><div className="section-heading"><div><p className="kicker">BROWSE BY DEPARTMENT</p><h2>THREE WAYS IN.</h2></div></div><div className="department-shelves">{(Object.keys(departmentCopy) as Department[]).map(key=><article className="department-card" key={key}><span>{departmentCopy[key].index} / {published.filter(clip=>clip.department===key).length} PUBLISHED</span><h3>{departmentCopy[key].title.toUpperCase()}</h3><p>{departmentCopy[key].subtitle}</p><b>{departmentCopy[key].index}</b></article>)}</div></section></section>
}

function CreditsPage({credits,projects,user,onUpdated}:{credits:CreditBalance;projects:Project[];user:User;onUpdated:()=>Promise<void>}){
  const usedPercent=credits.total?Math.min(100,Math.max(0,credits.used/credits.total*100)):0
  const pendingBrief=sessionStorage.getItem('shortclipr.pendingBrief')
  const [billingBusy,setBillingBusy]=useState(false)
  const [billingNotice,setBillingNotice]=useState('')
  const hasManagedSubscription=user.plan!=='free'&&user.subscriptionStatus==='active'
  const currentPlan=allPlans.find(plan=>plan.id===user.plan)
  const recentProjects=[...projects].filter(project=>project.status!=='draft').sort((a,b)=>Date.parse(b.createdAt)-Date.parse(a.createdAt)).slice(0,5)
  const checkout=async(plan:PaidPlanId)=>{setBillingBusy(true);try{track('InitiateCheckout',{plan});await api.checkout(plan)}catch(reason){alert(reason instanceof Error?reason.message:'Checkout could not start');setBillingBusy(false)}}
  const manageBilling=async()=>{setBillingBusy(true);try{track('BillingPortalOpen',{plan:user.plan});await api.billingPortal()}catch(reason){alert(reason instanceof Error?reason.message:'Billing portal could not open');setBillingBusy(false)}}
  useEffect(()=>{
    const outcome=new URLSearchParams(location.search).get('checkout')
    if(outcome==='cancelled'){setBillingNotice('Checkout was cancelled. Your plan and render time were not changed.');return}
    if(outcome!=='returned')return
    const sessionId=sessionStorage.getItem('shortclipr.checkoutSession')
    if(!sessionId){setBillingNotice('Payment returned successfully. Waiting for secure billing confirmation.');void onUpdated();return}
    let stopped=false;let timer=0;let attempts=0
    const poll=async()=>{if(stopped)return;attempts+=1;try{const state=await api.checkoutStatus(sessionId);if(state.status==='completed'){sessionStorage.removeItem('shortclipr.checkoutSession');setBillingNotice('Payment confirmed. Your plan and render time are ready.');await onUpdated();return}if(state.status==='failed'){sessionStorage.removeItem('shortclipr.checkoutSession');setBillingNotice('Payment was not completed. No plan change was applied.');return}}catch{/* A webhook can briefly arrive after the browser return. */}if(attempts<12)timer=window.setTimeout(()=>void poll(),2500);else setBillingNotice('Payment is still being verified. Refresh this page shortly; credits activate only after secure confirmation.')}
    setBillingNotice('Securely confirming your payment…');void poll()
    return()=>{stopped=true;window.clearTimeout(timer)}
  },[onUpdated])
  return <section className="studio-page credits-page">
    <div className="page-intro credits-intro"><div><p className="kicker">STUDIO ACCOUNT</p><h1>Render time<br/><em>& plan.</em></h1></div><p>See what you have available, then choose the plan that fits the shorts you want to make.</p></div>
    {pendingBrief&&<div className="upgrade-brief"><span>YOUR IDEA IS SAVED</span><b>Choose a plan to make your short.</b><Link to="/studio/create">Return to my brief ↗</Link></div>}
    {billingNotice&&<div className="billing-notice" role="status">{billingNotice}</div>}
    <section className="render-balance" aria-label="Render time balance"><div className="render-balance-main"><div className="render-balance-top"><span>CURRENT PLAN</span><b>{currentPlan?.name??user.plan}{user.plan!=='free'&&!hasManagedSubscription?' · awaiting activation':''}</b></div><p>Available to create</p><strong>{formatRenderTime(credits.remaining)}</strong><span className="render-balance-unit">render time remaining</span><div className="render-balance-meter" role="progressbar" aria-label="Render time used or reserved" aria-valuemin={0} aria-valuemax={credits.total} aria-valuenow={credits.used}><i style={{width:`${usedPercent}%`}}/></div><div className="render-balance-foot"><span>{formatRenderTime(credits.used)} used or reserved</span><span>{formatRenderTime(credits.total)} total</span></div></div><div className="render-balance-side"><div><span>THIS CYCLE</span><b>{credits.cycleEndsAt?`Cycle ends ${new Date(credits.cycleEndsAt).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'})}`:'Monthly allowance'}</b><p>Time for an active job is reserved until the short finishes or is released.</p></div>{hasManagedSubscription?<button type="button" onClick={manageBilling} disabled={billingBusy}>{billingBusy?'Opening billing…':'Manage subscription'} <span>↗</span></button>:<Link to="/studio/create">Create a short <span>↗</span></Link>}</div></section>
    {user.plan!=='free'&&!hasManagedSubscription&&<p className="render-activation-note">Your paid render time appears after payment confirmation. You can choose a plan below if your previous checkout did not finish.</p>}
    <section className="render-plans" aria-labelledby="render-plans-title"><div className="render-section-heading"><div><p className="kicker">MONTHLY PLANS</p><h2 id="render-plans-title">Find your pace.</h2></div><p>Choose Starter, Creator, or Studio to unlock 15, 30, 45 and 60-second shorts in every supported format.</p></div><div className="render-plan-grid">{paidPlans.map(plan=>{const current=user.plan===plan.id&&hasManagedSubscription;const selectPlan=()=>hasManagedSubscription?manageBilling():checkout(plan.id);return <article className={`render-plan ${plan.featured?'render-plan-featured':''} ${current?'render-plan-current':''}`} key={plan.id}><div className="render-plan-top"><h3>{plan.name}</h3>{current&&<span>Current plan</span>}</div><div className="render-plan-price"><strong>${plan.price}</strong><span>/ month</span></div><div className="render-plan-allowance"><b>{formatRenderTime(plan.monthlySeconds)}</b><span>of render time each month</span></div><p>{plan.description}</p><button type="button" disabled={billingBusy||current} onClick={selectPlan}>{current?'Your plan today':hasManagedSubscription?'Change in billing portal':`Choose ${plan.name}`} <span>↗</span></button></article>})}</div><p className="render-plan-note">Paid plans activate after secure checkout is confirmed. Existing subscribers change plans in the billing portal.</p></section>
    <section className="render-activity" aria-labelledby="render-activity-title"><div className="render-section-heading"><div><p className="kicker">YOUR PRODUCTIONS</p><h2 id="render-activity-title">Recent activity.</h2></div><p>Time is reserved when production starts. Cancelled or failed jobs release their reservation.</p></div><div className="render-activity-list">{recentProjects.length?recentProjects.map(project=>{const released=project.status==='cancelled'||project.status==='failed';return <Link to={`/studio/projects/${project.id}`} className="render-activity-row" key={project.id}><div className="render-activity-title"><b>{project.title}</b><small>{new Date(project.createdAt).toLocaleDateString()} · {project.clipType}</small></div><span className={`render-activity-status ${project.status}`}>{released?'Released':statusName(project.status)}</span><strong>{released?'No time charged':formatRenderTime(project.creditsReserved)}</strong><span aria-hidden="true">↗</span></Link>}):<div className="render-activity-empty">No productions yet. <Link to="/studio/create">Create your first short ↗</Link></div>}</div></section>
  </section>
}

type LandingPlacementInfo = {slot:LandingMediaSlot;number:string;section?:string;title:string;description:string;recommendation:string;thumbnailIndex?:number;imageOnly?:boolean;videoOnly?:boolean;previewPosition?:string;fallbackUrl?:string}
function landingPlacementUrl(slot:LandingMediaSlot){
  if(slot.startsWith('landing_thumbnail_'))return '/animation-maker/#live-reel'
  if(slot.startsWith('collection_'))return `/animation-maker/?collection=${slot.split('_')[1]}#collection`
  if(slot==='screening_side'||slot==='screening_feature')return '/animation-maker/#process'
  return '/animation-maker/#top'
}
function landingSectionId(section:string){return `admin-${section.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/-$/,'')}`}
const landingPlacementInfo: LandingPlacementInfo[] = [
  {slot:'landing_hero_clip',number:'01',section:'Hero',title:'Featured vertical video — the "SHORTCLIPR / FEATURED WORK" card',description:'⬛ This is the video that appears inside the portrait card on the right side of the hero (the one labelled "SHORTCLIPR / FEATURED WORK"). Upload your 9:16 MP4 here to fill that card.',recommendation:'Portrait 9:16 · MP4, MOV or WebM · video only',videoOnly:true},
  {slot:'landing_hero_background',number:'02',section:'Hero',title:'Hero section background (behind the headline)',description:'A quiet image or muted loop placed behind the main headline text and the featured video card. This is NOT the video card — it is the full-width background layer.',recommendation:'Wide 16:9 or larger · image or muted video'},
  {slot:'screening_side',number:'03',section:'Product preview',title:'Visual direction swatch',description:'The style image beside the creation settings in the landing product workspace.',recommendation:'Square image or quiet loop'},
  {slot:'screening_feature',number:'04',section:'Product preview',title:'Finished short example',description:'The video output in the landing product workspace. Use an actual finished video when available.',recommendation:'Portrait 9:16 · image or video'},
  {slot:'collection_learn_1',number:'05',section:'Clip types · Learn',title:'Explainer visual',description:'First image in the Learn tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'0% 0%'},
  {slot:'collection_learn_2',number:'06',section:'Clip types · Learn',title:'History visual',description:'Second image in the Learn tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'50% 0%'},
  {slot:'collection_learn_3',number:'07',section:'Clip types · Learn',title:'Geography visual',description:'Third image in the Learn tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'100% 0%'},
  {slot:'collection_story_1',number:'08',section:'Clip types · Story',title:'Mini story visual',description:'First image in the Story tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'0% 50%'},
  {slot:'collection_story_2',number:'09',section:'Clip types · Story',title:'Mystery visual',description:'Second image in the Story tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'50% 50%'},
  {slot:'collection_story_3',number:'10',section:'Clip types · Story',title:'Horror short visual',description:'Third image in the Story tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'100% 50%'},
  {slot:'collection_engage_1',number:'11',section:'Clip types · Engage',title:'Visual quiz image',description:'First image in the Engage tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'0% 100%'},
  {slot:'collection_engage_2',number:'12',section:'Clip types · Engage',title:'What-if image',description:'Second image in the Engage tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'50% 100%'},
  {slot:'collection_engage_3',number:'13',section:'Clip types · Engage',title:'Transformation image',description:'Third image in the Engage tab.',recommendation:'Landscape 4:3 · image only',imageOnly:true,previewPosition:'100% 100%'}
]
const landingThumbnailInfo: LandingPlacementInfo[] = [
  {slot:'landing_thumbnail_1',number:'01',title:'Moving Strip Video 1 · Explainers',description:'First rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:0,fallbackUrl:'/seo-assets/animated-explainer-v2.png'},
  {slot:'landing_thumbnail_2',number:'02',title:'Moving Strip Video 2 · Space & Scale',description:'Second rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:1,fallbackUrl:'/seo-assets/faceless-shorts-v2.png'},
  {slot:'landing_thumbnail_3',number:'03',title:'Moving Strip Video 3 · Mini Stories',description:'Third rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:2,fallbackUrl:'/seo-assets/animated-story-v2.png'},
  {slot:'landing_thumbnail_4',number:'04',title:'Moving Strip Video 4 · History',description:'Fourth rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:3,fallbackUrl:'/seo-assets/history-clip.png'},
  {slot:'landing_thumbnail_5',number:'05',title:'Moving Strip Video 5 · Quizzes',description:'Fifth rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:4,fallbackUrl:'/seo-assets/video-quiz-v2.png'},
  {slot:'landing_thumbnail_6',number:'06',title:'Moving Strip Video 6 · Maps & Geo',description:'Sixth rotating 9:16 card in "See ShortClipr in Action". Accepts looping MP4 video or image.',recommendation:'Portrait 9:16 · MP4, MOV, WebM video (10s auto-loop) or image',thumbnailIndex:5,fallbackUrl:'/seo-assets/animated-tiktok-v2.png'},
]

function LandingMediaAdmin({thumbnails=false}:{thumbnails?:boolean}){
  const [assets,setAssets]=useState<LandingMedia[]>([])
  const [busySlot,setBusySlot]=useState<LandingMediaSlot>()
  const [error,setError]=useState('')
  const [success,setSuccess]=useState('')
  const load=useCallback(()=>api.landingMedia(true).then(setAssets),[])
  useEffect(()=>{void load().catch(reason=>setError(reason instanceof Error?reason.message:'Could not load landing placements'))},[load])
  const save=async(event:FormEvent<HTMLFormElement>,slot:LandingMediaSlot)=>{
    event.preventDefault();setBusySlot(slot);setError('');setSuccess('')
    try{
      const form=event.currentTarget
      await api.uploadLandingMedia(new FormData(form))
      form.reset();await load()
      setSuccess(demoMode?'Saved in this browser. Open the landing page to see the updated image.':'Saved. The landing page will show your image when refreshed.')
      track('AdminLandingMediaUpload',{slot})
    }catch(reason){setError(reason instanceof Error?reason.message:'Could not place media')}
    finally{setBusySlot(undefined)}
  }
  const remove=async(slot:LandingMediaSlot)=>{
    if(!confirm('Restore the generated placeholder for this placement?'))return
    setBusySlot(slot);setError('');setSuccess('')
    try{await api.deleteLandingMedia(slot);await load();setSuccess('Generated placeholder restored.')}
    catch(reason){setError(reason instanceof Error?reason.message:'Could not restore the placeholder')}
    finally{setBusySlot(undefined)}
  }
  const placements=thumbnails?landingThumbnailInfo:landingPlacementInfo
  return <section id={thumbnails?'landing-thumbnails':'landing-visuals'} className={`landing-media-admin ${thumbnails?'landing-thumbnails-admin':''}`}>
    <div className="landing-media-intro">
      <div><p className="kicker">{thumbnails?'LANDING PAGE / SIX THUMBNAILS':'LANDING PAGE / SECTION MEDIA'}</p><h2>{thumbnails?<>YOUR IMAGES.<br/><em>IN THEIR PLACE.</em></>:<>EVERY IMAGE.<br/><em>IN ITS PLACE.</em></>}</h2></div>
      <div><p>{thumbnails?'Upload each image into its numbered position below the AI workflow. Replace one at a time; the other images stay in place. Generated artwork remains until you upload a replacement.':'The controls follow the public page: hero, product preview, then clip types. Each visual can be replaced independently.'}</p><a className="placement-preview-link" href={thumbnails?'/animation-maker/#live-reel':'/animation-maker/#process'} target="_blank" rel="noopener">Open landing page ↗</a>{demoMode&&<small className="placement-demo-note">Local preview: images are saved in this browser only.</small>}</div>
    </div>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {success&&<p className="placement-success" role="status">{success}</p>}
    <div className="landing-placement-grid">{placements.map((info,index)=>{
      const asset=assets.find(item=>item.slot===info.slot)
      return <Fragment key={info.slot}>{!thumbnails&&(index===0||placements[index-1].section!==info.section)&&<h3 id={landingSectionId(info.section||'')} className="placement-group-title">{info.section}</h3>}<article id={`admin-slot-${info.slot}`} className={`landing-placement-card${info.slot==='landing_hero_clip'?' hero-clip-featured-card':''}`}>
        {info.slot==='landing_hero_clip'&&<div className="hero-clip-featured-banner">📺 THIS IS THE FEATURED VIDEO CARD — the portrait "SHORTCLIPR / FEATURED WORK" clip on the landing page hero. Upload 9:16 video here.</div>}
        <div className="placement-heading"><span>{thumbnails?`${info.number} / THUMBNAIL POSITION`:info.section?.toUpperCase()}</span><b>{info.title}</b><p>{info.description}</p><small>{info.recommendation}</small><div className="placement-location"><span className={asset?'is-uploaded':''}>{asset?'Uploaded':'Using default'}</span><a href={landingPlacementUrl(info.slot)} target="_blank" rel="noopener">View on landing ↗</a></div></div>
        {thumbnails?<div className="thumbnail-slot-preview" style={asset?{backgroundPosition:`${(info.thumbnailIndex??0)*20}% center`}:{backgroundImage:`url('${info.fallbackUrl}')`,backgroundSize:'cover',backgroundPosition:'center'}}>{asset&&<img src={asset.mediaUrl} alt={asset.title}/>}<span>{asset?'Your uploaded image':'Mapped project image'}</span></div>:asset?<div className="placement-preview">{asset.mediaKind==='video'?<video muted controls preload="metadata" src={asset.mediaUrl}/>:<img src={asset.mediaUrl} alt={asset.title}/>}<div><b>{asset.title}</b><small>{asset.caption||'No caption'}</small></div></div>:info.slot==='landing_hero_background'?<div className="placement-fallback hero-fallback"><b>A STORY<br/>MACHINE</b><span>Ivory hero background · no upload yet</span></div>:info.slot==='landing_hero_clip'?<div className="hero-clip-admin-preview"><span>9:16</span><b>FEATURED SHORT</b><small>Video placeholder · awaiting upload</small></div>:info.slot==='screening_side'?<div className="placement-fallback swatch-fallback"><span>VISUAL DIRECTION</span><b>Editorial motion</b></div>:info.slot==='screening_feature'?<div className="placement-fallback output-fallback"><div><span>ILLUSTRATIVE CONCEPT</span><b>A PLACE<br/>REIMAGINED.</b></div><small>Finished short preview</small></div>:<div className={`editorial-slot-preview ${info.slot==='landing_hero_machine'?'machine-preview':''}`} style={info.previewPosition?{backgroundPosition:info.previewPosition}:undefined}>{info.slot==='landing_hero_machine'&&<img src="/animation-maker/assets/story-machine-clean.png" alt="Default machine artwork"/>}<span>Generated default</span></div>}
        <details className="placement-editor"><summary>{asset?'Replace media':'Upload media'} <span>↗</span></summary><form key={`${info.slot}:${asset?.mediaUrl??'default'}`} onSubmit={event=>save(event,info.slot)}>
          <input type="hidden" name="slot" value={info.slot}/>
          <label>{thumbnails?'Image description':'Title'}<input required name="title" maxLength={100} defaultValue={asset?.title|| (thumbnails?info.title.split(' · ')[1]:info.title)} placeholder={thumbnails?'Describe your image':'Describe the visual'}/></label>
          <label>{thumbnails?'Small label on the card':'Caption'}<input name="caption" maxLength={thumbnails?40:220} defaultValue={asset?.caption|| (thumbnails?info.title.split(' · ')[1].toUpperCase():'')} placeholder="Optional caption"/></label>
          <label className="placement-file"><span>▧</span><b>{asset?'Replace':'Upload'} {info.videoOnly?'video':thumbnails||info.imageOnly?'image':'image or video'}</b><small>{info.videoOnly?'MP4, MOV or WebM':thumbnails||info.imageOnly?'JPG, PNG or WebP':'MP4, MOV, WebM, JPG, PNG or WebP'} · 50 MB maximum</small><input name="media" type="file" accept={info.videoOnly?'video/mp4,video/webm,video/quicktime':thumbnails||info.imageOnly?'image/jpeg,image/png,image/webp':'video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp'} required/></label>
          <div className="placement-actions"><button className="lime-button" disabled={Boolean(busySlot)}>{busySlot===info.slot?'Saving…':asset?'Replace media':thumbnails?'Save thumbnail':'Save placement'} <span>↗</span></button>{asset&&<button className="placement-remove" type="button" disabled={Boolean(busySlot)} onClick={()=>remove(info.slot)}>Restore default</button>}</div>
        </form></details>
      </article></Fragment>
    })}</div>
    <p className="landing-media-footnote">{thumbnails?'These six images stay in their own strip. Curated videos appear separately and never replace your uploaded thumbnails.':'The actual finished video reel is managed in the clip library below. Mark a film Landing reel to show it publicly.'}</p>
  </section>
}


type PublicMediaManifestItem={slot:string;title:string;defaultUrl:string;mediaKind:'image'|'video';role:string;pages:string[]}
function PublicSiteMediaAdmin(){
  const [manifest,setManifest]=useState<PublicMediaManifestItem[]>([])
  const [assets,setAssets]=useState<LandingMedia[]>([])
  const [busySlot,setBusySlot]=useState<string>()
  const [error,setError]=useState('')
  const [success,setSuccess]=useState('')
  const [filter,setFilter]=useState('')
  const [pageFilter,setPageFilter]=useState('')
  const [historySlot,setHistorySlot]=useState<string>()
  const [history,setHistory]=useState<LandingMediaRevision[]>([])
  const [historyBusy,setHistoryBusy]=useState(false)
  const load=useCallback(async()=>{
    const [manifestResponse,nextAssets]=await Promise.all([fetch('/site-media-manifest.json'),api.landingMedia(true)])
    if(!manifestResponse.ok)throw new Error('The public media manifest is not available in this build')
    setManifest(await manifestResponse.json() as PublicMediaManifestItem[])
    setAssets(nextAssets)
  },[])
  useEffect(()=>{void load().catch(reason=>setError(reason instanceof Error?reason.message:'Could not load public media assets'))},[load])
  const save=async(event:FormEvent<HTMLFormElement>,slot:string)=>{
    event.preventDefault();const form=event.currentTarget;setBusySlot(slot);setError('');setSuccess('')
    try{await api.uploadLandingMedia(new FormData(form));await load();form.reset();setSuccess('Asset replaced. Every public page using this asset key will use the new upload on refresh.')}
    catch(reason){setError(reason instanceof Error?reason.message:'Could not replace public asset')}
    finally{setBusySlot(undefined)}
  }
  const restore=async(slot:string)=>{
    if(!confirm('Remove this upload and restore the built-in artwork everywhere it is used?'))return
    setBusySlot(slot);setError('');setSuccess('')
    try{await api.deleteLandingMedia(slot);await load();setSuccess('Default artwork restored.')}
    catch(reason){setError(reason instanceof Error?reason.message:'Could not restore default artwork')}
    finally{setBusySlot(undefined)}
  }
  const pages=[...new Set(manifest.flatMap(item=>item.pages))].sort()
  const visible=manifest.filter(item=>`${item.title} ${item.slot} ${item.pages.join(' ')}`.toLowerCase().includes(filter.toLowerCase())&&(!pageFilter||item.pages.includes(pageFilter)))
  const showHistory=async(slot:string)=>{
    setHistorySlot(slot);setHistoryBusy(true);setError('')
    try{setHistory(await api.landingMediaHistory(slot))}
    catch(reason){setError(reason instanceof Error?reason.message:'Could not load replacement history')}
    finally{setHistoryBusy(false)}
  }
  const restoreRevision=async(revision:LandingMediaRevision)=>{
    if(!historySlot||!confirm(`Restore "${revision.title}" for this placement? The current upload will be saved in history.`))return
    setBusySlot(historySlot);setError('');setSuccess('')
    try{await api.restoreLandingMediaRevision(historySlot,revision.id);await load();await showHistory(historySlot);setSuccess('Previous asset restored. The replaced upload remains in history.')}
    catch(reason){setError(reason instanceof Error?reason.message:'Could not restore this revision')}
    finally{setBusySlot(undefined)}
  }
  return <section id="admin-page-assets" className="site-media-library">
    <div className="site-media-library-head"><div><p className="kicker">PUBLIC WEBSITE / GLOBAL MEDIA</p><h2>ONE UPLOAD.<br/><em>EVERY PLACEMENT.</em></h2><p>Replace artwork used by the landing page, product pages, guides and articles. Shared source artwork updates every page that references it.</p></div><div className="site-media-filters"><label className="site-media-search">⌕ <input value={filter} onChange={event=>setFilter(event.target.value)} placeholder="Find a page asset or image"/></label><label className="site-media-page-filter">PAGE <select value={pageFilter} onChange={event=>setPageFilter(event.target.value)}><option value="">All public pages</option>{pages.map(page=><option key={page} value={page}>{page}</option>)}</select></label></div></div>
    {error&&<div className="error-banner" role="alert">{error}</div>}{success&&<p className="placement-success" role="status">{success}</p>}
    <div className="site-media-grid">{visible.map(item=>{
      const asset=assets.find(value=>value.slot===item.slot)
      return <article className="site-media-card" key={item.slot}>
        <div className="site-media-preview">{asset?.mediaKind==='video'?<video src={asset.mediaUrl} muted controls preload="metadata"/>:<img src={asset?.mediaUrl||item.defaultUrl} alt={asset?.title||item.title}/>}<span>{asset?'CUSTOM UPLOAD':'BUILT-IN DEFAULT'}</span></div>
        <div className="site-media-card-copy"><p>{item.slot}</p><h3>{item.title}</h3><small>{item.pages.length} page{item.pages.length===1?'':'s'} · {item.role} · {item.mediaKind} default</small><div className="site-media-pages">{item.pages.slice(0,3).map(page=><a href={page} target="_blank" rel="noreferrer" key={page}>{page}</a>)}{item.pages.length>3&&<code>+{item.pages.length-3} more</code>}</div>{item.pages[0]&&<a className="site-media-view-page" href={item.pages[0]} target="_blank" rel="noreferrer">Preview public page ↗</a>}</div>
        <details className="site-media-editor"><summary>{asset?'Replace asset':'Upload replacement'} ↗</summary><form onSubmit={event=>save(event,item.slot)}>
          <input type="hidden" name="slot" value={item.slot}/>
          <label>Asset title<input name="title" required maxLength={100} defaultValue={asset?.title||item.title}/></label>
          <label>Admin note<input name="caption" maxLength={220} defaultValue={asset?.caption||''} placeholder="Optional note"/></label>
          <label className="site-media-file">Choose image or video<input type="file" name="media" required accept={["poster","background","srcset"].includes(item.role)?"image/jpeg,image/png,image/webp": "image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"}/></label>
          <button className="lime-button" disabled={Boolean(busySlot)}>{busySlot===item.slot?'Uploading…':'Upload & replace'} ↗</button>
          {asset&&<button className="site-media-restore" type="button" disabled={Boolean(busySlot)} onClick={()=>restore(item.slot)}>Restore built-in artwork</button>}
        </form></details>
        <button className="site-media-history-toggle" type="button" onClick={()=>void showHistory(item.slot)}>Replacement history ↺</button>
        {historySlot===item.slot&&<div className="site-media-history">{historyBusy?<p>Loading history…</p>:history.length?<>{history.map(revision=><article key={revision.id}><div>{revision.mediaKind==='video'?<video src={revision.mediaUrl} muted controls preload="metadata"/>:<img src={revision.mediaUrl} alt={revision.title}/>}</div><section><b>{revision.title}</b><small>{new Date(revision.createdAt).toLocaleString()}</small><button type="button" disabled={Boolean(busySlot)} onClick={()=>void restoreRevision(revision)}>Restore this version</button></section></article>)}</>:<p>No previous uploads for this placement yet.</p>}</div>}
      </article>
    })}</div>
    {!manifest.length&&<p className="site-media-empty">No replaceable public image slots were found. Run the frontend build to generate the manifest.</p>}
  </section>
}

const studioSurfaceMap = [
  {href:'#admin-hero',title:'Hero',detail:'Machine artwork and optional atmosphere',kind:'Image or quiet loop'},
  {href:'#landing-thumbnails',title:'Moving clip strip',detail:'Six individual portrait thumbnails',kind:'Images'},
  {href:'#admin-product-preview',title:'Product preview',detail:'Visual style swatch and finished short',kind:'Image or clip'},
  {href:'#admin-clip-types-learn',title:'Clip types',detail:'Three visuals in each category tab',kind:'Images'},
  {href:'#admin-clip-library',title:'Real films',detail:'Public reel and Studio screening room',kind:'Finished clips'}
]

function StudioPlacementMap(){
  return <section className="studio-placement-map" aria-labelledby="landing-media-map-title"><div className="placement-map-head"><div><p className="kicker">LANDING PAGE MEDIA MAP</p><h2 id="landing-media-map-title">PLACE EACH VISUAL<br/><em>WHERE IT BELONGS.</em></h2></div><p>Follow the public page from the hero through the clip strip and product sections. Open any destination below to upload or replace its media.</p></div><nav className="placement-map-grid" aria-label="Jump to landing media controls">{studioSurfaceMap.map(item=><a className="placement-route" href={item.href} key={item.href}><span>{item.kind}</span><b>{item.title}</b><p>{item.detail}</p><small>Manage placement ↗</small></a>)}</nav></section>
}

type PromptFieldKey = 'aestheticDirection' | 'storyPromptAddon' | 'coderPromptAddon'

function resolvePromptPreview(template: string, sampleBrief: string, formatName: string): string {
  if (!template.trim()) return ''
  const map: Record<string, string> = {
    brief: sampleBrief.trim() || 'Explain how lightning forms inside storm clouds',
    duration: '30',
    aspect_ratio: '9:16',
    language: 'English (US)',
    format_name: formatName,
    caption_style: 'hormozi_gold',
  }
  return template.replace(/\{\{\s*([a-z_]+)\s*\}\}/g, (match, key: string) => (key in map ? map[key] : match))
}

function FormatPromptsAdmin(){
  const [formats,setFormats]=useState<FormatPromptItem[]>([])
  const [placeholders,setPlaceholders]=useState<FormatPromptPlaceholder[]>([])
  const [selectedId,setSelectedId]=useState('')
  const [draft,setDraft]=useState({aestheticDirection:'',storyPromptAddon:'',coderPromptAddon:''})
  const [activeField,setActiveField]=useState<PromptFieldKey>('aestheticDirection')
  const [sampleBrief,setSampleBrief]=useState('Explain how lightning forms inside storm clouds')
  const [loading,setLoading]=useState(true)
  const [saving,setSaving]=useState(false)
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const fieldRefs=useRef<Record<PromptFieldKey,HTMLTextAreaElement|null>>({aestheticDirection:null,storyPromptAddon:null,coderPromptAddon:null})

  const syncSelection=useCallback((item:FormatPromptItem|undefined)=>{
    if(!item)return
    setSelectedId(item.formatId)
    setDraft({
      aestheticDirection:item.aestheticDirection,
      storyPromptAddon:item.storyPromptAddon,
      coderPromptAddon:item.coderPromptAddon,
    })
  },[])

  const load=useCallback(async()=>{
    setLoading(true);setError('')
    try{
      const data=await api.adminFormatPrompts()
      setFormats(data.formats)
      setPlaceholders(data.placeholders)
      if(data.formats.length){
        const current=data.formats.find(item=>item.formatId===selectedId)??data.formats[0]
        syncSelection(current)
      }
    }catch(reason){
      setError(reason instanceof Error?reason.message:'Could not load visual format prompts')
    }finally{
      setLoading(false)
    }
  },[selectedId,syncSelection])

  useEffect(()=>{void load()},[])

  const selected=formats.find(item=>item.formatId===selectedId)

  const selectFormat=(item:FormatPromptItem)=>{
    setNotice('');setError('')
    syncSelection(item)
  }

  const insertPlaceholder=(token:string)=>{
    const el=fieldRefs.current[activeField]
    setDraft(prev=>{
      const current=prev[activeField]
      if(el){
        const start=el.selectionStart??current.length
        const end=el.selectionEnd??current.length
        const next=`${current.slice(0,start)}${token}${current.slice(end)}`
        requestAnimationFrame(()=>{
          el.focus()
          el.setSelectionRange(start+token.length,start+token.length)
        })
        return {...prev,[activeField]:next}
      }
      return {...prev,[activeField]:current?`${current} ${token}`:token}
    })
  }

  const save=async()=>{
    if(!selected)return
    setSaving(true);setError('');setNotice('')
    try{
      const updated=await api.updateAdminFormatPrompt(selected.formatId,draft)
      setFormats(prev=>prev.map(item=>item.formatId===updated.formatId?updated:item))
      syncSelection(updated)
      setNotice(`Saved custom prompt for “${updated.name}”. New videos using this visual style will use it immediately.`)
    }catch(reason){
      setError(reason instanceof Error?reason.message:'Could not save format prompt')
    }finally{
      setSaving(false)
    }
  }

  const resetToDefault=async()=>{
    if(!selected)return
    if(!confirm(`Reset “${selected.name}” back to the built-in default prompt?`))return
    setSaving(true);setError('');setNotice('')
    try{
      const restored=await api.resetAdminFormatPrompt(selected.formatId)
      setFormats(prev=>prev.map(item=>item.formatId===restored.formatId?restored:item))
      syncSelection(restored)
      setNotice(`Restored “${restored.name}” to default.`)
    }catch(reason){
      setError(reason instanceof Error?reason.message:'Could not reset format prompt')
    }finally{
      setSaving(false)
    }
  }

  const previewText=selected?[
    resolvePromptPreview(draft.aestheticDirection,sampleBrief,selected.name),
    draft.storyPromptAddon.trim()?`[STORY PLANNER DIRECTIVE]\n${resolvePromptPreview(draft.storyPromptAddon,sampleBrief,selected.name)}`:'',
    draft.coderPromptAddon.trim()?`[CANVAS 2D CODER DIRECTIVE]\n${resolvePromptPreview(draft.coderPromptAddon,sampleBrief,selected.name)}`:'',
  ].filter(Boolean).join('\n\n'):''

  return <section id="admin-format-prompts" className="format-prompts-admin">
    <div className="format-prompts-head">
      <div>
        <p className="kicker">VISUAL STYLE PROMPTS</p>
        <h2>CUSTOMIZE EVERY<br/><em>VISUAL FORMAT.</em></h2>
        <p>Edit the visual direction, story planner instructions, and Canvas 2D coder rules for each visual style. Click any placeholder chip to safely inject the user's real brief and video settings at generation time.</p>
      </div>
      <button type="button" onClick={()=>void load()} disabled={loading||saving}>Reload ↻</button>
    </div>
    {error&&<div className="error-banner">{error}</div>}
    {notice&&<div className="format-prompts-notice">{notice}</div>}
    {loading?<div className="admin-empty">Loading visual format prompts…</div>:!formats.length?<div className="admin-empty">No visual formats available in this environment.</div>:<>
      <div className="format-pill-grid" role="tablist" aria-label="Visual formats">
        {formats.map(item=><button
          key={item.formatId}
          type="button"
          role="tab"
          aria-selected={item.formatId===selectedId}
          className={`format-pill ${item.formatId===selectedId?'active':''}`}
          onClick={()=>selectFormat(item)}
        >
          <span>{item.name}</span>
          <small>{item.styleId==='ai-auto'?'AUTO':item.isCustomized?'CUSTOM':'DEFAULT'}</small>
        </button>)}
      </div>
      {selected&&<div className="format-editor-card">
        <div className="format-editor-meta">
          <div>
            <h3>{selected.name}</h3>
            <small>Format ID: <code>{selected.formatId}</code> · Style: <code>{selected.styleId}</code> · Department: <code>{selected.department}</code></small>
          </div>
          <div className="format-status-badges">
            <span className={`format-live-badge ${selected.isCustomized?'is-custom':''}`}>
              {selected.isCustomized?'CURRENTLY LIVE: CUSTOM OVERRIDE':'CURRENTLY LIVE: BUILT-IN DEFAULT'}
            </span>
            {selected.isCustomized&&selected.updatedAt&&<span className="format-updated-tag">Updated {new Date(selected.updatedAt).toLocaleString()}{selected.updatedBy?` by ${selected.updatedBy}`:''}</span>}
          </div>
        </div>

        <div className="format-split-grid">
          {selected.styleId==='ai-auto'
            ? <div className="format-ai-auto-info">
                <div className="format-ai-auto-badge">✦ AUTO-ROUTING — NO FIXED PROMPT</div>
                <p><b>AI Auto Director</b> does not have a fixed visual style of its own. When a user picks this option, the AI reads their topic (<code>{'{{brief}}'}</code>) and automatically routes to the best-fit visual craft from the 16 signature styles below (Editorial 2D Cinema, Expressive Sketch / Comic-Plus, Tactile Layered Paper Diorama, Isometric Miniature Cinema, Graphic Novel Cinema, Atmospheric 2.5D Illustration, Kinetic Editorial Motion, Cinematic Blueprint / Technical Drafting, Generative Art Cinema, Retro Risograph / Print Studio, Vintage Scientific Engraving, Watercolor Storybook, Shadow Theatre, Cinematic Pixel Art, Retro-Futurist Illustration, or Neon Noir Motion Cinema).</p>
                <p>The prompt that actually fires is the one belonging to whichever specialist format the AI chooses. <b>To influence what AI Auto produces, customise the prompts of the individual specialist formats below.</b></p>
                <div className="format-default-block">
                  <span>Auto-selection description (read-only)</span>
                  <pre>{selected.defaultAestheticDirection}</pre>
                </div>
              </div>
            : <>
          <div className="format-editor-pane">
            <div className="format-placeholder-bar">
              <p>Insert user-input placeholder into <b>{activeField==='aestheticDirection'?'Visual & Aesthetic Direction':activeField==='storyPromptAddon'?'Story Planner Directive':'Canvas 2D Coder Directive'}</b>:</p>
              <div className="format-placeholder-chips">
                {placeholders.map(ph=><button
                  key={ph.token}
                  type="button"
                  title={ph.description}
                  onClick={()=>insertPlaceholder(ph.token)}
                >
                  <code>{ph.token}</code>
                  <span>{ph.description}</span>
                </button>)}
              </div>
              <small>The user's brief and video settings are always passed to the AI automatically; placeholders let you reference them directly inside your custom instructions without breaking JSON or JS braces.</small>
            </div>

            <div className="format-fields-stack">
              <label>
                <span>1. Visual &amp; Aesthetic Direction <small>(replaces the default style description for this format)</small></span>
                <textarea
                  ref={el=>{fieldRefs.current.aestheticDirection=el}}
                  rows={5}
                  value={draft.aestheticDirection}
                  onFocus={()=>setActiveField('aestheticDirection')}
                  onChange={event=>setDraft(prev=>({...prev,aestheticDirection:event.target.value}))}
                  placeholder="Describe the look, environment, framing, materials, and visual discipline for this format..."
                />
              </label>
              <label>
                <span>2. Story Planner Prompt Directive <small>(optional extra rules for narration, scenes, and Visual Bible — supports placeholders)</small></span>
                <textarea
                  ref={el=>{fieldRefs.current.storyPromptAddon=el}}
                  rows={4}
                  value={draft.storyPromptAddon}
                  onFocus={()=>setActiveField('storyPromptAddon')}
                  onChange={event=>setDraft(prev=>({...prev,storyPromptAddon:event.target.value}))}
                  placeholder="e.g. For {{brief}}, open with a dramatic visual hook in the first 2 seconds and keep every beat grounded in {{format_name}}."
                />
              </label>
              <label>
                <span>3. Canvas 2D Coder Prompt Directive <small>(optional extra rules for drawing, motion, and scene composition — supports placeholders)</small></span>
                <textarea
                  ref={el=>{fieldRefs.current.coderPromptAddon=el}}
                  rows={4}
                  value={draft.coderPromptAddon}
                  onFocus={()=>setActiveField('coderPromptAddon')}
                  onChange={event=>setDraft(prev=>({...prev,coderPromptAddon:event.target.value}))}
                  placeholder="e.g. Render layered foreground/midground/background props specific to {{brief}} in {{aspect_ratio}} with crisp silhouette contrast."
                />
              </label>
            </div>

            <div className="format-preview-box">
              <div className="format-preview-head">
                <b>Live placeholder preview</b>
                <input
                  type="text"
                  value={sampleBrief}
                  onChange={event=>setSampleBrief(event.target.value)}
                  placeholder="Test user brief..."
                  aria-label="Sample user brief for placeholder preview"
                />
              </div>
              <pre>{previewText}</pre>
            </div>

            <div className="format-editor-actions">
              <button type="button" className="lime-button" disabled={saving} onClick={()=>void save()}>
                {saving?'Saving…':'Save format prompt'} <span>↗</span>
              </button>
              <button type="button" className="format-reset-btn" disabled={saving} onClick={()=>void resetToDefault()}>
                Reset live prompt to default
              </button>
            </div>
          </div>

          <aside className="format-default-pane" aria-label="Built-in default prompt reference">
            <div className="format-default-head">
              <div>
                <p className="kicker">PERMANENT REFERENCE</p>
                <h4>Built-in Default Prompt</h4>
              </div>
              <button
                type="button"
                className="format-copy-default-btn"
                onClick={()=>{
                  setDraft({
                    aestheticDirection:selected.defaultAestheticDirection,
                    storyPromptAddon:'',
                    coderPromptAddon:'',
                  })
                  setNotice(`Loaded built-in default into editor for “${selected.name}”. Click “Save format prompt” to publish it.`)
                }}
              >
                Copy default to editor ←
              </button>
            </div>
            <p className="format-default-note">This built-in default never changes. Keep it visible here to compare against your custom prompt or copy it back whenever needed.</p>

            <div className="format-default-block">
              <span>Default Visual &amp; Aesthetic Direction</span>
              <pre>{selected.defaultAestheticDirection}</pre>
            </div>

            <div className="format-default-block">
              <span>Default Story Planner Directive</span>
              <pre className="is-muted">None (uses core First-Principles Story Planner + topic-native lighting/palette rules)</pre>
            </div>

            <div className="format-default-block">
              <span>Default Canvas 2D Coder Directive</span>
              <pre className="is-muted">None (uses core Canvas 2D Cinema + multi-plane environment rules)</pre>
            </div>

            <div className="format-default-block format-live-snapshot">
              <span>Currently Saved &amp; Live on Production ({selected.isCustomized?'Custom':'Default'})</span>
              <pre>{[
                selected.aestheticDirection,
                selected.storyPromptAddon?`[STORY DIRECTIVE]\n${selected.storyPromptAddon}`:'',
                selected.coderPromptAddon?`[CODER DIRECTIVE]\n${selected.coderPromptAddon}`:'',
              ].filter(Boolean).join('\n\n')}</pre>
            </div>
          </aside>
        </>}
        </div>
      </div>}
    </>}
  </section>
}

function WorkerFleetAdmin(){
  const [fleet,setFleet]=useState<WorkerFleetStatus>()
  const [error,setError]=useState('')
  const load=useCallback(()=>api.adminWorkerStatus().then(value=>{setFleet(value);setError('')}).catch(reason=>setError(reason instanceof Error?reason.message:'Could not load worker capacity')),[])
  useEffect(()=>{void load();const timer=window.setInterval(()=>void load(),10000);return()=>window.clearInterval(timer)},[load])
  if(!fleet)return <section className="worker-fleet-admin"><div className="worker-fleet-loading">{error||'Reading worker capacity…'}</div></section>
  const renderRegions=fleet.regions.filter(region=>region.jobClass==='render')
  const renderCapacity=renderRegions.reduce((total,region)=>total+region.capacity,0)
  return <section id="admin-workers" className="worker-fleet-admin" aria-live="polite"><div className="worker-fleet-head"><div><p className="kicker">LIVE WORKER CONTROL</p><h2>THE RENDER<br/><em>FLOOR.</em></h2><p>Production capacity is coordinated automatically. Full regions keep new films safely queued until a slot opens.</p></div><button type="button" onClick={()=>void load()}>Refresh now ↻</button></div>{error&&<div className="error-banner">{error}</div>}<div className="worker-fleet-summary"><article><span>ACTIVE RENDERS</span><b>{fleet.runningRender}<small> / {renderCapacity}</small></b><p>Across every production region</p></article><article><span>WAITING SAFELY</span><b>{fleet.queuedRender}</b><p>Queued without consuming retries</p></article><article><span>PLANNING</span><b>{fleet.runningApi}<small> live</small></b><p>{fleet.queuedApi} waiting for scene planning</p></article><article className={fleet.failed24h?'warning':''}><span>FAILED / 24H</span><b>{fleet.failed24h}</b><p>{fleet.failed24h?'Needs operator review':'No exhausted deliveries'}</p></article></div><div className="worker-region-grid">{fleet.regions.map(region=>{const ratio=region.capacity?Math.min(100,region.assigned/region.capacity*100):0;return <article className={`worker-region-card ${region.status}`} key={`${region.jobClass}-${region.region}`}><div><span>{region.jobClass==='render'?'VIDEO PRODUCTION':'STORY PLANNING'}</span><i>{region.status}</i></div><h3>{region.region}</h3><strong>{region.assigned}<small> / {region.capacity} assigned</small></strong><div className="worker-capacity-meter"><i style={{width:`${ratio}%`}}/></div><p>{region.status==='cooldown'?`Routing around this region${region.blockedUntil?` until ${new Date(region.blockedUntil).toLocaleTimeString()}`:''}.`:region.available?`${region.available} slot${region.available===1?'':'s'} ready.`:'New work remains queued.'}</p>{region.lastError&&region.status==='cooldown'&&<small className="worker-region-error">{region.lastError}</small>}</article>})}</div><footer>Updated {new Date(fleet.generatedAt).toLocaleTimeString()} · automatic refresh every 10 seconds</footer></section>
}

const landingTargetOptions = [
  { value: 'landing_thumbnail_1', label: 'Moving Strip Video 1 · Explainers (10s Auto-Loop)' },
  { value: 'landing_thumbnail_2', label: 'Moving Strip Video 2 · Space & Scale (10s Auto-Loop)' },
  { value: 'landing_thumbnail_3', label: 'Moving Strip Video 3 · Mini Stories (10s Auto-Loop)' },
  { value: 'landing_thumbnail_4', label: 'Moving Strip Video 4 · History (10s Auto-Loop)' },
  { value: 'landing_thumbnail_5', label: 'Moving Strip Video 5 · Quizzes (10s Auto-Loop)' },
  { value: 'landing_thumbnail_6', label: 'Moving Strip Video 6 · Maps & Geo (10s Auto-Loop)' },
  { value: 'landing_hero_clip', label: 'Hero Featured 9:16 Card (10s Auto-Loop)' },
  { value: 'public_reel', label: 'Public 9:16 Showcase Reel (10s Auto-Loop)' },
  { value: 'screening_feature', label: 'Workflow Output 9:16 Preview (10s Auto-Loop)' },
  { value: 'landing_hero_background', label: 'Hero Background Loop (10s Auto-Loop)' },
  { value: 'screening_only', label: 'Studio Screening Room Only' },
] as const

function AdminJobVideoCard({
  job,
  showcaseClip,
  assignedSlots,
  busy,
  onPlace,
}: {
  job: AdminJob
  showcaseClip?: ShowcaseClip
  assignedSlots: string[]
  busy: boolean
  onPlace: (job: AdminJob, target: string) => Promise<void>
}) {
  const [target, setTarget] = useState<string>('public_reel')
  const [videoSrc, setVideoSrc] = useState<string>(job.outputUrl || '')
  const [loadingVideo, setLoadingVideo] = useState(false)
  const [placing, setPlacing] = useState(false)
  const [placedNote, setPlacedNote] = useState('')
  const blobUrlRef = useRef('')

  useEffect(() => {
    return () => {
      if (blobUrlRef.current) URL.revokeObjectURL(blobUrlRef.current)
    }
  }, [])

  const loadAuthenticatedVideo = async () => {
    if (videoSrc || loadingVideo) return
    setLoadingVideo(true)
    try {
      const url = await api.projectMedia(job.id)
      if (url) {
        if (url.startsWith('blob:')) blobUrlRef.current = url
        setVideoSrc(url)
      }
    } catch {
      /* Fallback to poster preview in demo or unauthenticated mode */
    } finally {
      setLoadingVideo(false)
    }
  }

  const handlePlace = async () => {
    setPlacing(true)
    setPlacedNote('')
    try {
      await onPlace(job, target)
      const label = landingTargetOptions.find(opt => opt.value === target)?.label.split(' (')[0] || target
      setPlacedNote(`Placed in ${label}`)
    } finally {
      setPlacing(false)
    }
  }

  const badges: string[] = []
  if (showcaseClip?.landingVisible) badges.push('Public 9:16 Reel')
  else if (showcaseClip?.published) badges.push('Screening Room')
  assignedSlots.forEach(slot => {
    const label = landingTargetOptions.find(opt => opt.value === slot)?.label.split(' (')[0]
    if (label) badges.push(label)
  })

  return (
    <article className="admin-job-card">
      <div className="admin-job-player" data-ratio={job.aspectRatio}>
        {videoSrc ? (
          <video controls playsInline preload="metadata" poster={job.posterUrl} src={videoSrc} aria-label={`Play ${job.title}`} />
        ) : (
          <button type="button" className="admin-job-poster-btn" onClick={() => void loadAuthenticatedVideo()} aria-label={`Load and play ${job.title}`}>
            {job.posterUrl ? <img src={job.posterUrl} alt={job.title} loading="lazy" /> : <div className="admin-job-poster-fallback">{job.aspectRatio}</div>}
            <span className="admin-job-play-badge">{loadingVideo ? '…' : '▶'}</span>
          </button>
        )}
        <span className="admin-job-ratio-pill">{job.aspectRatio}</span>
        <span className="admin-job-dur-pill">{job.durationSeconds}s</span>
      </div>

      <div className="admin-job-body">
        <div className="admin-job-owner">{job.ownerName} · {job.ownerEmail}</div>
        <h3 title={job.title}>{job.title}</h3>
        <div className="admin-job-meta">{job.clipType} · {new Date(job.updatedAt).toLocaleDateString()}</div>

        <div className="admin-job-badges">
          {badges.length ? badges.map(b => <span key={b} className="admin-placement-badge is-live">● {b}</span>) : <span className="admin-placement-badge">Not placed yet</span>}
        </div>
      </div>

      <div className="admin-job-placement-bar">
        <label className="admin-placement-label">
          <span>Add to landing section</span>
          <select value={target} onChange={event => setTarget(event.target.value)} disabled={busy || placing}>
            {landingTargetOptions.map(opt => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
          </select>
        </label>
        <button type="button" className="admin-place-btn" disabled={busy || placing} onClick={() => void handlePlace()}>
          {placing ? 'Placing…' : 'Add to landing ↗'}
        </button>
        {placedNote && <div className="admin-placed-toast" role="status">✓ {placedNote}</div>}
      </div>
    </article>
  )
}

function AdminPage({
  clips,
  activeSection,
  onSelectSection,
  onChange,
}: {
  clips: ShowcaseClip[]
  activeSection: AdminSectionId
  onSelectSection: (id: AdminSectionId) => void
  onChange: () => Promise<void>
}) {
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [jobs,setJobs]=useState<AdminJob[]>([])
  const [landingAssets,setLandingAssets]=useState<LandingMedia[]>([])
  const [jobFilter,setJobFilter]=useState('')
  const [jobScope,setJobScope]=useState<'all'|'vertical'|'placed'|'unplaced'>('all')
  const [jobsLoading,setJobsLoading]=useState(true)
  const [voiceLibrary,setVoiceLibrary]=useState<Voice[]>([])
  const [voiceResult,setVoiceResult]=useState('')

  const reloadJobs=useCallback(async()=>{
    setJobsLoading(true)
    try{
      const [nextJobs,nextMedia]=await Promise.all([api.adminJobs(),api.landingMedia(true).catch(()=>[])])
      setJobs(nextJobs)
      setLandingAssets(nextMedia)
    }catch(reason){setError(reason instanceof Error?reason.message:'Could not load finished jobs')}
    finally{setJobsLoading(false)}
  },[])

  useEffect(()=>{void reloadJobs();api.adminVoices().then(setVoiceLibrary).catch(()=>{})},[reloadJobs])

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setBusy(true);setError('')
    try{
      const formElement=event.currentTarget
      const raw=new FormData(formElement)
      raw.set('published',String(raw.get('published')==='on'))
      raw.set('featured',String(raw.get('featured')==='on'))
      raw.set('landing_visible',String(raw.get('landing_visible')==='on'))
      await api.uploadShowcase(raw)
      formElement.reset();await onChange();track('AdminShowcaseUpload')
    }catch(reason){setError(reason instanceof Error?reason.message:'Upload failed')}
    finally{setBusy(false)}
  }

  const placeJob=async(job:AdminJob,target:string)=>{
    setBusy(true);setError('')
    try{
      if(target==='public_reel'){
        await api.assignProjectToShowcase(job,{landingVisible:true,published:true})
        await onChange()
      }else if(target==='screening_only'){
        await api.assignProjectToShowcase(job,{landingVisible:false,published:true})
        await onChange()
      }else{
        await api.assignProjectToLandingSlot(job,target)
        setLandingAssets(await api.landingMedia(true).catch(()=>landingAssets))
      }
    }catch(reason){
      setError(reason instanceof Error?reason.message:'Could not place this clip on the landing page')
      throw reason
    }finally{setBusy(false)}
  }

  const generateVoices=async()=>{
    setBusy(true);setError('');setVoiceResult('')
    try{
      const result=await api.generateVoiceLibrary()
      setVoiceResult(`${result.generated} of ${result.total} previews are ready${result.failed?`; ${result.failed} need another try`:''}.`)
      setVoiceLibrary(await api.adminVoices())
    }catch(reason){setError(reason instanceof Error?reason.message:'Could not generate voice previews')}
    finally{setBusy(false)}
  }

  const publicClipsCount=clips.filter(clip=>clip.published&&clip.landingVisible).length
  const visibleJobs=jobs.filter(job=>{
    const matchesText=`${job.title} ${job.ownerEmail} ${job.ownerName} ${job.clipType}`.toLowerCase().includes(jobFilter.toLowerCase())
    if(!matchesText)return false
    const isPlaced=Boolean(clips.find(c=>c.sourceProjectId===job.id&&c.landingVisible)||landingAssets.some(a=>a.title===job.title))
    if(jobScope==='vertical')return job.aspectRatio==='9:16'
    if(jobScope==='placed')return isPlaced
    if(jobScope==='unplaced')return !isPlaced
    return true
  })

  return (
    <section className="admin-section-view">
      {error&&<div className="error-banner" role="alert">{error}</div>}

      {activeSection==='overview'&&(
        <div className="admin-overview-stack">
          <div className="page-intro admin-intro">
            <div>
              <p className="kicker">OWNER CONTROL ROOM</p>
              <h1>Curate the <em>public studio.</em></h1>
            </div>
            <button type="button" className="admin-place-btn" onClick={()=>onSelectSection('jobs')}>Open Video History ▶</button>
          </div>

          <div className="admin-kpi-grid">
            <article className="admin-kpi-card is-accent">
              <span>PUBLIC 9:16 REEL</span>
              <strong>{publicClipsCount}</strong>
              <p>Clips auto-looping (10s) on the live landing page</p>
            </article>
            <article className="admin-kpi-card">
              <span>GENERATED CLIPS</span>
              <strong>{jobs.length}</strong>
              <p>Completed user &amp; studio videos in Video History</p>
            </article>
            <article className="admin-kpi-card">
              <span>LANDING SLOTS</span>
              <strong>{landingAssets.length}</strong>
              <p>Custom hero, workflow &amp; thumbnail placements active</p>
            </article>
            <article className="admin-kpi-card">
              <span>SHOWCASE LIBRARY</span>
              <strong>{clips.length}</strong>
              <p>Total curated clips across landing &amp; screening room</p>
            </article>
          </div>

          <section className="studio-placement-map">
            <div className="placement-map-head">
              <div>
                <p className="kicker">JUMP TO ANY SECTION</p>
                <h2>Manage every surface <em>without scrolling.</em></h2>
              </div>
              <p>Each admin workflow now lives in its own dedicated page from the fixed left menu.</p>
            </div>
            <div className="placement-map-grid">
              <button type="button" className="placement-route" onClick={()=>onSelectSection('jobs')}><span>Play &amp; Assign</span><b>Video History</b><p>Watch generated 9:16 clips and place any clip into landing showcase sections.</p><small>Open Video History ↗</small></button>
              <button type="button" className="placement-route" onClick={()=>onSelectSection('library')}><span>Upload &amp; Curate</span><b>Video Library</b><p>Upload MP4s directly and toggle public gallery or Studio screening visibility.</p><small>Open Video Library ↗</small></button>
              <button type="button" className="placement-route" onClick={()=>onSelectSection('sections')}><span>Hero &amp; Workflow</span><b>Landing Sections</b><p>Manage hero featured clip, background loop, workflow output, and clip-type visuals.</p><small>Open Landing Sections ↗</small></button>
              <button type="button" className="placement-route" onClick={()=>onSelectSection('thumbnails')}><span>6-Card Strip</span><b>Landing Thumbnails</b><p>Customize the 6 moving 9:16 portrait cards in the Action Gallery strip.</p><small>Open Thumbnails ↗</small></button>
              <button type="button" className="placement-route" onClick={()=>onSelectSection('assets')}><span>68 SEO Pages</span><b>Public Page Assets</b><p>Swap shared artwork across all public SEO pages with revision history.</p><small>Open Page Assets ↗</small></button>
              <button type="button" className="placement-route" onClick={()=>onSelectSection('prompts')}><span>AI Direction</span><b>Format Prompts</b><p>Customize aesthetic, story planner, and Canvas 2D directives per visual format.</p><small>Open Format Prompts ↗</small></button>
            </div>
          </section>
        </div>
      )}

      {activeSection==='jobs'&&(
        <section id="admin-jobs" className="admin-jobs-page">
          <div className="admin-jobs-heading">
            <div>
              <p className="kicker">VIDEO HISTORY &amp; LANDING PLACEMENT</p>
              <h2>Play generated clips.<br/><em>Showcase anywhere.</em></h2>
              <p>Every completed generation appears below as a playable 9:16 card. Pick any landing page showcase section below a clip to feature it with a 10-second infinite auto-loop.</p>
            </div>
            <div className="admin-jobs-controls">
              <label className="admin-search-box">
                <span>⌕</span>
                <input value={jobFilter} onChange={event=>setJobFilter(event.target.value)} placeholder="Search title, creator, or clip type"/>
              </label>
              <button type="button" className="admin-ghost-btn" onClick={()=>void reloadJobs()} disabled={jobsLoading}>Refresh ↻</button>
            </div>
          </div>

          <div className="admin-filter-pills" role="group" aria-label="Filter video history">
            {([['all',`All (${jobs.length})`],['vertical','9:16 Vertical'],['placed','Placed on Landing'],['unplaced','Not Placed']] as const).map(([key,label])=>(
              <button type="button" key={key} className={jobScope===key?'active':''} onClick={()=>setJobScope(key)}>{label}</button>
            ))}
          </div>

          {jobsLoading ? (
            <div className="admin-empty">Loading generated video history…</div>
          ) : visibleJobs.length ? (
            <div className="admin-job-cards">
              {visibleJobs.map(job=>{
                const currentClip=clips.find(clip=>clip.sourceProjectId===job.id)
                const assignedSlots=landingAssets.filter(asset=>asset.title===job.title).map(asset=>asset.slot)
                return <AdminJobVideoCard key={job.id} job={job} showcaseClip={currentClip} assignedSlots={assignedSlots} busy={busy} onPlace={placeJob}/>
              })}
            </div>
          ) : (
            <div className="admin-empty">No completed video clips match this filter.</div>
          )}
        </section>
      )}

      {activeSection==='library'&&(
        <div id="admin-clip-library" className="admin-grid">
          <form className="upload-panel" onSubmit={submit}>
            <div className="panel-label"><span>UPLOAD A VERTICAL SHORT</span><small>9:16 PUBLIC GALLERY</small></div>
            <h2>Add a new gallery clip.</h2>
            <label>Film title<input name="title" required maxLength={80} placeholder="The Moon Before Dark"/></label>
            <div className="admin-fields">
              <label>Department<select name="department"><option value="learn">Learn &amp; explain</option><option value="story">Story &amp; spectacle</option><option value="engage">Engage &amp; transform</option></select></label>
              <label>Clip format<select name="aspectRatio"><option value="9:16">9:16 · Vertical short</option><option>1:1</option><option>16:9</option></select></label>
            </div>
            <label>Short description<textarea name="description" maxLength={220} placeholder="A one-line note about this film."/></label>
            <label className="file-drop"><span className="file-icon">▶</span><b>Choose the final video</b><small>MP4 or WebM vertical short. Auto-loops first 10s on landing.</small><input name="video" type="file" accept="video/*" required={!demoMode}/></label>
            <label className="file-drop compact-drop"><span className="file-icon">▧</span><b>Optional poster image</b><small>JPG, PNG or WebP.</small><input name="poster" type="file" accept="image/*"/></label>
            <div className="publish-checks">
              <label><input name="published" type="checkbox" defaultChecked/>Show in Studio overview &amp; screening room</label>
              <label><input name="landing_visible" type="checkbox" defaultChecked/>Add to public landing reel (10s auto-loop)</label>
              <label><input name="featured" type="checkbox"/>Make Studio premiere</label>
            </div>
            <button className="lime-button" disabled={busy}>{busy?'Uploading…':'Upload & place'} <span>↗</span></button>
          </form>

          <section className="media-library">
            <div className="section-heading"><div><p className="kicker">CURATED MEDIA LIBRARY</p><h2>Every public placement.</h2></div><span>{clips.length} clips</span></div>
            <div className="admin-media-list">
              {clips.length?clips.map(clip=><article className="admin-media-item" key={clip.id}>
                <div className="admin-media-thumb">{clip.videoUrl?<video controls playsInline preload="metadata" poster={clip.posterUrl} src={clip.videoUrl} aria-label={`Preview ${clip.title}`}/>:clip.posterUrl?<img src={clip.posterUrl} alt=""/>:'▶'}</div>
                <div><h3>{clip.title}</h3><p>{departmentName(clip.department)} · {clip.aspectRatio} · {clip.published?'Published':'Draft'}{clip.landingVisible?' · Public gallery':''}{clip.featured?' · Premiere':''}</p></div>
                <div className="admin-media-actions">
                  <button onClick={async()=>{await api.updateShowcase(clip.id,{landingVisible:!clip.landingVisible,published:clip.landingVisible?clip.published:true});await onChange()}}>{clip.landingVisible?'Remove from landing':'Add to landing'}</button>
                  <button onClick={async()=>{await api.updateShowcase(clip.id,{published:!clip.published});await onChange()}}>{clip.published?'Hide in Studio':'Show in Studio'}</button>
                  <button className="danger" onClick={async()=>{if(confirm(`Delete “${clip.title}”?`)){await api.deleteShowcase(clip.id);await onChange()}}}>Delete</button>
                </div>
              </article>):<div className="admin-empty"><b>THE SHELF IS EMPTY.</b>Upload a real film or place one from Video History.</div>}
            </div>
          </section>
        </div>
      )}

      {activeSection==='sections'&&<LandingMediaAdmin/>}
      {activeSection==='thumbnails'&&<LandingMediaAdmin thumbnails/>}
      {activeSection==='assets'&&<PublicSiteMediaAdmin/>}
      {activeSection==='prompts'&&<FormatPromptsAdmin/>}
      {activeSection==='workers'&&<WorkerFleetAdmin/>}

      {activeSection==='voices'&&(
        <section id="admin-voices" className="voice-library-admin">
          <div>
            <p className="kicker">VOICE PREVIEW LIBRARY</p>
            <h2>Make every <em>voice playable.</em></h2>
            <p>One action creates a short MP3 preview for each supported studio voice, stores its metadata in the database and publishes the preview to the creation desk.</p>
            <button className="lime-button" disabled={busy} onClick={generateVoices}>{busy?'Generating previews…':'Generate all voice previews'} <span>↗</span></button>
            {voiceResult&&<p className="voice-result">{voiceResult}</p>}
          </div>
          <div className="voice-admin-grid">
            {voiceLibrary.map(voice=><article key={voice.id}><b>{voice.name}</b><small>{voice.language}</small>{voice.previewUrl?<audio controls preload="none" src={voice.previewUrl}>Preview unavailable.</audio>:<span>Preview not generated</span>}</article>)}
          </div>
        </section>
      )}
    </section>
  )
}

const normalizeAppPath=(value:string)=>value.length>1?value.replace(/\/+$/,''):value
const parseAdminPathSection=(value:string):AdminSectionId|null=>{
  const match=value.match(/^\/admin\/([a-z-]+)$/)
  return match&&isAdminSectionId(match[1])?match[1]:null
}
const isAdminPath=(value:string)=>value==='/admin'||parseAdminPathSection(value)!==null
const isKnownAppPath=(value:string)=>value==='/'||value==='/login'||value==='/studio'||value==='/studio/create'||value==='/studio/projects'||/^\/studio\/projects\/[^/]+$/.test(value)||value==='/studio/screening'||value==='/studio/credits'||isAdminPath(value)

function AppNotFound(){return <main className="auth-screen"><section className="auth-card"><p className="kicker">404 / ROUTE NOT FOUND</p><h2>This page is off the map.</h2><p>The address doesn't match a ShortClipr page.</p><div style={{display:'flex',gap:'10px',marginTop:'18px',flexWrap:'wrap'}}><Link className="lime-button" to="/studio">Open Studio ↗</Link><a className="lime-button" href="/animation-maker/">Go to Landing Page ↗</a></div></section></main>}
function AccessDenied(){return <main className="auth-screen"><section className="auth-card"><p className="kicker">403 / OWNER ACCESS</p><h2>This room is restricted.</h2><p>Your account doesn't have permission to open the owner console.</p><Link className="lime-button" to="/studio">Return to the studio ↗</Link></section></main>}

export function App(){
  const path=normalizeAppPath(usePathname());const [user,setUser]=useState<User>();const [projects,setProjects]=useState<Project[]>([]);const [credits,setCredits]=useState<CreditBalance>({total:0,used:0,remaining:0});const [voices,setVoices]=useState<Voice[]>([]);const [showcase,setShowcase]=useState<ShowcaseClip[]>([]);const [loading,setLoading]=useState(true);const [error,setError]=useState('')
  const adminRoute=isAdminPath(path)
  const adminSection:AdminSectionId=parseAdminPathSection(path)??(()=>{const s=new URLSearchParams(location.search).get('section');return isAdminSectionId(s)?s:'overview'})()
  const selectAdminSection=useCallback((next:AdminSectionId)=>{go(next==='overview'?'/admin':`/admin/${next}`)},[])
  const refresh=useCallback(async()=>{try{const [nextProjects,nextCredits,nextVoices,nextShowcase]=await Promise.all([api.projects(),api.credits(),api.voices(),api.showcase(adminRoute)]);setProjects(nextProjects);setCredits(nextCredits);setVoices(nextVoices);setShowcase(nextShowcase)}catch(reason){setError(reason instanceof Error?reason.message:'Could not load the studio')}},[adminRoute])
  const refreshAccount=useCallback(async()=>{setUser(await api.me());await refresh()},[refresh])
  useEffect(()=>{api.me().then(setUser).catch(()=>setUser(undefined)).finally(()=>setLoading(false))},[path])
  useEffect(()=>{if(path==='/'&&user)go('/studio')},[path,user])
  useEffect(()=>{if(path==='/login'&&user)go('/studio')},[path,user])
  useEffect(()=>{if(user)refresh()},[user,refresh])
  useEffect(()=>{if(!user||!projects.some(project=>['queued','planning','rendering'].includes(project.status)))return;const timer=window.setInterval(()=>{void Promise.all([api.projects(),api.credits()]).then(([nextProjects,nextCredits])=>{setProjects(nextProjects);setCredits(nextCredits)}).catch(()=>{})},2000);return()=>window.clearInterval(timer)},[user,projects])
  useEffect(()=>trackPage(path),[path])
  useEffect(()=>{const handler=()=>setUser(undefined);addEventListener('shortclipr:unauthorized',handler);return()=>removeEventListener('shortclipr:unauthorized',handler)},[])
  useEffect(()=>{const handler=(event:KeyboardEvent)=>{if((event.metaKey||event.ctrlKey)&&event.key.toLowerCase()==='k'){event.preventDefault();go('/studio/projects')}};addEventListener('keydown',handler);return()=>removeEventListener('keydown',handler)},[])
  const projectId=path.match(/^\/studio\/projects\/([^/]+)$/)?.[1]
  const page=useMemo(()=>{
    if(path==='/studio/create')return <CreatePage voices={voices} credits={credits} user={user!} onCreated={project=>{setProjects(value=>[project,...value]);setCredits(value=>({...value,used:value.used+project.creditsReserved,remaining:Math.max(0,value.remaining-project.creditsReserved)}))}}/>
    if(projectId)return <ProjectPage project={projects.find(project=>project.id===projectId)} onUpdated={refresh}/>
    if(path==='/studio/projects')return <ProjectsPage projects={projects}/>
    if(path==='/studio/screening')return <ScreeningPage clips={showcase}/>
    if(path==='/studio/credits')return <CreditsPage credits={credits} projects={projects} user={user!} onUpdated={refreshAccount}/>
    if(adminRoute)return user?.isAdmin?<AdminPage clips={showcase} activeSection={adminSection} onSelectSection={selectAdminSection} onChange={refresh}/>:<section className="studio-page"><div className="error-banner">Admin access required.</div></section>
    return <OverviewPage projects={projects} credits={credits} showcase={showcase.filter(clip=>clip.published)}/>
  },[path,adminRoute,projectId,projects,credits,voices,showcase,user,adminSection,selectAdminSection,refresh,refreshAccount])
  if(loading)return <div className="app-loading">Opening the studio…</div>
  if(!isKnownAppPath(path))return <AppNotFound/>
  if(path==='/login'&&!user)return <LoginPage onLogin={nextUser=>{setUser(nextUser);go('/studio')}}/>
  if(!user)return <LoginPage onLogin={setUser}/>
  if(path==='/login')return <div className="app-loading">Opening the studio…</div>
  if(adminRoute&&!user.isAdmin)return <AccessDenied/>
  if(adminRoute)return <AdminShell user={user} activeSection={adminSection} onSelectSection={selectAdminSection} onSignOut={()=>setUser(undefined)}>{error&&<div className="error-banner">{error}</div>}{page}</AdminShell>
  return <StudioShell path={path} user={user} credits={credits} onSignOut={()=>setUser(undefined)}>{error&&<div className="error-banner">{error}</div>}{page}</StudioShell>
}
