import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const runtimeRoot = fileURLToPath(new URL('../backend/app/parallax_studio/runtime/', import.meta.url))
const FILES = ['core', 'sets', 'props', 'rig', 'characters', 'film', 'compose']
const ID = 'virtual:parallax-runtime'
const RESOLVED = `\0parallax-runtime`

// Bundles the Parallax Studio render runtime so the picker can draw real frames.
export function parallaxRuntimePlugin() {
  return {
    name: 'parallax-runtime',
    resolveId(id) {
      if (id === ID) return RESOLVED
    },
    load(id) {
      if (id !== RESOLVED) return
      const sources = FILES.map(name => {
        const file = path.join(runtimeRoot, `${name}.js`)
        this.addWatchFile(file)
        return fs.readFileSync(file, 'utf8')
      })
      return `${sources.join('\n;\n')}\nexport default window.Parallax\n`
    },
  }
}
