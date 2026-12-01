import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const storyRoot = fileURLToPath(new URL('../story-machine', import.meta.url))

const mimeTypes = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.json': 'application/json; charset=utf-8',
}

export function landingDevRoutingPlugin() {
  return {
    name: 'shortclipr-landing-dev-routing',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const rawUrl = req.url || '/'
        const [pathname] = rawUrl.split('?')

        if (pathname === '/' || pathname === '/animation-maker' || pathname === '/story-machine' || pathname === '/story-machine/') {
          res.statusCode = 302
          res.setHeader('Location', '/animation-maker/')
          res.end()
          return
        }

        if (pathname.startsWith('/animation-maker/')) {
          const rel = pathname.slice('/animation-maker/'.length) || 'index.html'
          const filePath = path.resolve(storyRoot, rel)
          if (filePath.startsWith(storyRoot) && fs.existsSync(filePath) && fs.statSync(filePath).isFile()) {
            const ext = path.extname(filePath).toLowerCase()
            res.statusCode = 200
            res.setHeader('Content-Type', mimeTypes[ext] || 'application/octet-stream')
            fs.createReadStream(filePath).pipe(res)
            return
          }
        }

        next()
      })
    },
  }
}
