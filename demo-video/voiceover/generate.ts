// Generate the 5 voiceover segments with ElevenLabs TTS.
// Usage: ELEVENLABS_API_KEY=xi-... bun run voiceover/generate.ts [voiceId]
// Segments land in voiceover/vo-1.mp3 ... vo-5.mp3.

const API_KEY = process.env.ELEVENLABS_API_KEY;
if (!API_KEY) {
  console.error("ELEVENLABS_API_KEY is not set");
  process.exit(1);
}

// Default: "Adam" — deep, dry, deadpan-capable.
const VOICE_ID = process.argv[2] ?? "pNInz6obpgDQGcFmaJgB";

const SEGMENTS = [
  "Every developer has a graveyard. Mine has forty-seven repos in it.",
  "Here lie my side projects. Some dead six months. Some… four days. Cause of death? A new framework dropped, and I started a new repo instead of finishing the old one. Every. Single. Time.",
  "So I built Project Nudge. A Telegram bot on an always-on server that notices when a repo goes quiet — and tells me exactly where I left off, and what to do next.",
  "One nudge. One commit. And the dead rise.",
  "Project Nudge. The accountability agent that haunts your repos. Nicely.",
];

for (let i = 0; i < SEGMENTS.length; i++) {
  const res = await fetch(
    `https://api.elevenlabs.io/v1/text-to-speech/${VOICE_ID}?output_format=mp3_44100_128`,
    {
      method: "POST",
      headers: { "xi-api-key": API_KEY, "Content-Type": "application/json" },
      body: JSON.stringify({
        text: SEGMENTS[i],
        model_id: "eleven_multilingual_v2",
        voice_settings: { stability: 0.5, similarity_boost: 0.75, style: 0.3 },
      }),
    },
  );
  if (!res.ok) {
    console.error(`segment ${i + 1} failed: ${res.status} ${await res.text()}`);
    process.exit(1);
  }
  await Bun.write(`voiceover/vo-${i + 1}.mp3`, await res.arrayBuffer());
  console.log(`vo-${i + 1}.mp3 written (${SEGMENTS[i].slice(0, 40)}…)`);
}
