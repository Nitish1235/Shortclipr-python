import {describe,expect,it} from 'vitest'
import {clipTypes,estimateCredits} from './catalog'

describe('ShortClipr visual format catalogue',()=>{
  it('contains all 10 visual video formats with unique names and artwork',()=>{
    expect(clipTypes).toHaveLength(10)
    expect(new Set(clipTypes.map(type=>type.name)).size).toBe(10)
    expect(new Set(clipTypes.map(type=>type.image)).size).toBe(10)
  })

  it('uses render seconds as the transparent user entitlement',()=>{
    expect(estimateCredits('Stickman Sketch',30,'Stickman Sketch')).toBe(30)
    expect(estimateCredits('AI Auto',15,'AI Auto')).toBe(15)
    expect(estimateCredits('Inside-Look Cutaway',60,'Inside-Look Cutaway')).toBeGreaterThan(estimateCredits('AI Auto',15,'AI Auto'))
  })
})
