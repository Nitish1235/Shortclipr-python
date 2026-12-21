import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const publicDir = join(root, 'public');

// ============================================================================
// 1. CORE MONEY PAGES — Creator-native, pain-point-driven, high-converting copy
// ============================================================================
const moneyPageRewrites = {
  'faceless-video-maker': {
    eyebrow: 'SHORTCLIPR / FACELESS AI VIDEO GENERATOR',
    lead: 'Build a monetizable faceless channel without filming yourself, hiring editors, or posting recycled stock clips. Type one topic and ShortClipr renders crisp code-driven animation, natural voiceover, and synced captions in 3–4 minutes.',
    quickTitle: 'Why faceless creators switch to code-driven animation',
    quickBody: 'Most faceless video tools stitch generic stock footage or flickering AI stills that viewers swipe past in 2 seconds. ShortClipr compiles your script into crisp vector motion graphics—maps, diagrams, characters, and readable on-screen labels—so every Short looks custom-animated and stands out in YouTube Shorts, TikTok, and Reels feeds.',
    bodySections: `
      <section class="intro split" id="faceless-formats">
        <div>
          <p class="eyebrow">BUILT FOR RETENTION &amp; MONETIZATION</p>
          <h2>Stop posting generic<br><span>stock-clip slideshows.</span></h2>
        </div>
        <div>
          <p>YouTube and TikTok reward original visual storytelling—not recycled stock B-roll with robotic TTS. ShortClipr gives solo faceless creators a real motion-graphics studio powered by one text brief:</p>
          <ul>
            <li><b>Science &amp; curiosity explainers:</b> Zoom into cutaway diagrams, scale comparisons, and labeled animations viewers rewatch.</li>
            <li><b>Animated history &amp; maps:</b> Trace borders, battles, and trade routes with razor-sharp labels that never warp or misspell.</li>
            <li><b>Visual quizzes &amp; brain teasers:</b> Built-in countdown pauses and A/B/C reveals engineered to flood your comment section.</li>
            <li><b>Character comedy &amp; micro-stories:</b> Multi-character AI voice casting with consistent comic and 2.5D animated styles.</li>
          </ul>
        </div>
      </section>
      <section class="steps">
        <div class="section-head">
          <div><p class="eyebrow">3-MINUTE WORKFLOW</p><h2>ONE BRIEF.<br><em>READY TO UPLOAD.</em></h2></div>
          <p>Go from raw idea to finished 1080×1920 HD MP4 without opening CapCut or After Effects.</p>
        </div>
        <div class="step-grid">
          <article><span>01 / WRITE 2 SENTENCES</span><h3>Drop in your topic or hook.</h3><p>Describe the question, mystery, or story—or click one of our proven faceless channel prompt templates.</p></article>
          <article><span>02 / PICK STYLE &amp; VOICE</span><h3>Choose from 5 genres &amp; 70+ styles.</h3><p>Select Flat Vector, Comic Panels, Isometric, Documentary Map, or AI Auto—plus studio voiceover and caption styling.</p></article>
          <article><span>03 / DOWNLOAD HD MP4</span><h3>Post to Shorts, TikTok &amp; Reels.</h3><p>Your video renders in the cloud in 3–4 minutes. Download a clean, watermark-free MP4 in 9:16, 1:1, or 16:9.</p></article>
        </div>
      </section>
      <section class="intro split">
        <div>
          <p class="eyebrow">REAL BRIEF → FINISHED SHORT</p>
          <h2>What a 30-second<br>faceless brief looks like.</h2>
        </div>
        <div>
          <p><b>Niche:</b> Daily Curiosity / Science Shorts (9:16 vertical, 30 seconds)</p>
          <h3>Copy-ready prompt</h3>
          <blockquote>“Explain why every airplane window has a tiny hole at the bottom. Open on a close-up of a passenger window at 35,000 feet, animate the three acrylic panes with pressure arrows showing how the breather hole balances cabin pressure, and end with why that tiny hole keeps the outer pane from cracking.”</blockquote>
          <p>That 3-sentence brief gives ShortClipr an instant visual hook (frame 1), a clean labeled cutaway diagram, and a satisfying payoff viewers share and replay.</p>
        </div>
      </section>`,
  },

  'animated-youtube-shorts-maker': {
    eyebrow: 'SHORTCLIPR / AI YOUTUBE SHORTS GENERATOR',
    lead: 'Ship daily 9:16 animated YouTube Shorts that hold 80%+ retention—without spending 5 hours keyframing in After Effects or fighting garbled diffusion video. Script, vector animation, studio narration, and synced captions generated in one pass.',
    quickTitle: 'Built specifically for YouTube Shorts retention & RPM',
    quickBody: 'YouTube Shorts viewers decide whether to swipe in under 1.5 seconds. ShortClipr builds vertical 9:16 motion graphics with bold mobile-safe captions, instant frame-1 visual hooks, and crisp vector diagrams—so your channel earns longer watch time, replays, and clean Partner Program monetization.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">WHY SHORTS CREATORS USE SHORTCLIPR</p>
          <h2>Win the first<br><span>1.5 seconds.</span></h2>
        </div>
        <div>
          <p>Generic video editors force you to hunt stock clips, cut audio silences, and manually time every caption. ShortClipr automates the entire Shorts pipeline so you can publish consistently:</p>
          <ul>
            <li><b>Native 9:16 vertical composition:</b> Every diagram, map label, and caption stays inside YouTube's mobile safe zone—never hidden behind the like/subscribe buttons.</li>
            <li><b>Exact 15s, 30s, 45s &amp; 60s pacing:</b> Pick the exact runtime that fits your hook and payoff without awkward filler.</li>
            <li><b>Multi-voice narration &amp; word-level captions:</b> Deepgram Flux studio voices synced tightly to animated visual beats.</li>
            <li><b>Original, monetizable visuals:</b> Every video is freshly compiled from your brief—never reused template clips that trigger reused-content flags.</li>
          </ul>
        </div>
      </section>
      <section class="steps">
        <div class="section-head">
          <div><p class="eyebrow">FROM IDEA TO YOUTUBE STUDIO</p><h2>DAILY SHORTS.<br><em>ZERO BURNOUT.</em></h2></div>
          <p>Batch a week of high-retention animated Shorts in under an hour.</p>
        </div>
        <div class="step-grid">
          <article><span>01 / PICK A HOOK</span><h3>Start with a curiosity gap.</h3><p>Type a "Why does...", "What if...", or visual riddle prompt tailored to your Shorts niche.</p></article>
          <article><span>02 / SET 9:16 &amp; STYLE</span><h3>Lock your channel's visual look.</h3><p>Reuse the same animation style, voice, and caption preset so subscribers recognize your Shorts instantly.</p></article>
          <article><span>03 / UPLOAD &amp; SCALE</span><h3>Export crisp 1080×1920 MP4.</h3><p>Download your finished Short in 3–4 minutes and schedule straight in YouTube Studio.</p></article>
        </div>
      </section>`,
  },

  'animated-explainer-video-maker': {
    eyebrow: 'SHORTCLIPR / ANIMATED EXPLAINER STUDIO',
    lead: 'Turn complex science, tech, finance, or business topics into razor-sharp animated explainers in minutes. Code-driven vector diagrams keep every number, arrow, and label 100% readable—no flickering AI text.',
    quickTitle: 'Why code-driven animation wins for explainers',
    quickBody: 'Pixel-diffusion video models (Sora, Kling, Runway) hallucinate spellings, warp charts, and break arrows mid-shot. ShortClipr compiles explainer scenes programmatically in Canvas 2D so timelines, cutaways, comparisons, and callouts stay sharp on every single frame.',
    bodySections: `
      <section class="intro split" id="explainer-framework">
        <div>
          <p class="eyebrow">THE 3-BEAT EXPLAINER FORMULA</p>
          <h2>Question.<br><span>Visual proof.</span><br>Aha moment.</h2>
        </div>
        <div>
          <p>Great 30-to-60 second explainers don't dump a textbook onto the screen—they make one hidden mechanism visually obvious:</p>
          <ol>
            <li><b>The Everyday Hook (0–3s):</b> Start with something viewers recognize ("Why does your phone GPS need Einstein's relativity?").</li>
            <li><b>The Animated Diagram (3–25s):</b> Strip away clutter and show the exact moving parts—orbits, pressure arrows, money flow, or side-by-side scale.</li>
            <li><b>The Sticky Takeaway (25–35s):</b> Close with one crisp visual rule viewers remember and share.</li>
          </ol>
        </div>
      </section>
      <section class="steps">
        <div class="section-head">
          <div><p class="eyebrow">NO AFTER EFFECTS REQUIRED</p><h2>AGENCY-GRADE<br><em>EXPLAINERS IN MINUTES.</em></h2></div>
          <p>Skip $1,500 freelancer quotes and 5-day turnaround times.</p>
        </div>
        <div class="step-grid">
          <article><span>01 / PASTE YOUR TOPIC</span><h3>Write plain English.</h3><p>No storyboard software needed—just describe what you want explained and who is watching.</p></article>
          <article><span>02 / VECTOR MOTION</span><h3>Readable diagrams &amp; labels.</h3><p>ShortClipr generates custom vector visuals, smooth camera pans, narration, and synced captions automatically.</p></article>
          <article><span>03 / MULTI-FORMAT</span><h3>9:16, 16:9 &amp; 1:1 exports.</h3><p>Use 9:16 for Shorts/Reels, 16:9 for YouTube/classrooms/decks, or 1:1 for LinkedIn feeds.</p></article>
        </div>
      </section>`,
  },

  'ai-cartoon-video-maker': {
    eyebrow: 'SHORTCLIPR / AI CARTOON GENERATOR',
    lead: 'Turn a funny idea, dialogue, or character fable into a stylized animated cartoon short with expressive rigs, multi-character AI voice casting, and comic pacing—without drawing a single frame.',
    quickTitle: 'Consistent characters & multi-voice comic acting',
    quickBody: 'Most AI cartoon tools morph your character into a stranger on every cut and use one flat narrator voice. ShortClipr uses parametric comic character rigs and automatic multi-character voice casting so every character keeps their look, expressions, and distinct voice from setup to punchline.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">MADE FOR COMIC &amp; FABLE CREATORS</p>
          <h2>Characters that<br><span>actually act.</span></h2>
        </div>
        <div>
          <p>Whether you run a comedy Shorts channel, animated storytime account, or kids fable series, ShortClipr handles the heavy lifting:</p>
          <ul>
            <li><b>Multi-character AI voice casting:</b> Give grumpy toasters, rival coworkers, or quirky animals distinct voices automatically.</li>
            <li><b>Expressive comic styles:</b> Choose Expressive Sketch, Graphic Novel, Paper Cutout, Watercolor Storybook, or Anime Cinema.</li>
            <li><b>Tight comedic timing:</b> Built-in 15s, 30s, 45s, and 60s pacing so jokes land cleanly without dead air.</li>
            <li><b>Zero rigging or lip-sync work:</b> Type the premise and let the studio handle staging, motion, voice, and captions.</li>
          </ul>
        </div>
      </section>`,
  },

  'text-to-animation': {
    eyebrow: 'SHORTCLIPR / TEXT TO ANIMATED VIDEO',
    lead: 'Go directly from a 2-sentence text prompt to a finished, voiced, captioned animated MP4. No keyframes, no layer timelines, and no stitching 5-second AI clips together.',
    quickTitle: 'End-to-end text-to-animation in one cloud render',
    quickBody: 'Other text-to-video tools hand you silent 5-second clips that you still have to script, voice, caption, and edit together. ShortClipr compiles the entire 15s–60s video—story beats, code-driven vector motion, studio voiceover, sound pacing, and bold captions—in one automated pass.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">PROMPT IN. MP4 OUT.</p>
          <h2>Skip the timeline.<br><span>Keep the craft.</span></h2>
        </div>
        <div>
          <p>Paste a raw idea, bullet list, or mini script and watch ShortClipr turn it into a cohesive animated short:</p>
          <ul>
            <li><b>Automatic scene planning:</b> Breaks your prompt into hook, visual proof, and payoff beats timed to your chosen duration.</li>
            <li><b>70+ art-directed visual styles:</b> From Flat Vector and Isometric Miniature to Neon Noir, Blueprint Drafting, and Comic Panels.</li>
            <li><b>Sharp typography &amp; diagrams:</b> Text, numbers, maps, and charts render as true vectors—never melted diffusion gibberish.</li>
          </ul>
        </div>
      </section>`,
  },

  'animated-map-video-maker': {
    eyebrow: 'SHORTCLIPR / ANIMATED MAP VIDEO MAKER',
    lead: 'Create viral animated map shorts for history, geopolitics, and geography channels in minutes—without wrestling After Effects map plugins or GeoLayers keyframes.',
    quickTitle: 'Crisp borders, routes & labels that never warp',
    quickBody: 'History and geography channels routinely hit millions of views on YouTube Shorts and TikTok—but manually animating map routes takes hours per video, and diffusion AI mangles country shapes and city names. ShortClipr renders animated maps, arrows, and date callouts as crisp vectors directly from your prompt.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">BUILT FOR HISTORY &amp; GEOGRAPHY CHANNELS</p>
          <h2>Animate routes,<br><span>borders &amp; timelines.</span></h2>
        </div>
        <div>
          <p>Turn any historical event, border mystery, or trade route into a scroll-stopping 9:16 or 16:9 map short:</p>
          <ul>
            <li><b>Trade routes &amp; expeditions:</b> Animate Silk Road caravans, maritime voyages, or ancient empire expansions waypoint by waypoint.</li>
            <li><b>Weird borders &amp; geopolitics:</b> Explain enclaves, treaties, and territorial shifts with high-contrast color fills and date callouts.</li>
            <li><b>Ready for mobile feeds:</b> Large, readable labels designed specifically for vertical phone screens.</li>
          </ul>
        </div>
      </section>`,
  },

  'video-quiz-maker': {
    eyebrow: 'SHORTCLIPR / AI QUIZ VIDEO MAKER',
    lead: 'Build comment-magnet visual quiz, trivia, and riddle Shorts with crisp A/B/C options, built-in 3-second countdown pauses, and animated answer reveals—in 3 minutes flat.',
    quickTitle: 'Engineered for comments, rewatches & 90%+ retention',
    quickBody: 'Visual quizzes are one of the highest-engagement formats on YouTube Shorts and TikTok because viewers pause, guess in the comments, and stay through the reveal. ShortClipr automates the visual diagram, countdown beat, voiceover, and animated explanation so you can batch daily quiz Shorts effortlessly.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">THE VIRAL QUIZ FORMULA</p>
          <h2>Pause. Guess.<br><span>Flood the comments.</span></h2>
        </div>
        <div>
          <p>Every ShortClipr quiz short is paced around real short-form retention psychology:</p>
          <ul>
            <li><b>Instant visual riddle (0–3s):</b> Put the diagram and A/B/C choices on screen immediately—no slow intro.</li>
            <li><b>Fair 3-second thinking pause:</b> Gives viewers time to lock in their guess and type it in the comments.</li>
            <li><b>Animated proof reveal:</b> Don't just flash the answer—visually animate *why* it's right so viewers rewatch and share.</li>
          </ul>
        </div>
      </section>`,
  },

  'animated-story-video-maker': {
    eyebrow: 'SHORTCLIPR / ANIMATED STORY STUDIO',
    lead: 'Turn any 3-sentence plot, mystery, or fable into a voiced, captioned 30-to-60 second animated story with consistent scenes, atmospheric lighting, and a twist payoff.',
    quickTitle: 'Complete 3-act animated stories from a single brief',
    quickBody: 'Storytelling channels thrive on pacing, mood, and payoff—not random disconnected B-roll. ShortClipr turns your story idea into a cohesive animated arc with multi-character voices, atmospheric 2.5D/anime/storybook art direction, and synced captions ready to post.',
    bodySections: `
      <section class="intro split">
        <div>
          <p class="eyebrow">HOOK → ESCALATION → TWIST</p>
          <h2>Tell unforgettable<br><span>60-second stories.</span></h2>
        </div>
        <div>
          <p>Build a recognizable animated storytelling channel across mystery, horror, fables, or sci-fi:</p>
          <ul>
            <li><b>Consistent art direction:</b> Pick Watercolor Storybook, Neon Noir, Shadow Theatre, Paper Diorama, or Anime Cinema.</li>
            <li><b>Multi-character narration:</b> Distinct voices for narrator and characters so dialogue feels alive.</li>
            <li><b>Built for rewatch loops:</b> Plant a subtle visual clue in scene 1 that pays off in the final 4 seconds.</li>
          </ul>
        </div>
      </section>`,
  },
};

// ============================================================================
// 2. TOP 8 FLAGSHIP GUIDES — Deep, specific, word-for-word creator playbooks
// ============================================================================
const guideRewrites = {
  'how-to-make-faceless-youtube-shorts': {
    lead: 'The exact 2026 playbook for launching a monetizable faceless YouTube Shorts channel—covering high-RPM niches, the 1.5-second visual hook rule, word-count pacing, and 3-minute AI animation workflows.',
    quickAnswer: 'To make faceless YouTube Shorts that actually get views and pass monetization, pick one recognizable visual format (animated explainers, map history, visual quizzes, or micro-stories), write tight 75–90 word scripts for 30–35 second runtimes, open with a visual change in the first 1.5 seconds, and use code-driven animation instead of recycled stock slideshows.',
    opening: 'Most faceless Shorts channels die at 400 views for one simple reason: they look identical to 10,000 other stock-footage + robotic-TTS channels. Here is how to build a distinctive animated Shorts channel that viewers actually subscribe to.',
    toc: ['Pick a high-RPM animated niche', 'The 75-word script formula', 'YouTube Shorts 9:16 safe zones', 'Produce a Short in 3 minutes', 'Monetization checklist'],
    sections: `
      <section id="niche">
        <h2>1. Pick a High-Retention Animated Niche (Not Recycled Clips)</h2>
        <p>YouTube's monetization review actively demonetizes repetitive, low-effort stock compilations. The faceless formats consistently crossing 100K–5M views in 2026 all share one trait: <strong>the visual itself delivers the curiosity payoff</strong>.</p>
        <ul>
          <li><b>Everyday Engineering &amp; Science Explainers:</b> "Why airplane windows have a tiny hole", "How noise-canceling headphones erase sound." High rewatch rate and advertiser-friendly RPM.</li>
          <li><b>Animated History &amp; Weird Borders:</b> "Why Alaska doesn't belong to Russia", "How the Silk Road actually worked." Clean animated maps outperform talking heads 3:1.</li>
          <li><b>Visual Brain Teasers &amp; Spot-the-Clue Quizzes:</b> "Which cup fills first?" Triggers massive comment debates that push Shorts into the next algorithmic tier.</li>
          <li><b>60-Second Character Comedy &amp; Micro-Fables:</b> Recurring animated characters build real subscriber loyalty rather than one-off views.</li>
        </ul>
      </section>
      <section id="script">
        <h2>2. Use the 75-Word / 30-Second Retention Script Formula</h2>
        <p>Average spoken pace for engaging YouTube Shorts narration is <strong>2.5 words per second</strong>. A 30-second Short should never exceed 80 words. Cut every greeting ("Hey guys!", "In today's video...") and follow this exact timing:</p>
        <ul>
          <li><b>0:00–0:03 (8–10 words · Pattern Interrupt):</b> State the surprising visual question immediately while the key object animates on screen. Example: <em>"Notice this tiny hole in every airplane window? Without it, the glass could shatter."</em></li>
          <li><b>0:03–0:22 (45–55 words · Visual Escalation):</b> Introduce one new visual beat every 4 seconds—a cutaway diagram, pressure arrows, or side-by-side comparison.</li>
          <li><b>0:22–0:30 (15–20 words · Payoff + Seamless Loop):</b> Deliver the one-sentence answer and loop the final phrase back into the opening line so viewers watch 105%+ of the video.</li>
        </ul>
      </section>
      <section id="safe-zones">
        <h2>3. Respect YouTube Shorts 9:16 Mobile Safe Zones</h2>
        <p>Even a brilliant script flops if YouTube's UI covers your captions or diagram labels. Keep all critical text and focal points inside the center <strong>70% safe rectangle</strong>: leave the bottom 22% clear for YouTube's channel name/title overlay and the right 15% clear for the Like, Comment, and Share buttons.</p>
      </section>
      <section id="workflow">
        <h2>4. Produce a Finished Animated Short in 3 Minutes</h2>
        <p>Instead of spending 4 hours keyframing in After Effects or stitching flickering 5-second diffusion clips, paste your 3-sentence brief into <a href="/studio/create?genre=ai_auto&amp;src=guide-faceless-shorts">ShortClipr Studio</a>. Pick your visual style (Flat Vector, Documentary Map, Comic Panels, or AI Auto), choose a Deepgram Flux voice and high-contrast caption preset, set 30s or 45s in 9:16, and download your finished HD MP4.</p>
      </section>
      <section id="monetize">
        <h2>5. YouTube Shorts Monetization Checklist</h2>
        <ul>
          <li><b>100% original visual generation:</b> Never reuse watermarked TikToks or scraped Reddit gameplay loops.</li>
          <li><b>Consistent visual brand:</b> Stick to 1–2 animation styles and 1 signature narrator voice so returning viewers recognize your channel in 1 second.</li>
          <li><b>Batch production cadence:</b> Publish 1 Short per day for 30 days (30 uploads = 15 minutes of total render time on ShortClipr's Creator plan) to give the algorithm clean topic signals.</li>
        </ul>
      </section>`,
  },

  'faceless-video-script-template': {
    lead: 'Copy-paste 30-second and 45-second faceless video script templates with exact timestamps, word counts (75–110 words), visual cues, and loop endings built for YouTube Shorts, TikTok, and Reels.',
    quickAnswer: 'A high-retention faceless video script uses 75–85 words for 30 seconds (2.5 words/sec) split into 4 strict beats: 0–3s Visual Hook (10 words), 3–10s Stakes/Setup (18 words), 10–24s Visual Proof/Mechanism (38 words), and 24–30s Payoff + Loop (14 words).',
    opening: 'Stop staring at a blank Google Doc. Below are 3 copy-and-paste faceless script templates with exact word counts and visual stage directions you can drop straight into ShortClipr.',
    toc: ['Template 1: 30s Science/Curiosity Explainer', 'Template 2: 30s Visual Quiz / Comment Bait', 'Template 3: 45s Animated Story / Mystery', '5 Script Mistakes That Kill Retention'],
    sections: `
      <section id="t1">
        <h2>Template 1: 30-Second Explainer Script (78 Words)</h2>
        <p><strong>Best for:</strong> Science, tech, finance, engineering, and "Why does X happen?" channels.</p>
        <ul>
          <li><b>[0:00–0:03 · Visual: Close-up cutaway of the object]</b> "Ever notice [surprising detail on everyday object]? It isn't a design flaw—it's keeping [high stakes] from failing."</li>
          <li><b>[0:03–0:10 · Visual: Zoom out + labeled arrows]</b> "Most people assume [common myth]. In reality, when [trigger happens], [force/problem] spikes fast."</li>
          <li><b>[0:10–0:24 · Visual: Step-by-step animated mechanism]</b> "Here's what actually happens: Step one, [part A moves]. Step two, [part B balances/redirects it]. That single trick reduces [problem] by [concrete fact]."</li>
          <li><b>[0:24–0:30 · Visual: Clean summary icon + loop back]</b> "So the next time you see [object], you'll know why [punchy 5-word takeaway]."</li>
        </ul>
      </section>
      <section id="t2">
        <h2>Template 2: 30-Second Visual Quiz Script (65 Words)</h2>
        <p><strong>Best for:</strong> High-comment trivia, geometry riddles, and myth-busting Shorts.</p>
        <ul>
          <li><b>[0:00–0:03 · Visual: Full puzzle diagram + A/B/C labels]</b> "90% of people get this wrong in 3 seconds: [clear visual question]?"</li>
          <li><b>[0:03–0:08 · Visual: Animated 3-second countdown bar]</b> "Look closely at [subtle visual clue]. Drop A, B, or C in the comments before the timer hits zero."</li>
          <li><b>[0:08–0:24 · Visual: Animate the winning path step by step]</b> "Time's up—if you guessed [common wrong answer], look right here. Because [visual proof], [correct answer] actually happens first."</li>
          <li><b>[0:24–0:30 · Visual: Score badge]</b> "Did you spot [the clue] before the reveal? Comment your score."</li>
        </ul>
      </section>
      <section id="t3">
        <h2>Template 3: 45-Second Mystery / Story Script (110 Words)</h2>
        <p><strong>Best for:</strong> Weird history, unsolved mysteries, and animated character fables.</p>
        <ul>
          <li><b>[0:00–0:04 · Visual: Eerie opening frame + year label]</b> "In [year], [protagonist] walked into [location] and found something impossible: [weird clue]."</li>
          <li><b>[0:04–0:16 · Visual: Map/scene timeline]</b> "Everything looked normal—[detail 1] and [detail 2] were untouched. Except for one detail nobody could explain: [escalation]."</li>
          <li><b>[0:16–0:36 · Visual: Dramatic reveal sequence]</b> "For years, investigators blamed [red herring]. Then [turning point] uncovered what really happened: [core twist]."</li>
          <li><b>[0:36–0:45 · Visual: Echo of opening frame]</b> "And to this day, [lingering fact or moral]—which is why [loop phrase]."</li>
        </ul>
      </section>
      <section id="mistakes">
        <h2>5 Script Mistakes That Kill Retention Before Second 5</h2>
        <ul>
          <li><b>Opening with "In this video...":</b> Costs you 35–50% of viewers instantly. Start inside the question or conflict.</li>
          <li><b>Writing for the eye instead of the ear:</b> Keep sentences under 14 words so AI voiceover breathes naturally.</li>
          <li><b>Describing what's already on screen:</b> Don't narrate "Here is a blue arrow pointing right." Narrate the <em>meaning</em> while the animation shows the arrow.</li>
          <li><b>Cramming 3 topics into 30 seconds:</b> One Short = one single question, puzzle, or twist.</li>
          <li><b>Forgetting the final-second loop:</b> Avoid saying "Thanks for watching, like and subscribe!"—that tells viewers to swipe away early.</li>
        </ul>
      </section>`,
  },

  'how-to-make-animated-explainer-video': {
    lead: 'Step-by-step guide to creating crisp 30-to-60 second animated explainer videos with readable vector diagrams, tight narration, and zero After Effects keyframing.',
    quickAnswer: 'To make an animated explainer video that people finish watching, narrow your topic to one single mechanism, open with an everyday curiosity hook in 2 seconds, animate the cause-and-effect diagram with readable labels, and keep total narration under 80–120 words for a 30–45s runtime.',
    opening: "The best animated explainers (think Kurzgesagt, Vox, and Cleo Abram condensed into 45 seconds) don't rely on fancy 3D—they rely on visual clarity. Here is how to build one in minutes.",
    toc: ['Pick one mechanism (not a textbook)', 'Choose the right visual metaphor', 'Write narration that pairs with motion', 'Why vector animation beats diffusion AI', 'Render your explainer in ShortClipr'],
    sections: `
      <section id="mechanism">
        <h2>1. Narrow to One Single Mechanism</h2>
        <p>Bad explainer prompt: <em>"Explain quantum physics."</em> Great explainer prompt: <em>"Explain how noise-canceling headphones use an inverted sound wave to create silence."</em> If you can't state the visual mechanism in one sentence, split it into a 3-part series.</p>
      </section>
      <section id="metaphor">
        <h2>2. Match Your Topic to the Right Visual Metaphor</h2>
        <ul>
          <li><b>Processes &amp; engineering:</b> Cutaway cross-section with labeled flow arrows (e.g., jet engine, airplane window, heart valves).</li>
          <li><b>Size, speed &amp; money:</b> Side-by-side scale comparison on the exact same visual baseline (e.g., Earth vs. Jupiter, $1M vs. $1B).</li>
          <li><b>Systems &amp; software:</b> Clean isometric nodes and packet paths (e.g., how DNS or GPS satellites triangulate your location).</li>
        </ul>
      </section>
      <section id="narration">
        <h2>3. Sync Tight Narration With Visual Changes Every 3–4 Seconds</h2>
        <p>Every time your narration introduces a new step ("First...", "Next...", "Because of that..."), the visual on screen should transform. Static slides kill watch time; progressive vector reveals (highlighting one element while dimming the rest) keep viewers locked to the screen.</p>
      </section>
      <section id="vector-vs-diffusion">
        <h2>4. Why Code-Driven Vector Motion Beats Diffusion AI for Explainers</h2>
        <p>If you ask a pixel-diffusion video model to draw a labeled diagram of the Sun, Earth, and Moon, it will warp the orbits and misspell "Earth" as "Eartth". ShortClipr compiles explainer diagrams as programmatic Canvas 2D vectors so every number, arrow, and label renders crystal-clear at 1080p.</p>
      </section>
      <section id="render">
        <h2>5. Generate Your Finished Explainer in 3–4 Minutes</h2>
        <p>Load your topic into the interactive launcher above, choose <strong>Educational</strong> or <strong>AI Auto</strong> in <a href="/studio/create?genre=educational&amp;src=guide-explainer">ShortClipr Studio</a>, select 9:16 (for Shorts/Reels) or 16:9 (for YouTube/decks), and export a ready-to-upload MP4 with voiceover and captions baked in.</p>
      </section>`,
  },

  'how-to-make-a-quiz-video': {
    lead: 'How to make viral visual quiz and trivia Shorts for YouTube, TikTok, and Reels—covering comment-bait hooks, 3-second countdown pacing, A/B/C readability, and animated reveals.',
    quickAnswer: 'High-performing quiz videos put the visual question and A/B/C options on screen in the first 2 seconds, include a real 3-second countdown timer that prompts comments, and end with an animated visual explanation of why the answer is correct.',
    opening: 'Quiz and riddle Shorts routinely beat 100% average view duration because viewers pause to solve the puzzle and jump into the comments to argue their answer. Here is the exact structure that works.',
    toc: ['Why visual quizzes outperform text trivia', 'The 3-second countdown retention trick', 'Designing phone-readable A/B/C layouts', '3 viral quiz formats you can batch today'],
    sections: `
      <section id="visual-vs-text">
        <h2>1. Why Visual Quizzes Outperform Text-Only Trivia</h2>
        <p>Anyone can type "What is the capital of Australia?" over a stock background—and viewers swipe past it immediately. <strong>Visual puzzles</strong> (connected water pipes, shadow geometry, gear rotations, spot-the-flaw diagrams) hook the eye in 0.5 seconds even when the viewer's phone is on mute.</p>
      </section>
      <section id="countdown">
        <h2>2. Nail the 3-Second Countdown Pause</h2>
        <p>Too short (1 second) and viewers feel cheated. Too long (7+ seconds) and they swipe away. A crisp <strong>3-second animated countdown bar</strong> with a subtle audio tick gives viewers just enough time to lock in their guess—and drives a surge of "I got it!" / "Wait, B is blocked!" comments.</p>
      </section>
      <section id="layout">
        <h2>3. Keep A, B, and C Massive and High-Contrast</h2>
        <p>Design for a 6-inch phone screen held at arm's length: use high-contrast pill badges for A, B, and C, keep answer labels to 1–3 words max, and never place options in the bottom 22% where YouTube Shorts and TikTok overlay titles and captions.</p>
      </section>
      <section id="formats">
        <h2>4. Three Viral Quiz Formats to Batch in ShortClipr</h2>
        <ul>
          <li><b>Physics &amp; Logic Diagrams:</b> "Which cup fills first?", "Which way does Gear 4 spin?"</li>
          <li><b>True vs. Myth Challenges:</b> "Do goldfish really have a 3-second memory?"</li>
          <li><b>Geography &amp; Map Challenges:</b> "Which of these 3 countries has the longest coastline?"</li>
        </ul>
      </section>`,
  },

  'how-to-make-history-shorts': {
    lead: 'Create viral 30-to-60 second animated history Shorts with moving maps, clear date callouts, and tight 3-act narrative pacing—without After Effects or archival footage headaches.',
    quickAnswer: 'To make high-retention history Shorts, focus on one turning point or weird map anomaly (not an entire war), open with the year and a surprising visual fact in second 1, animate the route or border shift with crisp labels, and close on how it still affects the world today.',
    opening: 'History Shorts are one of the highest-RPM faceless niches on YouTube because they attract curious, older audiences. The secret is zooming into ONE vivid moment and animating the map or timeline.',
    toc: ['Pick one turning point (never a whole century)', 'The 3-beat history Short structure', 'Map & timeline visual rules', '3 proven history Short angles'],
    sections: `
      <section id="turning-point">
        <h2>1. Zoom Into One Turning Point, Not an Entire Era</h2>
        <p>Trying to explain "World War I" in 45 seconds turns into a rushed Wikipedia summary. Instead, zoom into one unforgettable moment: <em>"How one wrong turn in Sarajevo sparked WWI"</em> or <em>"Why Russia sold Alaska for 2 cents an acre."</em></p>
      </section>
      <section id="structure">
        <h2>2. Follow the 3-Beat History Narrative</h2>
        <ul>
          <li><b>Beat 1 · The Shocking Stat or Year (0–4s):</b> "In 1867, Russia sold a territory twice the size of Texas for $7.2 million—and regretted it almost immediately."</li>
          <li><b>Beat 2 · The Animated Map / Cause (4–28s):</b> Show the territory highlight, trade lines, or strategic squeeze that forced the decision.</li>
          <li><b>Beat 3 · The Modern Echo (28–40s):</b> Reveal what happened next (gold rush, oil, geopolitical value) so the viewer walks away with a story worth retelling.</li>
        </ul>
      </section>
      <section id="map-rules">
        <h2>3. Keep Dates, Borders, and Arrows Razor-Sharp</h2>
        <p>History viewers are sharp—if an AI video tool misspells "Constantinople" or melts Europe's coastline, they call it out in the comments. ShortClipr renders documentary maps, routes, and year badges as crisp vectors so every label stays legible on mobile.</p>
      </section>
      <section id="angles">
        <h2>4. Three Repeatable History Series Ideas</h2>
        <ul>
          <li><b>"Why This Border Exists":</b> Enclaves, straight-line treaties, and river shifts.</li>
          <li><b>"60-Second Battle Tactics":</b> Clean overhead animated arrows showing how an underdog won (Cannae, Agincourt, Salamis).</li>
          <li><b>"Accidental Inventions":</b> Penicillin, microwave ovens, and Roman self-healing concrete.</li>
        </ul>
      </section>`,
  },

  'how-to-make-animated-tiktok-videos': {
    lead: 'How to make scroll-stopping animated TikTok videos in 2026: 1.5-second visual hooks, TikTok 9:16 UI safe zones, bold word-level captions, and 3-minute AI production.',
    quickAnswer: 'Animated TikTok videos win the For You feed when they open with immediate motion at 0.0 seconds, keep captions and focal graphics inside TikTok’s center safe zone, change visuals every 2–3 seconds, and end with a seamless loop or comment-triggering question.',
    opening: 'TikTok is ruthless: if frame 1 looks static or generic, 60% of viewers swipe before your first sentence finishes. Here is how to engineer animated TikToks built for the For You Page.',
    toc: ['Beat the 1.5-second swipe test', 'TikTok 9:16 UI safe zone guide', 'Caption styles that work on mute', 'Loop endings that boost completion rate'],
    sections: `
      <section id="hook">
        <h2>1. Beat the 1.5-Second TikTok Swipe Test</h2>
        <p>Start with an object already moving, a bold contrast on screen, or an unmistakable question in the first 6 words. Never fade in from black, and never waste 2 seconds on a logo bumper.</p>
      </section>
      <section id="safe-zone">
        <h2>2. Design Around TikTok's Heavy UI Overlays</h2>
        <p>TikTok covers the right 18% of your screen (profile, heart, comment, bookmark, share) and the bottom 25% (caption, sound ticker, search bar). Keep your animated subject and bold captions centered in the upper-middle third so nothing gets clipped.</p>
      </section>
      <section id="captions">
        <h2>3. Use High-Contrast Synced Captions for Sound-Off Scrollers</h2>
        <p>Over 40% of TikTok sessions start muted or in noisy places. ShortClipr bakes in word-highlighted captions (like Hormozi Gold and clean editorial styles) automatically timed to your studio voiceover so your video hooks silent viewers too.</p>
      </section>
      <section id="loop">
        <h2>4. Engineer a Seamless Rewatch Loop</h2>
        <p>Write your last sentence so it grammatically flows right back into your first sentence—e.g., Ending: <em>"...and that is the crazy reason..."</em> → Opening: <em>"...why every airplane window has a tiny hole."</em> When viewers watch 1.2× of your TikTok, distribution spikes.</p>
      </section>`,
  },

  'short-video-storytelling': {
    lead: 'Master 30-to-60 second storytelling for Shorts, TikTok, and Reels: the 4-beat micro-story spine, mid-action openings, visual clues, and twist endings that earn replays.',
    quickAnswer: 'Great under-60-second storytelling uses a 4-beat spine: Mid-Action Hook (0–5s), Clear Obstacle (5–18s), Turning Choice (18–35s), and Visual Payoff/Twist (35–45s)—with one single character and one unmistakable visual change.',
    opening: 'Most 60-second stories fail because creators try to cram a 20-minute movie plot into one minute. Cut the backstory, drop viewers into the middle of the problem, and let visual contrast do the talking.',
    toc: ['The 4-beat 45-second story spine', 'Start at the moment of conflict', 'Plant one visual clue for rewatches', 'Turn your story idea into an animated short'],
    sections: `
      <section id="spine">
        <h2>1. The 4-Beat Micro-Story Spine</h2>
        <ul>
          <li><b>0–5s (Mid-Action Hook):</b> Show the character already facing the problem—no biography or setup.</li>
          <li><b>5–18s (Escalating Obstacle):</b> Their first attempt fails and raises the stakes visually.</li>
          <li><b>18–35s (The Choice):</b> They notice one overlooked detail and try a clever, unexpected move.</li>
          <li><b>35–45s (Payoff / Twist):</b> Show the unmistakable visual change in the final 5 seconds.</li>
        </ul>
      </section>
      <section id="conflict">
        <h2>2. Start Late, Leave Early</h2>
        <p>Cut the first two sentences of almost every draft you write. Instead of <em>"Once upon a time there was a little paper boat who lived on a shelf,"</em> open with <em>"The paper boat had 10 seconds before the storm hit the gutter."</em></p>
      </section>
      <section id="clue">
        <h2>3. Plant One Visual Clue for Rewatch Value</h2>
        <p>In mystery or comedy shorts, put a tiny hint in frame 1 that only makes sense at second 35. Viewers immediately rewatch to verify they saw it—pushing your retention graph past 100%.</p>
      </section>
      <section id="animate">
        <h2>4. Bring Your Story to Life Without Drawing</h2>
        <p>Paste your 4-beat premise into <a href="/studio/create?genre=anime_more&amp;src=guide-storytelling">ShortClipr Studio</a>, pick Anime Cinema, Comic Panels, or Paper Cutout, and generate a fully voiced, captioned animated short in minutes.</p>
      </section>`,
  },

  'how-to-write-an-animation-brief': {
    lead: 'How to write a 3-sentence AI animation brief that produces sharp, accurate animated shorts on the first render—with exact prompt anatomy and before/after examples.',
    quickAnswer: 'A winning AI animation brief specifies 4 concrete inputs in 2–4 sentences: (1) the exact topic or hook, (2) what must visually move or transform on screen, (3) the target tone/style, and (4) the exact ending takeaway or twist.',
    opening: 'The difference between a generic AI video and a crisp, viral-ready animated short comes down to one thing: replacing vague adjectives ("make it cool and engaging") with observable visual verbs.',
    toc: ['The 4-part animation brief formula', 'Weak prompt vs. strong brief (before & after)', 'Visual verbs that trigger better motion', 'Test your brief right now'],
    sections: `
      <section id="formula">
        <h2>1. The 4-Part Animation Brief Formula</h2>
        <ol>
          <li><b>Hook / Subject:</b> State the exact question, event, or character conflict.</li>
          <li><b>Visible Action:</b> Name what moves, zooms, splits, or transforms on screen.</li>
          <li><b>Tone &amp; Audience:</b> Crisp documentary, playful comic banter, eerie mystery, or clear classroom explainer.</li>
          <li><b>Ending Payoff:</b> State the exact reveal, punchline, or one-sentence rule that closes the video.</li>
        </ol>
      </section>
      <section id="before-after">
        <h2>2. Weak Prompt vs. High-Converting Brief</h2>
        <p><b>Weak prompt:</b> <em>"Make a cool video about GPS satellites."</em> (Too broad—forces the AI to guess your angle and pacing.)</p>
        <p><b>Strong brief:</b> <em>"Explain how GPS satellites use Einstein's relativity so your phone map never drifts by kilometers. Open on a phone pin drifting off a city road, zoom up to orbiting satellites showing their clocks ticking 38 microseconds faster per day, and end with how relativity correction locks your location within meters."</em></p>
      </section>
      <section id="verbs">
        <h2>3. Swap Vague Adjectives for Visual Verbs</h2>
        <p>Replace words like <em>"interesting", "epic", "amazing"</em> with concrete visual verbs: <strong>zoom into, split side-by-side, trace the route from X to Y, highlight in red, count down from 3, reveal the cutaway</strong>.</p>
      </section>
      <section id="test">
        <h2>4. Test Your Brief in ShortClipr Studio</h2>
        <p>Drop your 3-sentence brief into the interactive storyboard previewer above to see the 3-scene breakdown instantly, then render your finished HD MP4 in <a href="/studio/create?src=guide-brief">ShortClipr Studio</a>.</p>
      </section>`,
  },
};

let moneyCount = 0;
for (const [slug, data] of Object.entries(moneyPageRewrites)) {
  const file = join(publicDir, slug, 'index.html');
  let html = await readFile(file, 'utf8');

  // Update hero eyebrow and lead
  html = html.replace(
    /(<section class="hero"><div><p class="eyebrow">)[\s\S]*?(<\/p>)/,
    `$1${data.eyebrow}$2`
  );
  html = html.replace(
    /(<section class="hero">[\s\S]*?<\/h1><p class="lead">)[\s\S]*?(<\/p>)/,
    `$1${data.lead}$2`
  );

  // Update Quick Answer box
  html = html.replace(
    /(<section class="answer-box"[\s\S]*?<h2[^>]*>)[\s\S]*?(<\/h2><p>)[\s\S]*?(<\/p><\/section>)/,
    `$1${data.quickTitle}$2${data.quickBody}$3`
  );

  // Replace the middle body sections between </section> (after answer-box) and the first CRO / related / FAQ section
  const midRegex = /(<\/section>)(\s*<section class="intro split"[\s\S]*?)(<section class="(?:related|sc-playbook-section|sc-cro-compare|answer-faq|article-cta)")/;
  if (midRegex.test(html)) {
    html = html.replace(midRegex, `$1${data.bodySections.replace(/\n\s+/g, '')}$3`);
  }

  await writeFile(file, html, 'utf8');
  moneyCount += 1;
}

let guideCount = 0;
for (const [slug, data] of Object.entries(guideRewrites)) {
  const file = join(publicDir, 'guides', slug, 'index.html');
  let html = await readFile(file, 'utf8');

  // Update hero lead
  html = html.replace(
    /(<p class="lead">)[\s\S]*?(<\/p>)/,
    `$1${data.lead}$2`
  );

  // Update sidebar TOC
  const tocHtml = `<span>IN THIS GUIDE</span>${data.toc.map((t) => `<p>${t}</p>`).join('')}<a href="/guides/">← All guides</a>`;
  html = html.replace(/<aside>[\s\S]*?<\/aside>/, `<aside>${tocHtml}</aside>`);

  // Update Quick Answer paragraph
  html = html.replace(
    /(<section class="article-answer">[\s\S]*?<\/h2><p>)[\s\S]*?(<\/p><\/section>)/,
    `$1${data.quickAnswer}$2`
  );

  // Update opening + all body sections before playbook / cta
  const bodyRegex = /(<p class="article-opening">)[\s\S]*?(<section class="sc-playbook-section">|<div class="article-cta">|<section class="article-cta">)/;
  if (bodyRegex.test(html)) {
    html = html.replace(
      bodyRegex,
      `$1${data.opening}</p>${data.sections.replace(/\n\s+/g, '')}$2`
    );
  }

  await writeFile(file, html, 'utf8');
  guideCount += 1;
}

console.log(`Deeply rewrote content on ${moneyCount} core money pages and ${guideCount} flagship creator guides.`);
