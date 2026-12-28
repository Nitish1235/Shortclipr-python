import { afterEach, describe, expect, it, vi } from 'vitest'
import { heroClipTitle, uploadHeroClip } from './HeroCardsAdmin'
import { api } from './lib/api'

vi.mock('./lib/api', () => ({ api: { uploadLandingMedia: async () => ({}) } }))

describe('hero card uploads', () => {
  afterEach(() => vi.restoreAllMocks())

  it('derives a readable title from the file name', () => {
    expect(heroClipTitle('moon_landing-story.mp4', 'Default')).toBe('Moon landing story')
    expect(heroClipTitle('IMG_2041.mov', 'Default')).toBe('Default')
    expect(heroClipTitle('final.mp4', 'Default')).toBe('Default')
  })

  it('uploads one clip straight to its slot', async () => {
    const upload = vi.spyOn(api, 'uploadLandingMedia').mockResolvedValue({} as never)
    await uploadHeroClip('landing_hero_left_2', new File(['x'], 'space_race.mov'))
    const form = upload.mock.calls[0][0]
    expect(form.get('slot')).toBe('landing_hero_left_2')
    expect(form.get('title')).toBe('Space race')
    expect((form.get('media') as File).type).toBe('video/quicktime')
  })

  it('rejects files that are not videos', async () => {
    await expect(uploadHeroClip('landing_hero_left_1', new File(['x'], 'a.png', { type: 'image/png' }))).rejects.toThrow('MP4')
  })
})
