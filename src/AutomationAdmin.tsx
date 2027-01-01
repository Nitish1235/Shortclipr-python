import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { api } from './lib/api'
import { formatSchedulerWhen } from './lib/scheduler-time'
import type { AutomationChannel, AutomationDashboard } from './types'

type AutomationView = 'overview' | 'channels' | 'scheduler' | 'videos'

const pick = <T,>(row: Record<string, unknown> | undefined, camel: string, snake: string, fallback: T): T => {
  if (!row) return fallback
  const value = row[camel] ?? row[snake]
  return (value === undefined || value === null ? fallback : value) as T
}

const when = (value: unknown) => formatSchedulerWhen(value)

const camelize = (value: unknown): unknown => {
  if (Array.isArray(value)) return value.map(camelize)
  if (!value || typeof value !== 'object') return value
  return Object.fromEntries(Object.entries(value as Record<string, unknown>).map(([key, nested]) => [
    key.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase()),
    camelize(nested),
  ]))
}

export function AutomationAdmin({ view }: { view: AutomationView }) {
  const [dash, setDash] = useState<AutomationDashboard>()
  const [activeId, setActiveId] = useState<string>()
  const [channel, setChannel] = useState<AutomationChannel>()
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const next = camelize(await api.automationDashboard()) as AutomationDashboard
      setDash(next)
      setError('')
      const first = next.channels[0]?.id
      setActiveId(current => current ?? first)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not load automation studio')
    }
  }, [])

  useEffect(() => { void load() }, [load])
  useEffect(() => {
    if (!activeId) return
    api.automationChannel(activeId).then(value => setChannel(camelize(value) as AutomationChannel)).catch(reason => setError(reason instanceof Error ? reason.message : 'Could not open channel'))
  }, [activeId, dash])
  useEffect(() => {
    const params = new URLSearchParams(location.search)
    const provider = params.get('provider')
    if ((provider !== 'instagram' && provider !== 'youtube') || params.get('isSuccess') == null) return
    const storageKey = provider === 'youtube' ? 'shortclipr.youtubeConnectChannel' : 'shortclipr.instagramConnectChannel'
    const label = provider === 'youtube' ? 'YouTube' : 'Instagram'
    const channelId = sessionStorage.getItem(storageKey)
    const clean = () => history.replaceState(null, '', location.pathname)
    if (params.get('isSuccess') !== 'true') {
      setError(params.get('error') || `${label} connection did not finish.`)
      clean()
      return
    }
    if (!channelId) {
      setNotice(`${label} returned. Open the channel and click Refresh identity.`)
      clean()
      return
    }
    const refresh = provider === 'youtube' ? api.refreshAutomationYoutube(channelId) : api.refreshAutomationInstagram(channelId)
    void refresh.then(updated => {
      setActiveId(channelId)
      setChannel(camelize(updated) as AutomationChannel)
      setNotice(`${label} account connected.`)
      sessionStorage.removeItem(storageKey)
      void load()
    }).catch(reason => setError(reason instanceof Error ? reason.message : `${label} connected, but the channel identity could not be refreshed.`)).finally(clean)
  }, [load])

  const scheduler = dash?.scheduler ?? {}
  const interval = Number(pick(scheduler as Record<string, unknown>, 'intervalMinutes', 'interval_minutes', 150))
  const paused = Boolean(pick(scheduler as Record<string, unknown>, 'paused', 'paused', false))
  const missing = dash?.missingSecrets ?? dash?.missing_secrets ?? []
  const generationJobs = (dash?.generationJobs ?? dash?.generation_jobs ?? []) as Array<Record<string, unknown>>
  const publishJobs = (dash?.publishJobs ?? dash?.publish_jobs ?? []) as Array<Record<string, unknown>>

  const saveChannel = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!channel) return
    setBusy(true); setError(''); setNotice('')
    const form = new FormData(event.currentTarget)
    try {
      const updated = await api.updateAutomationChannel(channel.id, {
        name: String(form.get('name') || ''),
        niche: String(form.get('niche') || ''),
        audience: String(form.get('audience') || ''),
        topicsFocus: String(form.get('topicsFocus') || ''),
        topicsAvoid: String(form.get('topicsAvoid') || ''),
        language: String(form.get('language') || 'en'),
        storytellingPersonality: String(form.get('storytellingPersonality') || ''),
        tone: String(form.get('tone') || ''),
        creativeInstructions: String(form.get('creativeInstructions') || ''),
        visualDirection: String(form.get('visualDirection') || ''),
        generationEnabled: form.get('generationEnabled') === 'on',
        instagramPublishEnabled: form.get('instagramPublishEnabled') === 'on',
        youtubePublishEnabled: form.get('youtubePublishEnabled') === 'on',
        youtubePrivacy: String(form.get('youtubePrivacy') || 'public'),
        instagramShareToFeed: form.get('instagramShareToFeed') === 'on',
        paused: form.get('paused') === 'on',
      })
      setChannel(updated)
      setNotice('Channel settings saved.')
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save channel')
    } finally {
      setBusy(false)
    }
  }

  const connect = async (platform: 'instagram' | 'youtube') => {
    if (!channel) return
    setBusy(true); setError('')
    try {
      const result = platform === 'instagram' ? await api.connectAutomationInstagram(channel.id) : await api.connectAutomationYoutube(channel.id)
      if (platform === 'instagram') sessionStorage.setItem('shortclipr.instagramConnectChannel', channel.id)
      if (platform === 'youtube') sessionStorage.setItem('shortclipr.youtubeConnectChannel', channel.id)
      if (result.url.startsWith('http')) location.assign(result.url)
      else setNotice(`Demo mode: ${platform} connect is simulated. No credentials are shown.`)
    } catch (reason) {
      const fallback = platform === 'youtube'
        ? 'Post for Me rejected the YouTube connect request.'
        : 'Could not start account connection'
      setError(reason instanceof Error ? reason.message : fallback)
    } finally {
      setBusy(false)
    }
  }

  const videos = useMemo(() => {
    return (dash?.channels ?? []).flatMap(item => ((item.videos ?? []) as Array<Record<string, unknown>>).map(video => ({ ...video, channelName: item.name, channelId: item.id })))
  }, [dash])

  if (!dash) return <section className="automation-admin"><div className="admin-empty">{error || 'Loading automation studio…'}</div></section>

  return (
    <section className="automation-admin">
      <div className="page-intro admin-intro">
        <div>
          <p className="kicker">AUTOMATION STUDIO / 2D ONLY</p>
          <h1>Five channels.<br /><em>One control room.</em></h1>
          <p>Generation, Instagram, and YouTube stay isolated per channel. Tokens never appear in this panel.</p>
        </div>
        <button type="button" className="admin-place-btn" onClick={() => void load()}>Refresh ↻</button>
      </div>
      {error && <div className="error-banner">{error}</div>}
      {notice && view !== 'scheduler' && <div className="automation-notice" role="status">{notice}</div>}
      {missing.length > 0 && <div className="automation-missing">Live publishing is blocked until these secrets exist: {missing.join(', ')}</div>}

      {view === 'overview' && (
        <>
          <div className="admin-kpi-grid">
            <article className="admin-kpi-card is-accent"><span>GENERATED</span><strong>{dash.totals.generated}</strong><p>READY automation films</p></article>
            <article className="admin-kpi-card"><span>PUBLISHED</span><strong>{dash.totals.published}</strong><p>Confirmed platform uploads</p></article>
            <article className="admin-kpi-card"><span>PENDING</span><strong>{dash.totals.pending}</strong><p>Generation or publish jobs</p></article>
            <article className="admin-kpi-card"><span>FAILED</span><strong>{dash.totals.failed}</strong><p>Needs retry from Videos</p></article>
          </div>
          <div className="automation-status-row">
            <p>Next scheduled execution: <b>{when(pick(scheduler as Record<string, unknown>, 'nextRunAt', 'next_run_at', ''))}</b></p>
            <p>Last successful execution: <b>{when(pick(scheduler as Record<string, unknown>, 'lastSuccessAt', 'last_success_at', ''))}</b></p>
            <p>Scheduler: <b>{paused ? 'Paused' : 'Running'}</b> · every {interval} minutes</p>
            <p>Model: <b>{dash.model || 'gpt-6-luna'}</b></p>
          </div>
          <div className="automation-card-grid">
            {dash.channels.map(item => (
              <article key={item.id} className="automation-channel-card">
                <small>CHANNEL {item.slot} · 2D</small>
                <h2>{item.name}</h2>
                <p>{item.niche}</p>
                <dl>
                  <div><dt>Instagram</dt><dd>{item.instagram?.displayName || item.instagram?.status || 'disconnected'}</dd></div>
                  <div><dt>YouTube</dt><dd>{item.youtube?.displayName || item.youtube?.status || 'disconnected'}</dd></div>
                  <div><dt>Automation</dt><dd>{item.generationEnabled && !item.paused ? 'Enabled' : 'Disabled'}</dd></div>
                  <div><dt>Last generation</dt><dd>{when(item.lastGenerationAt)}</dd></div>
                  <div><dt>Last publish</dt><dd>{when(item.lastPublishAt)}</dd></div>
                  <div><dt>Generated</dt><dd>{item.generatedCount}</dd></div>
                  <div><dt>Published</dt><dd>{item.publishedCount}</dd></div>
                  <div><dt>Pending / failed</dt><dd>{item.pendingJobs} / {item.failedJobs}</dd></div>
                </dl>
                <button type="button" onClick={() => setActiveId(item.id)}>Open channel</button>
              </article>
            ))}
          </div>
        </>
      )}

      {view === 'channels' && channel && (
        <div className="automation-channel-editor">
          <div className="automation-channel-tabs">
            {dash.channels.map(item => (
              <button type="button" key={item.id} className={item.id === channel.id ? 'active' : ''} onClick={() => setActiveId(item.id)}>{item.slot}. {item.name}</button>
            ))}
          </div>
          <form onSubmit={saveChannel} className="automation-form">
            <h2>{channel.name}</h2>
            <label>Name<input name="name" defaultValue={channel.name} key={channel.id + 'name'} /></label>
            <label>Niche / domain<input name="niche" defaultValue={channel.niche} key={channel.id + 'niche'} /></label>
            <label>Audience<textarea name="audience" defaultValue={channel.audience} key={channel.id + 'aud'} /></label>
            <label>Topics to focus on<textarea name="topicsFocus" defaultValue={channel.topicsFocus} key={channel.id + 'focus'} /></label>
            <label>Topics to avoid<textarea name="topicsAvoid" defaultValue={channel.topicsAvoid} key={channel.id + 'avoid'} /></label>
            <label>Language<input name="language" defaultValue={channel.language} key={channel.id + 'lang'} /></label>
            <label>Storytelling personality<textarea name="storytellingPersonality" defaultValue={channel.storytellingPersonality} key={channel.id + 'pers'} /></label>
            <label>Tone<input name="tone" defaultValue={channel.tone} key={channel.id + 'tone'} /></label>
            <label>Creative instructions<textarea name="creativeInstructions" defaultValue={channel.creativeInstructions} key={channel.id + 'crea'} /></label>
            <label>Visual direction<textarea name="visualDirection" defaultValue={channel.visualDirection} key={channel.id + 'vis'} /></label>
            <fieldset className="automation-toggles">
              <legend>Automation controls</legend>
              <label className="automation-check"><input type="checkbox" name="generationEnabled" defaultChecked={channel.generationEnabled} key={channel.id + 'gen'} /><span>Enable generation</span></label>
              <label className="automation-check"><input type="checkbox" name="instagramPublishEnabled" defaultChecked={channel.instagramPublishEnabled} key={channel.id + 'igp'} /><span>Instagram publishing</span></label>
              <label className="automation-check"><input type="checkbox" name="youtubePublishEnabled" defaultChecked={channel.youtubePublishEnabled} key={channel.id + 'ytp'} /><span>YouTube publishing</span></label>
              <label className="automation-check"><input type="checkbox" name="instagramShareToFeed" defaultChecked={channel.instagramShareToFeed} key={channel.id + 'feed'} /><span>Share Reels to feed</span></label>
              <label className="automation-check"><input type="checkbox" name="paused" defaultChecked={channel.paused} key={channel.id + 'pause'} /><span>Pause this channel</span></label>
              <label className="automation-select">YouTube visibility
                <select name="youtubePrivacy" defaultValue={channel.youtubePrivacy} key={channel.id + 'priv'}>
                  <option value="public">Public</option>
                  <option value="unlisted">Unlisted</option>
                  <option value="private">Private</option>
                </select>
              </label>
            </fieldset>
            <button type="submit" className="automation-save" disabled={busy}>Save channel</button>
          </form>
          <div className="automation-connections">
            <article>
              <h3>Instagram · Post for Me</h3>
              <p>Status: {channel.instagram?.status || 'disconnected'}</p>
              <p>Identity: {channel.instagram?.displayName || 'Not connected'} {channel.instagram?.handle || ''}</p>
              <p>Permissions: {channel.instagram?.permissionStatus || 'unknown'}</p>
              <p>Credentials stay on the server. This panel never shows tokens.</p>
              <div className="automation-connection-actions">
                <button type="button" onClick={() => void connect('instagram')} disabled={busy}>Connect Instagram</button>
                <button type="button" onClick={() => channel && api.refreshAutomationInstagram(channel.id).then(setChannel)} disabled={busy}>Refresh identity</button>
                <button type="button" onClick={() => channel && api.disconnectAutomation(channel.id, 'instagram').then(setChannel)} disabled={busy}>Disconnect</button>
              </div>
            </article>
            <article>
              <h3>YouTube · Post for Me</h3>
              <p>Status: {channel.youtube?.status || 'disconnected'}</p>
              <p>Identity: {channel.youtube?.displayName || 'Not connected'} {channel.youtube?.handle || ''}</p>
              <p>Permissions: {channel.youtube?.permissionStatus || 'unknown'}</p>
              <p>Credentials stay on the server. This panel never shows tokens.</p>
              <div className="automation-connection-actions">
                <button type="button" onClick={() => void connect('youtube')} disabled={busy}>Connect YouTube</button>
                <button type="button" onClick={() => channel && api.refreshAutomationYoutube(channel.id).then(updated => setChannel(camelize(updated) as AutomationChannel)).catch(reason => setError(reason instanceof Error ? reason.message : 'Could not refresh YouTube identity'))} disabled={busy}>Refresh identity</button>
                <button type="button" onClick={() => channel && api.disconnectAutomation(channel.id, 'youtube').then(setChannel)} disabled={busy}>Disconnect</button>
              </div>
            </article>
          </div>
        </div>
      )}

      {view === 'scheduler' && (
        <div className="automation-scheduler">
          <form className="automation-form" onSubmit={async event => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            await api.updateAutomationScheduler({ intervalMinutes: Number(form.get('intervalMinutes') || 150) })
            setNotice(`Scheduler interval saved: ${Number(form.get('intervalMinutes') || 150)} minutes.`)
            await load()
          }}>
            <h2>Scheduler</h2>
            <label>Generation interval (minutes)
              <input name="intervalMinutes" type="number" min={15} max={1440} defaultValue={interval} />
            </label>
            <p>Default is 150 minutes. Next run: {when(pick(scheduler as Record<string, unknown>, 'nextRunAt', 'next_run_at', ''))}</p>
            <p>Worker slots available: {dash.workers?.available ?? 0}. Queued generation: {dash.workers?.queuedGeneration ?? dash.workers?.queued_generation ?? 0}.</p>
            <p>Batches: channels 1+2, then 3+4, then 5. One active job per channel.</p>
            <div className="automation-toggles">
              <button type="submit">Save interval</button>
              <button type="button" onClick={() => api.updateAutomationScheduler({ paused: !paused }).then(() => { setNotice(paused ? 'Scheduling resumed.' : 'Scheduling paused.'); return load() })}>{paused ? 'Resume scheduling' : 'Pause scheduling'}</button>
              <button type="button" onClick={() => api.runAutomationBatch().then(() => { setNotice('Batch trigger accepted. Eligible channels stay queued until a worker slot opens.'); return load() })}>Manually trigger a batch</button>
            </div>
            {notice && <p className="automation-inline-notice" role="status">{notice}</p>}
          </form>
          <h3>Job queue</h3>
          <ul className="automation-job-list">
            {generationJobs.map(job => <li key={String(job.id)}>{String(job.channel_name || job.channelName)} · batch {String(job.batch_index || job.batchIndex)} · {String(job.status)}</li>)}
            {!generationJobs.length && <li>No generation jobs queued.</li>}
          </ul>
        </div>
      )}

      {view === 'videos' && (
        <div className="automation-videos">
          {(dash.channels ?? []).map(item => (
            <section key={item.id}>
              <h2>{item.name}</h2>
              <h3>AI-selected topics</h3>
              <ul>{(item.topics ?? []).map((topic, index) => <li key={index}>{String(topic.topic)} · {String(topic.status)}</li>)}</ul>
              <h3>Generated videos</h3>
              <div className="automation-video-grid">
                {((item.videos ?? []) as Array<Record<string, unknown>>).map(video => (
                  <article key={String(video.id)}>
                    <b>{String(video.title || video.id)}</b>
                    <p>Status: {String(video.status)}</p>
                    {video.preview_url || video.previewUrl ? <video controls src={String(video.preview_url || video.previewUrl)} /> : <p>Preview appears when the film is READY.</p>}
                    {Object.keys((video.instagramMetadata || video.instagram_metadata || {}) as object).length > 0 && <pre>{JSON.stringify(video.instagramMetadata || video.instagram_metadata, null, 2)}</pre>}
                    {Object.keys((video.youtubeMetadata || video.youtube_metadata || {}) as object).length > 0 && <pre>{JSON.stringify(video.youtubeMetadata || video.youtube_metadata, null, 2)}</pre>}
                    {String(video.status) === 'ready' && <button type="button" onClick={() => api.publishAutomationVideo(String(video.id)).then(() => load())}>Manually publish READY video</button>}
                  </article>
                ))}
              </div>
            </section>
          ))}
          {!videos.length && <div className="admin-empty">No automation videos yet. Enable a channel and run a batch.</div>}
          <h3>Publishing results</h3>
          <ul className="automation-job-list">
            {publishJobs.map(job => (
              <li key={String(job.id)}>
                {String(job.channel_name || job.channelName)} · {String(job.platform)} · {String(job.status)}
                {job.publication_url || job.publicationUrl ? <> · <a href={String(job.publication_url || job.publicationUrl)}>Open post</a></> : null}
                {String(job.status) === 'failed' && <button type="button" onClick={() => api.retryAutomationPublish(String(job.id)).then(() => load())}>Retry</button>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
