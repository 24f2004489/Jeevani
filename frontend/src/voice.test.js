import assert from "node:assert/strict";
import { test } from "node:test";
import { browserRecognize, confirmLowConfidence, endCallAfterVoiceError } from "./voice.js";

test("unsupported speech recognition fails and closes the started server call", async () => {
  globalThis.window = {};
  const ended = [];
  try {
    await browserRecognize("en-IN");
  } catch (error) {
    assert.match(error.message, /no speech recognition/);
    await endCallAfterVoiceError(async (callId) => ended.push(callId), 42);
  }
  assert.deepEqual(ended, [42]);
});

test("microphone denial is surfaced as a recognition failure", async () => {
  globalThis.window = {
    SpeechRecognition: class {
      start() {
        this.onerror({ error: "not-allowed" });
        this.onend();
      }
    },
  };
  await assert.rejects(browserRecognize("ml-IN"), /not-allowed/);
});

test("browser confidence is returned when the recognizer exposes it", async () => {
  globalThis.window = {
    SpeechRecognition: class {
      start() {
        this.onresult({ results: [[{ transcript: "fever", confidence: 0.31 }]] });
        this.onend();
      }
    },
  };
  assert.deepEqual(await browserRecognize("en-IN"), { transcript: "fever", confidence: 0.31 });
});

test("low confidence is read back before the transcript is submitted", async () => {
  const prompts = [];
  const result = await confirmLowConfidence(
    { transcript: "Hb 8.2", confidence: 0.3 },
    "ml-IN",
    async (text) => prompts.push(text),
    async () => ({ transcript: "അതെ", confidence: 0.9 }),
  );
  assert.equal(result, "Hb 8.2");
  assert.match(prompts[0], /ഞാൻ കേട്ടത്/);
});

test("low confidence without a recognizer confidence falls through to final read-back", async () => {
  let prompted = false;
  const result = await confirmLowConfidence(
    { transcript: "fever", confidence: null },
    "en-IN",
    async () => { prompted = true; },
    async () => null,
  );
  assert.equal(result, "fever");
  assert.equal(prompted, false);
});
