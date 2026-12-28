import { useCallback, useEffect, useState } from 'react'
import { api } from './lib/api'
import type { LandingHeroCardSlot, LandingMedia } from './types'

export const heroCardSlots: ReadonlyArray<{slot:LandingHeroCardSlot;label:string;cardTitle:string;fallbackUrl:string}> = [
  {slot:'landing_hero_left_1',label:'Hero Left Video 1',cardTitle:'Mini Stories',fallbackUrl:'/clip-types/mini-story-fable.jpg'},
  {slot:'landing_hero_left_2',label:'Hero Left Video 2',cardTitle:'What-If Shorts',fallbackUrl:'/clip-types/what-if-simulation.jpg'},
  {slot:'landing_hero_right_1',label:'Hero Right Video 1',cardTitle:'Character Comedy',fallbackUrl:'/clip-types/character-comedy.jpg'},
  {slot:'landing_hero_right_2',label:'Hero Right Video 2',cardTitle:'History Shorts',fallbackUrl:'/clip-types/historical-story.jpg'},
]

const VIDEO_TYPES: Record<string,string> = {mp4:'video/mp4',m4v:'video/mp4',webm:'video/webm',mov:'video/quicktime'}
const MAX_BYTES = 50 * 1024 * 1024

export function heroClipTitle(fileName:string, fallback:string){
  const name=fileName.replace(/\.[^.]+$/,'').replace(/[_-]+/g,' ').replace(/\s+/g,' ').trim()
  // Camera and export names such as "IMG 2041" or "final" make poor public labels.
  if(name.length<3||!/[a-z]/i.test(name)||/^(img|vid|video|clip|final|output|render|export|untitled|mov|dsc)\b/i.test(name)||/^[0-9a-f ]{12,}$/i.test(name))return fallback
  return (name[0].toUpperCase()+name.slice(1)).slice(0,100)
}

export async function uploadHeroClip(slot:LandingHeroCardSlot, file:File, title?:string, caption=''){
  const card=heroCardSlots.find(item=>item.slot===slot)!
  const ext=file.name.split('.').pop()?.toLowerCase()||''
  const type=Object.values(VIDEO_TYPES).includes(file.type)?file.type:VIDEO_TYPES[ext]
  if(!type)throw new Error('Choose an MP4, MOV or WebM video.')
  if(!file.size)throw new Error('That video file is empty.')
  if(file.size>MAX_BYTES)throw new Error('Choose a video smaller than 50 MB.')
  const form=new FormData()
  form.set('slot',slot)
  form.set('title',(title?.trim()||heroClipTitle(file.name,card.cardTitle)).slice(0,100))
  form.set('caption',caption.trim().slice(0,40))
  form.set('media',type===file.type?file:new File([file],file.name,{type}))
  return api.uploadLandingMedia(form)
}

export function HeroCardsAdmin({refreshKey=0,onChanged}:{refreshKey?:unknown;onChanged?:()=>void}){
  const [assets,setAssets]=useState<LandingMedia[]>([])
  const [busy,setBusy]=useState<LandingHeroCardSlot>()
  const [titles,setTitles]=useState<Partial<Record<LandingHeroCardSlot,string>>>({})
  const [error,setError]=useState('')
  const [done,setDone]=useState('')
  const load=useCallback(()=>api.landingMedia(true).then(setAssets),[])
  useEffect(()=>{void load().catch(reason=>setError(reason instanceof Error?reason.message:'Could not load hero videos'))},[load,refreshKey])

  const run=async(slot:LandingHeroCardSlot,action:()=>Promise<unknown>,message:string)=>{
    setBusy(slot);setError('');setDone('')
    try{
      await action();await load()
      setTitles(current=>({...current,[slot]:''}))
      setDone(message);onChanged?.()
    }catch(reason){setError(reason instanceof Error?reason.message:'Could not update this hero video')}
    finally{setBusy(undefined)}
  }
  const pick=(card:typeof heroCardSlots[number],file:File|undefined)=>{
    if(!file||busy)return
    void run(card.slot,()=>uploadHeroClip(card.slot,file,titles[card.slot]),`${card.label} is live on the landing page.`)
  }

  return <section id="admin-hero-side-videos" className="hero-cards-admin" aria-labelledby="hero-cards-admin-title">
    <header>
      <div><p className="kicker">LANDING HERO</p><h2 id="hero-cards-admin-title">Hero side videos</h2><p>Choose or drop one clip on a card and it goes live right away. MP4, MOV or WebM, up to 50 MB.</p></div>
      <a className="admin-ghost-btn" href="/animation-maker/#top" target="_blank" rel="noopener">View landing page ↗</a>
    </header>
    {error&&<div className="error-banner" role="alert">{error}</div>}
    {done&&<p className="hero-cards-done" role="status">✓ {done}</p>}
    <div className="hero-cards-grid">{heroCardSlots.map(card=>{
      const asset=assets.find(item=>item.slot===card.slot)
      const working=busy===card.slot
      return <article key={card.slot} id={`admin-slot-${card.slot}`} className={`hero-cards-item${working?' is-busy':''}`}
        onDragOver={event=>event.preventDefault()} onDrop={event=>{event.preventDefault();pick(card,event.dataTransfer.files[0])}}>
        <div className="hero-cards-preview">
          {asset?.mediaKind==='video'?<video key={asset.mediaUrl} src={asset.mediaUrl} muted loop autoPlay playsInline preload="metadata" aria-label={`Preview of ${asset.title}`}/>
            :<img src={asset?.mediaUrl||card.fallbackUrl} alt=""/>}
          <span className={asset?'is-live':''}>{working?'Uploading…':asset?'Live':'Default'}</span>
          <b>{asset?.title||card.cardTitle}</b>
        </div>
        <h3>{card.label}</h3>
        <input aria-label={`Title for ${card.label}`} placeholder="Title (optional)" maxLength={100} value={titles[card.slot]||''}
          onChange={event=>setTitles(current=>({...current,[card.slot]:event.target.value}))} disabled={Boolean(busy)}/>
        <label className={`admin-place-btn hero-cards-upload${busy?' is-disabled':''}`}>
          {working?'Uploading…':asset?'Replace clip':'Upload clip'}
          <input type="file" accept="video/mp4,video/webm,video/quicktime,.mp4,.m4v,.mov,.webm" aria-label={`Upload clip for ${card.label}`} disabled={Boolean(busy)}
            onChange={event=>{const file=event.target.files?.[0];event.target.value='';pick(card,file)}}/>
        </label>
        {asset&&<button type="button" className="hero-cards-reset" disabled={Boolean(busy)}
          onClick={()=>{if(confirm(`Restore the default artwork for ${card.label}?`))void run(card.slot,()=>api.deleteLandingMedia(card.slot),`${card.label} is back to the default artwork.`)}}>Restore default</button>}
      </article>
    })}</div>
  </section>
}
