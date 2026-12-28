import { useEffect, useState } from 'react'
import { api, apiConfigured, demoMode } from './api'
import type { ParallaxPreviewFilm, ParallaxPreviews } from '../types'

type Runtime = typeof import('virtual:parallax-runtime').default

let engine: Promise<{ data: ParallaxPreviews; runtime: Runtime } | null> | null = null
const frames = new Map<string, string>()

function loadEngine() {
  engine ??= api.parallaxPreviews()
    .then(async data => {
      if (!data?.formats || !data.looks) return null
      const { default: runtime } = await import('virtual:parallax-runtime')
      return { data, runtime }
    })
    .catch(() => { engine = null; return null })
  return engine
}

function draw(runtime: Runtime, data: ParallaxPreviews, key: string, source: ParallaxPreviewFilm, look: string) {
  const cached = frames.get(key)
  if (cached) return cached
  // The runtime keeps one active look, so each frame is prepared and drawn together.
  const film = runtime.film.prepare({ ...structuredClone(source), look }, data.vocabulary)
  const canvas = document.createElement('canvas')
  canvas.width = source.width
  canvas.height = source.height
  const g = canvas.getContext('2d')
  if (!g) throw new Error('Canvas is unavailable')
  runtime.film.render(film, g, data.at)
  const url = canvas.toDataURL('image/jpeg', 0.86)
  frames.set(key, url)
  return url
}

const nextTask = () => new Promise(resolve => setTimeout(resolve, 0))

export type ParallaxPreviewImages = { available: boolean; formats: Record<string, string>; looks: Record<string, string> }

// Draws each format scene in the chosen look and each look on a shared scene.
export function useParallaxPreviews(look: string): ParallaxPreviewImages {
  const [images, setImages] = useState<ParallaxPreviewImages>({ available: apiConfigured && !demoMode, formats: {}, looks: {} })

  useEffect(() => {
    let live = true
    ;(async () => {
      const loaded = await loadEngine()
      if (!live) return
      setImages(prev => prev.available === Boolean(loaded) ? prev : { ...prev, available: Boolean(loaded) })
      if (!loaded) return
      const { data, runtime } = loaded
      const jobs: ['formats' | 'looks', string, ParallaxPreviewFilm, string][] = []
      for (const [id, film] of Object.entries(data.formats)) jobs.push(['formats', id, film, data.looks[look] ? look : film.look])
      for (const [id, film] of Object.entries(data.looks)) jobs.push(['looks', id, film, id])
      for (const [group, id, film, style] of jobs) {
        const key = `${group}:${id}:${style}`
        if (!frames.has(key)) await nextTask()
        if (!live) return
        try {
          const url = draw(runtime, data, key, film, style)
          setImages(prev => prev[group][id] === url ? prev : { ...prev, [group]: { ...prev[group], [id]: url } })
        } catch {
          // Keep the plain card when a frame cannot be drawn.
        }
      }
    })()
    return () => { live = false }
  }, [look])

  return images
}
