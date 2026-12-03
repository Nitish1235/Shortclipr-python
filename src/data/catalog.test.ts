import {describe,expect,it} from 'vitest'
import {clipTypes,estimateCredits} from './catalog'

describe('ShortClipr visual format catalogue',()=>{
  it('exposes AI Auto as the sole user-selectable visual format',()=>{
    expect(clipTypes).toHaveLength(1)
    expect(clipTypes[0].name).toBe('AI Auto')
    expect(clipTypes[0].image).toBeTruthy()
  })

  it('uses render seconds as the transparent user entitlement',()=>{
    expect(estimateCredits('Stickman Sketch',30,'Stickman Sketch')).toBe(30)
    expect(estimateCredits('AI Auto',15,'AI Auto')).toBe(15)
    expect(estimateCredits('Inside-Look Cutaway',60,'Inside-Look Cutaway')).toBeGreaterThan(estimateCredits('AI Auto',15,'AI Auto'))
  })
})
