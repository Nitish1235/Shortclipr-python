"""Batch 2 of informational video guides. Run: python scripts/build-guides-batch2.py
Generates static guide pages, then updates the guides hub, sitemap and llms.txt (idempotent)."""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "public"
DOMAIN = "https://shortclipr.com"
TODAY = "2026-12-02"
DISPLAY = "December 2, 2026"

# Existing pages that new guides can link to: href -> (title, blurb)
EXISTING = {
    "/faceless-video-maker/": ("Faceless video maker", "Create camera-free animated videos from a written brief."),
    "/text-to-animation/": ("Text to animation", "Turn a written prompt into an animated short."),
    "/animated-explainer-video-maker/": ("Animated explainer video maker", "Explain one idea visually in under a minute."),
    "/educational-video-maker/": ("Educational video maker", "Teach one concept with visuals and narration."),
    "/video-quiz-maker/": ("Animated quiz video maker", "Question, pause, reveal and explanation in one short."),
    "/animated-story-video-maker/": ("Animated story video maker", "Compact animated narratives with a clear change."),
    "/ai-short-video-generator/": ("AI short video generator", "Original 15 to 60 second animated shorts."),
    "/animated-reels-maker/": ("Animated Reels maker", "Vertical animated videos for Instagram Reels."),
    "/animated-tiktok-video-maker/": ("Animated TikTok video maker", "Vertical animated TikToks built around one payoff."),
    "/faceless-youtube-shorts/": ("Faceless YouTube Shorts maker", "Camera-free Shorts with a repeatable format."),
    "/guides/how-to-write-an-animation-brief/": ("How to write an animation brief", "Give an animation enough direction to work."),
    "/guides/faceless-video-script-template/": ("Faceless video script template", "Hook, visual proof, payoff and takeaway."),
    "/guides/video-aspect-ratio-guide/": ("Video aspect ratio guide", "Choose vertical, square or widescreen."),
    "/guides/short-video-storytelling/": ("Short video storytelling", "A simple story spine for under a minute."),
    "/guides/best-faceless-video-generators/": ("Best faceless video generators", "Compare faceless video workflows."),
    "/guides/50-faceless-youtube-channel-ideas/": ("50 faceless YouTube channel ideas", "Channel concepts by niche."),
    "/guides/faceless-tiktok-video-ideas/": ("Faceless TikTok video ideas", "Five repeatable formats that do not require filming yourself."),
    "/guides/how-to-make-history-shorts/": ("How to make history shorts", "Turn one historical moment into a focused, accurate story."),
    "/guides/visual-comparison-video-guide/": ("Visual comparison video guide", "Put both sides on the same basis."),
    "/guides/ai-animation-vs-traditional-animation/": ("AI animation vs traditional animation", "How to choose the right animation workflow."),
    "/guides/how-to-make-animated-map-videos/": ("How to make animated map videos", "Waypoints, framing and fact-checking for map shorts."),
    "/guides/keep-same-character-across-scenes/": ("Keep the same character across scenes", "Prevent character drift in multi-scene animations."),
    "/guides/how-to-create-animated-stories-with-ai/": ("How to create animated stories with AI", "Goal, obstacle, choice and payoff."),
    "/guides/how-to-make-cartoon-shorts-with-ai/": ("How to make cartoon shorts with AI", "Character anchors, three-beat plots and pacing."),
    "/guides/how-to-make-animated-explainer-video/": ("How to make an animated explainer video", "Turn one difficult question into a clear visual lesson."),
    "/animated-map-video-maker/": ("Animated map video maker", "Routes, history and geography as animated shorts."),
    "/ai-animated-video-generator/": ("AI animated video generator", "Complete narrated animated shorts from one prompt."),
}

G = []  # guide configs


def g(slug, h1, desc, qa, secs, fit, faqs, rel):
    topic = re.sub(r"^(How to |How long should a |How )", "", h1).split(":")[0].split(" (")[0].rstrip("?").lower()
    G.append(dict(slug=slug, h1=h1, desc=desc, qa=qa, secs=secs, fit=fit, faqs=faqs, rel=rel,
                  cta_h=f"Short on time for {topic}?"[:70].upper(),
                  cta_p=f"If your idea suits a 15 to 60 second animated short, describe the audience, the visible action and the ending in a brief, then review the finished video. The free plan includes one 15-second short each month."))


# ---------------------------------------------------------------- guides
g("how-to-make-a-youtube-video-for-beginners",
  "How to Make a YouTube Video as a Beginner: A 7-Step Workflow",
  "A plain beginner workflow for planning, recording, editing and publishing your first YouTube video without expensive gear.",
  "Pick one viewer question, outline three points, record clean audio, capture simple visuals, cut for clarity, write a specific title and thumbnail, then publish and read your retention graph. Audio quality and a clear promise matter more than camera quality.",
  [("Start with one viewer question", "Beginners often plan a topic; viewers click on a question or promise. Write the exact question your video answers, then check that a stranger could understand the title without context.", ["Good: How do noise-cancelling headphones work?", "Weak: Headphones video"]),
   ("Capture audio before visuals", "Viewers forgive modest footage but leave when audio is hard to hear. Record in a small, soft room, keep the microphone close, and do a ten-second test before every session.", []),
   ("Edit for clarity, not effects", "Cut pauses, repeated phrases and tangents. Add a visual change whenever the point changes, such as a diagram, on-screen text or a new angle. Keep effects simple and consistent.", []),
   ("Title, thumbnail and review", "Write a title that states the benefit, design a thumbnail with one readable idea, and after publishing study where viewers drop off. Use that to improve the next video's opening.", [])],
  "ShortClipr creates animated shorts of 15 to 60 seconds, so it suits YouTube Shorts and short animated explainers rather than long on-camera videos.",
  [("Do I need an expensive camera for YouTube?", "No. A modern phone with steady framing and good audio is enough to start."),
   ("How long should a beginner video be?", "Long enough to answer the question clearly. Many beginners do well with 5 to 10 minutes or a focused Short."),
   ("How often should a new channel upload?", "Choose a pace you can sustain. Consistency of quality beats occasional bursts.")],
  ["/guides/how-to-write-a-video-script/", "/guides/how-to-write-a-hook-for-short-videos/", "/faceless-youtube-shorts/"])

g("how-to-make-a-talking-head-video",
  "How to Make a Talking Head Video That Holds Attention",
  "Framing, lighting, audio, scripting and editing choices that make on-camera talking head videos easier to watch.",
  "Frame at eye level, light your face from the front or side with a soft source, record clean audio, script the opening, and cut every pause. Add a visual change every few seconds so the video does not feel static.",
  [("Frame and light the shot", "Place the camera at eye level and leave a little headroom. Face a window or soft lamp so shadows are gentle, and keep the background simple but not empty.", []),
   ("Script the opening", "Write the first sentence word for word. State the promise, then explain how you will deliver it. Improvise the middle if you must, never the start.", []),
   ("Edit with intent", "Remove filler and dead air, then add punch-ins, captions or inserts to refresh the frame.", ["Change the frame when the point changes", "Use captions for key words", "Cut anything that repeats the previous line"]),
   ("Practice delivery", "Speak slightly slower than conversation, look at the lens, and re-record a flat line rather than fixing it with effects.", [])],
  "ShortClipr is built for faceless animated shorts, not on-camera footage. If you prefer not to appear on camera, it is an alternative approach.",
  [("How do I stop looking nervous on camera?", "Rehearse the opening, keep takes short, and look at the lens as if speaking to one person."),
   ("Is a teleprompter necessary?", "Not required. Bullet notes below the lens or a short script can work for most creators."),
   ("What is the best background?", "A tidy, softly lit space with some depth, kept consistent between videos.")],
  ["/guides/how-to-write-a-video-script/", "/guides/how-to-add-captions-to-videos/", "/faceless-video-maker/"])

g("how-to-turn-podcast-episodes-into-video-clips",
  "How to Turn Podcast Episodes Into Short Video Clips",
  "A practical process for finding clip-worthy moments in a podcast, framing them for vertical video and adding captions.",
  "Listen for a self-contained moment with a clear point, trim it to 30 to 60 seconds, reframe it vertically, add accurate captions and a headline, and end with a clear call to listen to the full episode.",
  [("Find a self-contained moment", "A good clip makes sense without the rest of the episode. Look for a strong opinion, a surprising fact, a story with a payoff or a clear piece of advice.", []),
   ("Trim and reframe", "Start on the strongest sentence, remove throat-clearing, and crop for 9:16 so faces or waveforms sit in the safe area away from platform buttons.", []),
   ("Add captions and a headline", "Many viewers watch muted. Add accurate captions, a short on-screen headline and a consistent branded frame.", []),
   ("Close with a next step", "End with the episode title or a short prompt to listen, not a long pitch.", [])],
  "ShortClipr does not clip podcasts or long videos. It creates original animated shorts from a written brief, which can complement a podcast with visual explainers of its topics.",
  [("How long should a podcast clip be?", "Most clips work between 30 and 60 seconds, but let the idea decide the length."),
   ("Should I use audiograms or video?", "Video of speakers usually feels more personal; audiograms are a fallback when no video exists."),
   ("How many clips per episode?", "Two to four strong clips are better than many weak ones.")],
  ["/guides/how-to-add-captions-to-videos/", "/guides/how-to-write-a-hook-for-short-videos/", "/guides/video-aspect-ratio-guide/"])

g("how-to-make-a-product-demo-video",
  "How to Make a Product Demo Video That Shows Value Fast",
  "Structure a product demo around one problem, one workflow and one clear next step, with tips on recording and pacing.",
  "Open with the problem, show the shortest path to the result, narrate what the viewer sees, remove detours, and finish with one clear next step. A good demo shows an outcome in the first 20 seconds.",
  [("Lead with the problem", "Name who the product is for and what is painful today. One sentence is enough before showing the product.", []),
   ("Show one workflow end to end", "Choose the single path that proves value. Record it at a readable zoom level and cut loading time and mistakes.", []),
   ("Narrate benefits, not buttons", "Say what is happening and why it helps rather than reading menu names.", []),
   ("End with one action", "Tell the viewer exactly what to do next, such as start a trial or book a walkthrough.", [])],
  "ShortClipr does not record software screens. It can create a short animated explainer of the problem your product solves.",
  [("How long should a demo video be?", "Aim for one to three minutes for a first look. Longer walkthroughs can live in separate help videos."),
   ("Should I show every feature?", "No. Show the one workflow that proves value and link to deeper tutorials."),
   ("Do I need a voiceover?", "A clear voiceover or captions usually helps, since silent screen recordings are harder to follow.")],
  ["/guides/how-to-make-a-tutorial-video/", "/guides/how-to-write-a-video-script/", "/animated-explainer-video-maker/"])

g("how-to-make-a-tutorial-video",
  "How to Make a Tutorial Video People Can Follow Step by Step",
  "Plan, record and edit how-to tutorials with clear steps, readable screens and helpful chapters.",
  "State the end result first, list the steps, perform each step slowly on a clean screen, add on-screen labels and chapters, and finish by showing the finished result again. Test the steps yourself before recording.",
  [("Show the finished result first", "Viewers stay when they know what they will end up with. Show it in the first seconds, then list the steps.", []),
   ("Break the process into numbered steps", "Three to seven steps is easiest to follow. Say the step number and name on screen as each begins.", []),
   ("Record clean and readable", "Hide unrelated notifications, enlarge the interface, and move the cursor deliberately.", []),
   ("Add chapters and a recap", "Chapters help viewers return to a step, and a short recap reinforces the process.", [])],
  "ShortClipr is better for short animated explanations of a concept than for software tutorials with screen recordings.",
  [("How long should a tutorial be?", "As long as the steps need. Cut anything that does not help the viewer complete the task."),
   ("Should I script a tutorial?", "A light script or checklist prevents skipped steps and rambling."),
   ("Do chapters help?", "Yes. They make long tutorials easier to navigate and improve the viewing experience.")],
  ["/guides/how-to-make-a-product-demo-video/", "/guides/how-to-write-a-video-script/", "/educational-video-maker/"])

g("how-to-make-instagram-reels-from-scratch",
  "How to Make Instagram Reels From Scratch (Without Overthinking It)",
  "A simple Reels workflow covering idea selection, hooks, vertical framing, captions, audio and posting.",
  "Pick one idea, write the first line, shoot or create vertically, keep important content in the safe area, add captions, choose appropriate audio, and review the Reel before posting. One idea per Reel keeps it clear.",
  [("Choose one idea per Reel", "A Reel works when it delivers one tip, one change or one small story. If you need a second idea, make a second Reel.", []),
   ("Open with the hook", "Show or say the payoff early. Viewers decide quickly whether to keep watching.", []),
   ("Frame for 9:16", "Keep faces, text and key objects away from the top and bottom edges where interface elements appear.", []),
   ("Captions, audio and caption text", "Add captions for muted viewing, use audio you have the right to use, and write a short caption that adds context.", [])],
  "ShortClipr can create original animated vertical videos that you download and upload as Reels yourself.",
  [("What size is an Instagram Reel?", "The standard frame is 9:16 vertical, such as 1080 by 1920 pixels."),
   ("How long should a Reel be?", "Choose the shortest length that delivers the idea; many effective Reels are well under a minute."),
   ("Do I need to be on camera?", "No. Animated, screen-based and object-led Reels are common.")],
  ["/animated-reels-maker/", "/guides/how-to-write-a-hook-for-short-videos/", "/guides/video-aspect-ratio-guide/"])

g("how-to-make-tiktok-videos-without-showing-your-face",
  "How to Make TikTok Videos Without Showing Your Face",
  "Formats, hooks and production tips for TikTok creators who prefer to stay off camera.",
  "Choose a format that carries the idea without a presenter: voiceover over visuals, animation, text-led explainers, object demonstrations or quizzes. Write a strong first line, keep text readable, and repeat a format viewers recognise.",
  [("Pick a faceless format", "Popular options include voiceover over visuals, text-on-screen explainers, hand-only demonstrations, animated stories and quiz formats.", []),
   ("Write the first line carefully", "Without a face to hold attention, the opening line and first visual carry everything. State the question or surprise immediately.", []),
   ("Make text readable", "Use large, high-contrast text inside the safe area and avoid long paragraphs.", []),
   ("Repeat a recognisable format", "A consistent structure helps viewers know what they will get and makes production faster.", [])],
  "ShortClipr is built for exactly this kind of faceless animated short, which you download and publish yourself.",
  [("Can faceless TikTok accounts grow?", "Yes, many do, but growth depends on idea quality, retention and consistency, and nothing can be guaranteed."),
   ("Do I need a voiceover?", "Not always. Text-led videos with music can work, but voiceover can add clarity."),
   ("What should I avoid?", "Avoid reusing other people's content without permission and avoid misleading claims.")],
  ["/animated-tiktok-video-maker/", "/guides/faceless-tiktok-video-ideas/", "/faceless-video-maker/"])

g("how-to-make-a-slideshow-video-with-voiceover",
  "How to Make a Slideshow Video With Voiceover That Does Not Feel Boring",
  "Turn slides into a watchable video with tighter scripts, visual variety and a better voiceover.",
  "Write one idea per slide, keep text minimal, record the voiceover from a script, time each slide to the narration, and add movement or visual changes so the screen never sits still for long.",
  [("One idea per slide", "Dense slides force viewers to read instead of listen. Put the main point in a few words and let narration carry detail.", []),
   ("Script, then record", "Write the narration first and read it aloud. Record in a quiet room and re-record unclear lines.", []),
   ("Time slides to the voice", "Change slides when the idea changes, usually every 5 to 12 seconds, so the pace feels intentional.", []),
   ("Add motion and variety", "Alternate layouts, zoom into details, highlight key words and use simple transitions.", [])],
  "ShortClipr generates animated scenes and narration from a brief, which can replace a static slideshow for short explainers.",
  [("What is the best tool for slideshow videos?", "Any editor that lets you align slides to audio works; choose the one you can use quickly."),
   ("How many words per slide?", "As few as possible. Treat slides as visual anchors, not documents."),
   ("Should I add music?", "Quiet background music can help if it never competes with the voice.")],
  ["/guides/how-to-write-a-video-script/", "/guides/how-to-choose-a-voiceover-for-your-video/", "/animated-explainer-video-maker/"])

g("how-to-make-a-whiteboard-animation-video",
  "How to Make a Whiteboard Animation Video",
  "Plan a whiteboard-style explainer with a tight script, simple drawings and clear pacing.",
  "Write a short script, break it into drawable ideas, sketch simple icons rather than detailed art, reveal drawings in sync with narration, and end with a clear takeaway. The style works best for processes and concepts.",
  [("Script for drawing", "Choose a concept that can be shown as a sequence, comparison or process. Write each sentence so it suggests a simple image.", []),
   ("Design simple visuals", "Use icons, arrows and short labels. Consistent line weight and a limited colour palette look professional.", []),
   ("Sync reveals to narration", "Draw or reveal an element just before it is mentioned, so viewers' eyes follow the voice.", []),
   ("Finish with a recap", "Show the final diagram and state the takeaway in one sentence.", [])],
  "ShortClipr produces illustrated animated explainers from a written brief, a different style from hand-drawn whiteboard animation.",
  [("Is whiteboard animation still effective?", "It can be, especially for processes, because the drawing guides attention."),
   ("How long should a whiteboard video be?", "One to two minutes is common for a single concept."),
   ("Do I need to draw well?", "No. Clear simple shapes matter more than artistic skill.")],
  ["/guides/how-to-make-animated-explainer-video/", "/guides/visual-comparison-video-guide/", "/animated-explainer-video-maker/"])

g("how-to-make-a-motion-graphics-video",
  "How to Make a Motion Graphics Video: Planning to Export",
  "A beginner-friendly overview of motion graphics: storyboarding, design systems, keyframes, easing and exporting.",
  "Plan the message, storyboard key frames, set a small design system of colours and fonts, animate with keyframes and easing, add sound, and export at the right resolution. Simple, consistent motion looks better than busy effects.",
  [("Storyboard the message", "Sketch key frames showing what appears, moves and disappears. Decide the order of information before opening software.", []),
   ("Create a small design system", "Choose two or three colours, one or two fonts and a consistent style for shapes and icons.", []),
   ("Animate with easing", "Keyframes set positions; easing makes movement feel natural. Avoid linear motion for most elements.", []),
   ("Add sound and export", "Light sound effects and music improve polish. Export at the resolution and frame rate your platform expects.", [])],
  "ShortClipr is not a motion graphics editor. It generates animated shorts from a brief when you want a finished result without manual keyframing.",
  [("What software is used for motion graphics?", "Common tools include desktop animation and browser-based design tools; choose by budget and learning curve."),
   ("How long does a motion graphics video take?", "Even short pieces can take hours, because planning and revisions take time."),
   ("What makes motion graphics look cheap?", "Inconsistent styles, overused effects and unreadable text.")],
  ["/guides/how-to-make-a-whiteboard-animation-video/", "/guides/ai-animation-vs-traditional-animation/", "/text-to-animation/"])

g("how-to-make-a-lyric-video",
  "How to Make a Lyric Video for a Song You Have the Rights To",
  "Plan timing, typography and visuals for a lyric video, and check you have the right to use the music.",
  "Confirm you own or have licensed the music, transcribe lyrics accurately, time each line to the audio, choose readable typography and a visual theme, and export at your platform's recommended settings.",
  [("Check the rights first", "Only publish music you created or have permission to use. Rights issues can mute or remove videos.", []),
   ("Transcribe and time the lyrics", "Write lyrics line by line, then mark when each line begins. Accuracy matters because viewers notice errors.", []),
   ("Choose type and visuals", "Pick a font that stays readable on any background and keep the visual theme consistent with the song's mood.", []),
   ("Export and publish", "Use the platform's recommended aspect ratio and add proper credits in the description.", [])],
  "ShortClipr does not create music videos or work with copyrighted songs, so this guide is general production advice.",
  [("Can I make a lyric video for any song?", "Only with permission or a suitable licence from the rights holders."),
   ("What font works best?", "A clean, high-contrast font with generous spacing is usually easiest to read."),
   ("Do lyric videos need animation?", "No, but subtle motion in time with the beat keeps attention.")],
  ["/guides/how-to-make-a-motion-graphics-video/", "/guides/how-to-add-captions-to-videos/", "/guides/video-aspect-ratio-guide/"])

g("how-to-make-a-travel-video",
  "How to Make a Travel Video That Tells a Story",
  "Shoot, sequence and edit travel footage into a story rather than a random collection of clips.",
  "Decide the story, shoot establishing shots, details and people, capture clean audio, then edit to a simple arc of arrival, discovery and a closing moment. Music and pacing should follow the emotional shape.",
  [("Decide the story", "A travel video needs a thread such as a food journey, a hidden place or one perfect day. Without it, clips feel random.", []),
   ("Shoot variety", "Capture wide establishing shots, close-up details, movement and a few moments with people. Hold each shot for several seconds.", []),
   ("Edit for rhythm", "Cut on action, vary shot size and let strong moments breathe. Keep transitions simple.", []),
   ("Sound and narration", "Ambient audio gives a sense of place; short narration or text can add context.", [])],
  "ShortClipr does not edit your footage. It can animate maps and routes to complement a travel story.",
  [("How long should a travel video be?", "Choose the length the story needs; shorter edits are easier to finish and watch."),
   ("Do I need a drone?", "No. Interesting angles and good light matter more than gear."),
   ("Should I use voiceover?", "It can help explain context but is optional.")],
  ["/animated-map-video-maker/", "/guides/how-to-make-animated-map-videos/", "/guides/how-to-make-a-vlog/"])

g("how-to-make-a-vlog",
  "How to Make a Vlog: Planning, Filming and Editing",
  "Everyday-friendly vlog tips for choosing a theme, filming moments, and editing a clear narrative.",
  "Pick a theme for the day, film short clips of moments and your reactions, record a few spoken thoughts, and edit to a simple beginning, middle and end. Cut anything that does not move the story forward.",
  [("Choose a theme", "A theme such as a first week at a new job or a weekend project gives the vlog shape.", []),
   ("Film in short bursts", "Capture establishing shots, actions and a few spoken reflections. More short clips make editing easier.", []),
   ("Edit to a story", "Open with a hook, build through the day, and close with a reflection or reveal.", []),
   ("Respect privacy", "Ask permission before filming people and avoid showing private information.", [])],
  "ShortClipr is for animated, faceless videos and is not a vlogging tool.",
  [("Do I need to talk to the camera?", "Not always. Voiceover and text can carry a vlog."),
   ("How often should I vlog?", "Choose a pace you can maintain."),
   ("What gear do I need?", "A phone and a small microphone are enough to begin.")],
  ["/guides/how-to-make-a-talking-head-video/", "/guides/how-to-make-a-travel-video/", "/guides/how-to-make-a-youtube-video-for-beginners/"])

g("how-to-make-a-promo-video-for-a-small-business",
  "How to Make a Promo Video for a Small Business",
  "A simple structure and checklist for short promotional videos that explain what you offer and why it matters.",
  "Name the customer and their problem, show your offer solving it, include one proof point, and end with a clear action. Keep it under a minute for social use and avoid claims you cannot support.",
  [("Know the customer", "Describe who the video is for and the problem they face. Specific beats generic.", []),
   ("Show the offer in use", "Demonstrate the product or service with real visuals where possible so viewers can imagine themselves using it.", []),
   ("Add honest proof", "Use real reviews, results you can document or visible work. Never invent testimonials or statistics.", []),
   ("End with one call to action", "Tell viewers exactly what to do next, such as visit, call or order.", [])],
  "ShortClipr can create short animated explainers about a concept or problem but does not make footage of your real products.",
  [("How long should a promo video be?", "Fifteen to sixty seconds works for most social placements."),
   ("Do I need a professional crew?", "Not necessarily. Clear audio and good light help more than expensive gear."),
   ("Can I use customer reviews?", "Only with permission and exactly as given.")],
  ["/guides/how-to-make-a-social-media-ad-video/", "/guides/how-to-write-a-video-script/", "/guides/video-aspect-ratio-guide/"])

g("how-to-make-a-social-media-ad-video",
  "How to Make a Social Media Ad Video That Follows Platform Rules",
  "Structure, sizing and compliance basics for short social ad videos.",
  "Lead with the problem or benefit in the first seconds, show the offer, add captions, keep key content in the safe area, include one call to action and check the ad against the platform's current advertising policies before launching.",
  [("Lead with the benefit", "Say or show what the viewer gains right away. Ads compete with organic content for attention.", []),
   ("Design for sound off", "Add captions and clear on-screen text so the message works without audio.", []),
   ("Respect safe areas and formats", "Keep text clear of interface overlays and export in the aspect ratios the ad placement requires.", []),
   ("Check policies and claims", "Review the platform's current ad policies and avoid unsupported claims, especially around health, money or results.", [])],
  "ShortClipr produces animated shorts you review and download. It does not buy or manage advertising.",
  [("What aspect ratio is best for ads?", "Vertical 9:16 is common for story and Reel placements; confirm each placement's requirements."),
   ("How long should an ad be?", "Short ads of 15 to 30 seconds are common, but test what works."),
   ("Should I test multiple versions?", "Yes. Change one thing at a time, such as the hook.")],
  ["/guides/how-to-make-a-promo-video-for-a-small-business/", "/guides/how-to-write-a-hook-for-short-videos/", "/guides/how-to-add-captions-to-videos/"])

g("how-to-make-linkedin-videos",
  "How to Make LinkedIn Videos That Professionals Watch",
  "Topic selection, format and editing tips for professional video on LinkedIn.",
  "Share one useful insight for a specific professional audience, open with the takeaway, add captions because many watch muted, keep it focused, and end with an invitation to discuss. Authenticity and usefulness beat polish.",
  [("Choose a useful insight", "Professionals respond to practical lessons, clear opinions with reasoning and short case studies.", []),
   ("Open with the takeaway", "State the main point first, then explain. Busy viewers decide quickly.", []),
   ("Captions and format", "Add captions, keep text readable and choose a frame that suits the feed, often square or vertical.", []),
   ("Invite discussion", "End with a specific question that invites experience-based replies.", [])],
  "ShortClipr can create animated explainers of a professional concept, which you download and post yourself.",
  [("How long should a LinkedIn video be?", "Short, focused videos are common; let the insight set the length."),
   ("Should I post on camera?", "Both on-camera and animated formats can work."),
   ("What topics perform well?", "Practical lessons from real work.")],
  ["/animated-explainer-video-maker/", "/guides/how-to-write-a-video-script/", "/guides/how-to-add-captions-to-videos/"])

g("how-to-add-captions-to-videos",
  "How to Add Captions to Videos: Accuracy, Style and Accessibility",
  "Why captions matter, how to create accurate ones, and style choices for readability on phones.",
  "Transcribe or auto-generate the speech, correct every error, break lines into short readable chunks, use high-contrast text inside the safe area, and keep timing aligned to speech. Accurate captions improve accessibility and muted viewing.",
  [("Why captions matter", "Many viewers watch without sound, and captions help people who are deaf or hard of hearing and viewers in a second language.", []),
   ("Create and correct", "Auto-generated captions are a starting point. Fix names, jargon and punctuation by reading along.", []),
   ("Style for phones", "Use large, high-contrast text, two lines at most, and keep it away from interface overlays.", []),
   ("Timing and line breaks", "Break lines at natural phrases and keep each caption on screen long enough to read.", [])],
  "Check the exported ShortClipr video for caption readability on a phone before publishing.",
  [("Should captions match speech exactly?", "They should be accurate and readable; light trimming of filler is acceptable."),
   ("What colours work best?", "High contrast, often white text with a dark outline or box."),
   ("Are captions an SEO factor?", "A transcript or text description can help platforms understand content, but outcomes vary.")],
  ["/guides/how-to-make-a-talking-head-video/", "/guides/how-to-turn-podcast-episodes-into-video-clips/", "/guides/video-aspect-ratio-guide/"])

g("how-to-write-a-video-script",
  "How to Write a Video Script: Structure, Examples and Editing",
  "A repeatable script structure with hook, body and ending, plus tips for writing for the ear.",
  "Define the viewer and promise, write a one-line hook, outline three points, write sentences you can say aloud, add visual notes, then read it aloud and cut anything that repeats. Scripts are for the ear, not the page.",
  [("Define the viewer and the promise", "Complete the sentence: After watching, the viewer will know how to… This prevents a pile of unrelated facts.", []),
   ("Hook, body, ending", "Open with the promise or question, deliver two or three points with examples, and end with one takeaway.", []),
   ("Write for the ear", "Use short sentences and everyday words. Avoid long lists and nested clauses.", []),
   ("Add visual notes and edit", "Beside each line, note what appears on screen. Then read aloud and cut anything that repeats.", [])],
  "ShortClipr starts from a written brief and works well when your script names the audience, visible action and ending.",
  [("How long is a 60-second script?", "Roughly 130 to 150 spoken words at a natural pace."),
   ("Should I script every word?", "Script the opening and key lines; the rest can be looser for on-camera videos."),
   ("How do I avoid sounding robotic?", "Read it aloud and rewrite lines that feel unnatural.")],
  ["/guides/faceless-video-script-template/", "/guides/how-to-write-a-hook-for-short-videos/", "/guides/how-to-write-an-animation-brief/"])

g("how-to-write-a-hook-for-short-videos",
  "How to Write a Hook for Short Videos: 8 Opening Patterns",
  "Practical hook patterns for the first seconds of Shorts, Reels and TikToks, with examples to adapt.",
  "A strong hook states a surprising fact, a question, a clear promise, a contrast, a mistake, a challenge, a before and after, or a mystery in the first seconds. It must be truthful and paid off by the end.",
  [("Eight reliable patterns", "Adapt these to your topic:", ["Question: Why do planes have a tiny hole in the window?", "Promise: Three ways to tidy a desk in five minutes", "Surprise: This common habit makes tea taste worse", "Contrast: Same room, one change", "Mistake: The error most beginners make", "Challenge: Can you spot the difference?", "Before and after", "Mystery: The clock stopped at 3:07"]),
   ("Match the visual to the words", "The first image should support the hook, not contradict it.", []),
   ("Pay it off", "A hook creates a debt. Resolve it, or viewers feel misled and leave.", []),
   ("Test and compare", "Make two openings for the same idea and compare retention in your analytics.", [])],
  "ShortClipr briefs work best when the opening visual and the ending payoff are both written down.",
  [("How long should a hook be?", "Often one short sentence or a few seconds of visual change."),
   ("Is clickbait a good hook?", "No. Misleading hooks hurt trust and retention."),
   ("Can I reuse a hook pattern?", "Yes. Patterns are templates; the subject must be specific.")],
  ["/guides/how-to-write-a-video-script/", "/guides/short-video-storytelling/", "/ai-short-video-generator/"])

g("how-to-make-a-documentary-style-video",
  "How to Make a Documentary-Style Video on a Small Budget",
  "Research, structure, interviews and narration tips for short documentary-style videos.",
  "Choose a focused question, research with reliable sources, plan the structure, gather interviews or archival material you have rights to, write restrained narration and edit for evidence and pacing. Credit sources and avoid presenting speculation as fact.",
  [("Choose a focused question", "A documentary-style video explores a question or story, not a whole subject. Narrow until you can finish it.", []),
   ("Research and sources", "Collect reliable sources, note them and check claims. Record where each fact came from.", []),
   ("Structure and narration", "Set up the question, build with evidence, and close with what was learned. Keep narration plain.", []),
   ("Rights and credits", "Only use footage, images and music you have permission to use, and credit contributors.", [])],
  "ShortClipr can create short animated explanations of verified events, not full documentaries; you remain responsible for fact-checking.",
  [("How long should a documentary short be?", "Anywhere from a few minutes to twenty; clarity matters more than length."),
   ("Do I need interviews?", "Not required, but they add credibility and variety."),
   ("How do I stay objective?", "Present evidence, label interpretation and acknowledge uncertainty.")],
  ["/guides/how-to-make-history-shorts/", "/guides/visual-comparison-video-guide/", "/educational-video-maker/"])

g("how-to-make-educational-videos-for-kids",
  "How to Make Educational Videos for Kids Responsibly",
  "Age-appropriate content, pacing, accuracy and platform rules for children's educational videos.",
  "Choose one concept for a specific age group, use simple language and concrete visuals, keep the pace calm, check accuracy, and follow the platform's rules for content made for children. Never collect personal data from children.",
  [("One concept, one age group", "What suits a five-year-old differs from a ten-year-old. Pick one age band and one idea.", []),
   ("Concrete and calm", "Use familiar objects, repetition and a gentle pace. Avoid flashing visuals and overwhelming text.", []),
   ("Accuracy and tone", "Verify facts and use a warm, respectful voice without talking down.", []),
   ("Know the rules", "Platforms have specific requirements for content made for children, including data and comment restrictions. Read the current policies before publishing.", [])],
  "ShortClipr can illustrate simple concepts; you must review every frame and voice line for age-appropriateness and follow platform rules.",
  [("What length suits young children?", "Short segments, often a few minutes at most."),
   ("Do I need to mark videos as made for kids?", "Platforms may require it; check the current policy."),
   ("Can I use cartoons?", "Yes, as long as they are original or licensed.")],
  ["/educational-video-maker/", "/guides/how-to-make-cartoon-shorts-with-ai/", "/animated-story-video-maker/"])

g("how-to-make-a-bedtime-story-video",
  "How to Make a Calm Bedtime Story Video",
  "Write, narrate and illustrate soothing bedtime stories with gentle pacing and soft visuals.",
  "Choose a gentle theme with low conflict, write short sentences with soft repetition, narrate slowly in a warm voice, use calm colours and slow movement, and end with a quiet resolution. Keep brightness and sound low.",
  [("Pick a gentle theme", "Friendship, small journeys and kindness work well. Keep stakes low and resolutions comforting.", []),
   ("Write for a slow voice", "Short sentences, soft repetition and a predictable rhythm help listeners settle.", []),
   ("Visual calm", "Use soft palettes, slow movement and limited cuts. Avoid sudden changes in brightness or sound.", []),
   ("A quiet ending", "End with a clear sense of rest, such as a character falling asleep.", [])],
  "ShortClipr's animated story format can illustrate short fables; you control the brief and review the result.",
  [("How long should a bedtime story video be?", "Many are a few minutes, though ShortClipr outputs are up to 60 seconds."),
   ("Should the voice be slow?", "Yes, slower and softer than daytime narration."),
   ("Can I make a series?", "Yes. A repeated structure and consistent characters help.")],
  ["/animated-story-video-maker/", "/guides/short-video-storytelling/", "/guides/how-to-make-cartoon-shorts-with-ai/"])

g("how-to-make-a-recipe-video",
  "How to Make a Recipe Video That Is Easy to Follow",
  "Shoot top-down cooking clips, show quantities clearly and edit recipes into short, followable steps.",
  "Prepare ingredients first, film overhead with steady light, show each step in a few seconds, add text for quantities and times, and end with the finished dish. Include the full recipe in the description for accuracy.",
  [("Prep before filming", "Measure ingredients so you can focus on filming and show a tidy workspace.", []),
   ("Film overhead and steady", "A fixed overhead angle with soft light makes steps easy to follow.", []),
   ("Text for quantities and times", "Show amounts on screen as each ingredient is added and note cooking times.", []),
   ("Write the recipe in text", "Place the full written recipe in the description so viewers can save and follow it.", [])],
  "ShortClipr does not film real cooking. It can animate simple food science explainers, such as why dough rises.",
  [("What angle works best?", "Overhead is popular because it shows the whole workspace."),
   ("How long should a recipe video be?", "Often 30 to 90 seconds for short-form, longer for full tutorials."),
   ("Do I need music?", "Optional; ambient kitchen sounds can work too.")],
  ["/guides/how-to-make-a-tutorial-video/", "/guides/how-to-add-captions-to-videos/", "/animated-explainer-video-maker/"])

g("how-to-make-a-timelapse-video",
  "How to Make a Timelapse Video: Interval, Stability and Speed",
  "Plan interval, stability, exposure and playback speed for smooth timelapse footage.",
  "Fix the camera on a stable mount, choose an interval based on how fast the subject changes, lock exposure and focus, shoot enough frames for your target length, and render at a standard playback rate. A planned calculation avoids running out of footage.",
  [("Stabilise the camera", "Use a tripod or fixed mount. Any movement becomes obvious when frames are compressed.", []),
   ("Choose the interval", "Fast subjects such as clouds need shorter intervals; slow subjects such as construction need longer ones.", []),
   ("Lock settings", "Fix exposure, white balance and focus to avoid flicker unless you intentionally ramp them.", []),
   ("Calculate frames", "Target seconds multiplied by playback frames per second gives the frames you need, so you know how long to shoot.", [])],
  "ShortClipr does not process footage, so this is general production guidance.",
  [("What interval should I use?", "Match it to the subject's speed and test a short run first."),
   ("How many frames do I need?", "Target length in seconds times frame rate."),
   ("Can I use a phone?", "Yes, with a stable mount and enough battery and storage.")],
  ["/guides/how-to-make-a-travel-video/", "/guides/video-aspect-ratio-guide/", "/guides/how-to-make-a-vlog/"])

g("how-to-make-a-top-10-or-countdown-video",
  "How to Make a Top 10 or Countdown Video That People Finish",
  "Structure rankings and countdowns with fair criteria, pacing and a strong number one.",
  "State the criteria, keep each item to a consistent length, rank honestly with a visible reason, build toward a surprising or satisfying number one, and keep the total length proportionate. Fair criteria make viewers trust the list.",
  [("State the criteria", "Say what the ranking is based on, such as size, cost or popularity, so viewers can judge it.", []),
   ("Consistent item format", "Give each entry the same structure: name, key fact, visual and reason. Repetition helps comprehension.", []),
   ("Build toward number one", "Order items so interest rises, saving the most surprising or significant for last.", []),
   ("Verify facts", "Check every figure and cite sources, especially in rankings that use data.", [])],
  "ShortClipr's comparison and quiz formats can present ranked facts visually in short form.",
  [("How many items should a list have?", "As many as you can present well; shorter lists often hold attention better."),
   ("Should I count down or up?", "Counting down builds suspense; counting up is simpler for lists with equal weight."),
   ("How do I avoid arguments in comments?", "Be transparent about criteria and sources.")],
  ["/guides/visual-comparison-video-guide/", "/video-quiz-maker/", "/guides/how-to-write-a-hook-for-short-videos/"])

g("how-to-make-a-before-and-after-video",
  "How to Make a Before and After Video That Shows Real Change",
  "Capture consistent before and after shots and edit them to show a believable transformation.",
  "Match the angle, framing and lighting for both states, record the before first, show the process briefly, reveal the after with a clear transition and keep claims honest. Consistency makes the change credible.",
  [("Match conditions", "Use the same angle, distance and lighting so the difference is the work, not the camera.", []),
   ("Capture before first", "You cannot recreate the before once the change is made, so film it thoroughly.", []),
   ("Show the process briefly", "A fast sequence of key steps adds credibility and interest.", []),
   ("Reveal and stay honest", "Use a clear transition and avoid editing or filters that exaggerate the result.", [])],
  "ShortClipr can illustrate transformations such as a room redesign concept as animation; label concept visuals clearly.",
  [("What transition works best?", "A simple wipe or cut on the same frame is usually clearest."),
   ("Can I use time-lapse for the process?", "Yes, it condenses long work effectively."),
   ("Should I add captions?", "Yes, brief labels for before and after help muted viewers.")],
  ["/guides/how-to-make-a-timelapse-video/", "/guides/visual-comparison-video-guide/", "/ai-animated-video-generator/"])

g("how-to-choose-a-voiceover-for-your-video",
  "How to Choose a Voiceover for Your Video: Tone, Pace and Pronunciation",
  "Match voice tone and pace to the audience and check pronunciation before publishing.",
  "Choose a voice that fits the audience and topic, set a pace of about 2.2 to 2.5 words per second for explainers, check pronunciation of names and terms, and listen on a phone before publishing. Consistency across a series builds recognition.",
  [("Match tone to audience", "Calm and warm suits bedtime stories; energetic suits quick tips; neutral and clear suits explainers.", []),
   ("Set the pace", "Roughly 130 to 150 words per minute is a comfortable explainer pace. Slow down for complex ideas.", []),
   ("Check pronunciation", "Listen for names, acronyms and technical terms. Rewrite or spell phonetically if needed.", []),
   ("Be consistent", "Use the same voice across a series so viewers recognise your channel.", [])],
  "ShortClipr lets you choose from supported voices before creating a short, and you should still listen for pronunciation.",
  [("Human or synthetic voice?", "Either can work; clarity and fit matter most, and follow any disclosure rules that apply."),
   ("How do I fix a mispronounced word?", "Rewrite the word phonetically in the script or choose a different phrasing."),
   ("Should I add music under voice?", "Only if it stays quiet enough not to compete.")],
  ["/guides/how-to-write-a-video-script/", "/guides/faceless-video-script-template/", "/faceless-video-maker/"])

g("how-long-should-a-video-be-for-each-platform",
  "How Long Should a Video Be? Length Guidance by Platform",
  "Principles for choosing video length for Shorts, Reels, TikTok, YouTube and LinkedIn, plus how to check current limits.",
  "Length should match the idea: one fact or tip fits in 15 to 30 seconds, a short explainer in 30 to 60, and a tutorial as long as steps require. Platform limits change, so confirm current maximums and recommended specs before publishing.",
  [("Let the idea set the length", "Cut anything that does not help. A shorter video that delivers the idea beats a longer one that drifts.", []),
   ("Rough guide by format", "Use these as starting points, not rules:", ["Single fact or tip: 15 to 30 seconds", "Short explainer or quiz: 30 to 45 seconds", "Mini story: 45 to 60 seconds", "Tutorial or demo: as long as the steps need"]),
   ("Check current limits", "Platforms update maximum durations and recommended specifications, so always check their help pages before planning.", []),
   ("Use analytics", "Watch retention graphs to see where viewers leave and adjust the next video's length and pacing.", [])],
  "ShortClipr paid plans support 15, 30, 45 and 60 second shorts, and the free plan includes one finished short each month.",
  [("Are shorter videos always better?", "No. They are better only when they deliver the idea completely."),
   ("What is the maximum length for Shorts?", "Platform limits change; check YouTube's current help documentation."),
   ("How do I know the right length?", "Test and compare retention across a few videos.")],
  ["/guides/video-aspect-ratio-guide/", "/ai-short-video-generator/", "/guides/how-to-write-a-hook-for-short-videos/"])

g("how-to-repurpose-one-idea-into-many-short-videos",
  "How to Repurpose One Idea Into Many Short Videos (Without Repeating Yourself)",
  "A system for turning one researched idea into several distinct videos for different platforms and angles.",
  "Pick one researched idea, list five angles such as myth, comparison, quiz, story and how-to, make each a separate short with its own hook, and adapt framing per platform. Repurpose the idea, not the exact video.",
  [("Start from one researched idea", "Do the research once, then reuse the verified facts across formats.", []),
   ("List distinct angles", "Turn one topic into a myth-buster, a comparison, a quiz, a tiny story and a how-to.", []),
   ("Give each its own hook", "Different openings make each video feel new, even when facts overlap.", []),
   ("Adapt per platform", "Adjust length, captions and framing for each destination rather than posting identical files everywhere.", [])],
  "ShortClipr can produce a different animated short for each angle from separate briefs, which you review and download.",
  [("Is reposting the same video bad?", "Identical reposts can feel repetitive; adapting the angle and format is better."),
   ("How many angles per idea?", "Three to five distinct angles is a practical range."),
   ("How do I track what works?", "Keep a simple log of idea, angle, platform and retention.")],
  ["/guides/50-faceless-youtube-channel-ideas/", "/ai-short-video-generator/", "/guides/how-to-write-a-hook-for-short-videos/"])

g("how-to-make-a-short-film-with-ai",
  "How to Make a Short Film With AI: Realistic Expectations and Workflow",
  "A realistic look at planning, generating, editing and finishing a short narrative film using AI tools.",
  "Write a tight script, break it into shots, generate or create each shot, keep characters and style consistent, edit and add sound, and review for continuity. AI speeds assets but story, consistency and editing still need your direction.",
  [("Write a tight script", "Short films work with one character, one goal and one turn. Limit locations and cast.", []),
   ("Shot list and consistency", "Break the script into shots and write a reusable description of characters and style to reduce visual drift.", []),
   ("Generate, then edit", "Treat generated clips as raw material. Edit for rhythm, add sound design and fix continuity issues.", []),
   ("Be transparent and careful", "Check platform and festival rules on AI disclosure, and verify rights for any music or reference material.", [])],
  "ShortClipr produces finished animated shorts up to 60 seconds with narration, suited to compact stories rather than feature-style films.",
  [("Can AI make a full film alone?", "Tools can generate assets, but a coherent film still needs human direction and editing."),
   ("How long should a first AI short film be?", "One to three minutes keeps scope manageable."),
   ("How do I keep characters consistent?", "Reuse the same detailed description and review every cut.")],
  ["/guides/keep-same-character-across-scenes/", "/guides/how-to-create-animated-stories-with-ai/", "/animated-story-video-maker/"])

# ---------------------------------------------------------------- builder
ALL = {c["slug"]: c for c in G}


def target(href):
    if href in EXISTING:
        return EXISTING[href]
    slug = href.strip("/").split("/")[-1]
    if slug in ALL:
        return (ALL[slug]["h1"], ALL[slug]["desc"])
    raise KeyError(href)


def body_html(h2, para, bullets):
    out = f"<p>{escape(para)}</p>"
    if bullets:
        out += "<ul>" + "".join(f"<li>{escape(b)}</li>" for b in bullets) + "</ul>"
    return out


def build(cfg):
    slug, h1, desc = cfg["slug"], cfg["h1"], cfg["desc"]
    title = f"{h1} | ShortClipr"
    url = f"{DOMAIN}/guides/{slug}/"
    secs = [(f"sec-{i+1}", h2, body_html(h2, p, b)) for i, (h2, p, b) in enumerate(cfg["secs"])]
    secs.append((f"sec-{len(secs)+1}", "Where ShortClipr fits (and where it does not)", f"<p>{escape(cfg['fit'])}</p>"))
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": f"{DOMAIN}/#organization", "name": "ShortClipr", "url": f"{DOMAIN}/animation-maker/", "logo": f"{DOMAIN}/logo.png"},
        {"@type": "WebSite", "@id": f"{DOMAIN}/#website", "url": f"{DOMAIN}/", "name": "ShortClipr", "publisher": {"@id": f"{DOMAIN}/#organization"}},
        {"@type": "BreadcrumbList", "@id": f"{url}#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "ShortClipr", "item": f"{DOMAIN}/animation-maker/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": f"{DOMAIN}/guides/"},
            {"@type": "ListItem", "position": 3, "name": h1, "item": url}]},
        {"@type": "WebPage", "@id": f"{url}#webpage", "url": url, "name": title, "description": desc,
         "isPartOf": {"@id": f"{DOMAIN}/#website"}, "breadcrumb": {"@id": f"{url}#breadcrumb"},
         "datePublished": TODAY, "dateModified": TODAY, "mainEntity": {"@id": f"{url}#article"}},
        {"@type": "Article", "@id": f"{url}#article", "headline": h1, "description": desc,
         "datePublished": TODAY, "dateModified": TODAY,
         "author": {"@type": "Organization", "name": "ShortClipr Editorial Team", "url": f"{DOMAIN}/about/"},
         "publisher": {"@id": f"{DOMAIN}/#organization"}, "mainEntityOfPage": {"@id": f"{url}#webpage"}},
        {"@type": "FAQPage", "@id": f"{url}#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in cfg["faqs"]]},
    ]}
    aside = "".join(f'<a href="#{sid}">{escape(h)}</a>' for sid, h, _ in secs)
    sections = "".join(f'<section id="{sid}"><h2>{escape(h)}</h2>{b}</section>' for sid, h, b in secs)
    rel = ""
    for i, href in enumerate(cfg["rel"]):
        t, blurb = target(href)
        rel += f'<a class="card" href="{href}"><span>0{i+1} / READ ↗</span><h3>{escape(t)}</h3><p>{escape(blurb)}</p></a>'
    faq = "".join(f"<details><summary>{escape(q)}<span>+</span></summary><p>{escape(a)}</p></details>" for q, a in cfg["faqs"])
    html = (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(title)}</title><meta name="description" content="{escape(desc)}">'
        f'<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">'
        f'<link rel="canonical" href="{url}"><meta property="og:type" content="article"><meta property="og:site_name" content="ShortClipr">'
        f'<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(desc)}"><meta property="og:url" content="{url}">'
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{escape(title)}"><meta name="twitter:description" content="{escape(desc)}">'
        f'<meta name="theme-color" content="#171914"><link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="/seo.css">'
        f'<link rel="stylesheet" href="/seo-content.css"><link rel="stylesheet" href="/seo-typography.css">'
        f'<script type="application/ld+json">{json.dumps(graph, ensure_ascii=False)}</script></head><body>'
        f'<header class="nav"><a class="brand" href="/story-machine/"><img src="/logo.svg" alt="">ShortClipr<span>.</span></a>'
        f'<nav aria-label="Main navigation"><a href="/video-ideas/">Video ideas</a><a href="/guides/">Guides</a><a href="/compare/">Compare tools</a><a href="/about/">About</a></nav>'
        f'<a class="nav-cta" href="/studio/create">Explore the studio ↗</a></header>'
        f'<nav class="breadcrumbs" aria-label="Breadcrumb"><span><a href="/story-machine/">ShortClipr</a></span><span aria-hidden="true"> / </span>'
        f'<span><a href="/guides/">Guides</a></span><span aria-hidden="true"> / </span><span aria-current="page">{escape(h1)}</span></nav>'
        f'<main><article class="article"><header class="article-hero"><p class="eyebrow">SHORTCLIPR VIDEO GUIDE</p>'
        f'<h1>{escape(h1)}<span>.</span></h1><p class="lead">{escape(desc)}</p>'
        f'<p class="article-meta">By <a href="/about/">ShortClipr Editorial Team</a> · Published {DISPLAY} · Reviewed {DISPLAY}</p></header>'
        f'<div class="article-layout"><aside><span>IN THIS GUIDE</span>{aside}<a href="/guides/">← All guides</a></aside>'
        f'<div class="article-copy"><section class="article-answer"><p class="eyebrow">QUICK ANSWER</p><p>{escape(cfg["qa"])}</p></section>'
        f'{sections}'
        f'<section class="related"><div class="section-head"><div><p class="eyebrow">KEEP LEARNING</p><h2>RELATED RESOURCES.</h2></div></div><div class="cards">{rel}</div></section>'
        f'<section class="article-cta"><p class="eyebrow">TRY SHORTCLIPR</p><h2>{escape(cfg["cta_h"])}</h2>'
        f'<p>{escape(cfg["cta_p"])}</p>'
        f'<a class="button" href="/studio/create">Try free with credits ↗</a></section></div></div></article>'
        f'<section class="answer-faq"><div><p class="eyebrow">COMMON QUESTIONS</p><h2>FREQUENTLY ASKED<br>QUESTIONS.</h2></div><div>{faq}</div></section></main>'
        f'<footer><div><a class="brand" href="/story-machine/">ShortClipr<span>.</span></a><p>Little films. Big ideas.</p></div>'
        f'<div><a href="/video-ideas/">Video ideas</a><a href="/guides/">Creator guides</a><a href="/compare/">Compare tools</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial policy</a></div>'
        f'<small>ShortClipr creates finished animated shorts from ideas, prompts, and stories.</small>'
        f'<p class="free-credit-note"><a href="/studio/create">Start free with included credits</a>—make one finished 15-second short each month.</p></footer></body></html>'
    )
    out = ROOT / "guides" / slug / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")


for cfg in G:
    for href in cfg["rel"]:
        target(href)  # fail early on bad links
    build(cfg)

# hub cards
hub = ROOT / "guides" / "index.html"
h = hub.read_text(encoding="utf-8")
n = len(re.findall(r'<a class="card" href="/guides/', h))
cards = ""
for cfg in G:
    href = f"/guides/{cfg['slug']}/"
    if href not in h:
        n += 1
        cards += f'<a class="card" href="{href}"><span>{n:02d} / EXPLORE ↗</span><h3>{escape(cfg["h1"])}</h3><p>{escape(cfg["desc"])}</p></a>'
if cards:
    h = h.replace("</div></section></main>", cards + "</div></section></main>", 1)
    hub.write_text(h, encoding="utf-8")

# sitemap
sm = ROOT / "sitemap.xml"
s = sm.read_text(encoding="utf-8")
add = "".join(f"  <url><loc>{DOMAIN}/guides/{c['slug']}/</loc><lastmod>{TODAY}</lastmod></url>\n" for c in G if f"/guides/{c['slug']}/" not in s)
if add:
    s = s.replace("</urlset>", add + "</urlset>", 1)
    sm.write_text(s, encoding="utf-8")

# llms.txt
ll = ROOT / "llms.txt"
t = ll.read_text(encoding="utf-8")
block = "\n## General video-making guides\n\n" + "".join(f"- [{c['h1']}]({DOMAIN}/guides/{c['slug']}/): {c['desc']}\n" for c in G)
if "## General video-making guides" not in t:
    t = t.replace("\n## Trust and contact", block + "\n## Trust and contact", 1)
    ll.write_text(t, encoding="utf-8")

print(f"Built {len(G)} guides.")
