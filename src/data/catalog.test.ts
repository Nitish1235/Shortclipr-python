import {describe,expect,it} from 'vitest'
import {animeMoreSubgroups,buildVisualStyleString,clipTypes,comicStyleModifiers,estimateCredits,styleCategories} from './catalog'

describe('ShortClipr 73-style visual genre catalogue',()=>{
  it('exposes all 5 genres with 73 distinct styles and unique artwork',()=>{
    expect(styleCategories.map(c=>c.id)).toEqual(['ai_auto','comic','anime_more','educational','documentary'])
    const comicStyles=clipTypes.filter(t=>t.category==='comic')
    const animeMoreStyles=clipTypes.filter(t=>t.category==='anime_more')
    const eduStyles=clipTypes.filter(t=>t.category==='educational')
    const docStyles=clipTypes.filter(t=>t.category==='documentary')
    expect(comicStyles).toHaveLength(13)
    expect(animeMoreStyles).toHaveLength(40)
    expect(eduStyles).toHaveLength(10)
    expect(docStyles).toHaveLength(10)
    const all73=[...comicStyles,...animeMoreStyles,...eduStyles,...docStyles]
    expect(all73).toHaveLength(73)
    expect(new Set(clipTypes.map(t=>t.name)).size).toBe(74) // AI Auto + 73 styles
    expect(new Set(all73.map(t=>t.image)).size).toBe(73)
    expect(animeMoreSubgroups).toHaveLength(7)
    expect(comicStyleModifiers).toHaveLength(4)
  })

  it('builds composable visual style strings cleanly for any style',()=>{
    expect(buildVisualStyleString('AI Auto','hormozi_gold')).toBe('AI Auto|captions:hormozi_gold')
    expect(
      buildVisualStyleString('Cyberpunk & Neon Sci-Fi','hormozi_gold',{
        expr:'shock',move:'wild_take',bg:'speed_lines',tone:'dark'
      })
    ).toBe('Cyberpunk & Neon Sci-Fi|expr:shock|move:wild_take|bg:speed_lines|tone:dark|captions:hormozi_gold')
  })

  it('uses render seconds as the transparent user entitlement',()=>{
    expect(estimateCredits('Grotesque / Gross-out Cartoon',30,'Grotesque / Gross-out Cartoon')).toBe(30)
    expect(estimateCredits('AI Auto',15,'AI Auto')).toBe(15)
    expect(estimateCredits('Animated Vector Explainer',60,'Animated Vector Explainer')).toBeGreaterThan(estimateCredits('AI Auto',15,'AI Auto'))
  })
})
