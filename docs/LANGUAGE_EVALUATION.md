# Regional language evaluation

Phase 4, step 3 measures how six short examples reach URVI's local conversation parser. Each role has a Hindi, Bhojpuri and Hinglish example. No example runs a business tool, creates a booking or queries real sales.

## Reproduce the checks

From the project root with the backend environment installed, run `.venv/bin/python -m scripts.evaluate_language`. The default run uses only the six fixed text examples in [the evaluator](../scripts/evaluate_language.py). Run `.venv/bin/python -m unittest backend.tests.test_language` for extra examples and negative cases.

For an optional live run, load the trusted backend environment as described in the [speech setup](../README.md#try-elevenlabs-speech) and run `.venv/bin/python -m scripts.evaluate_language --live`. This sends six fixed phrases through synthesis and transcription and consumes provider credits. Use only the configured backend key. The script prints mismatched fields by role and style, keeps speech in memory and stops on a provider error. A mismatch or incomplete run returns a nonzero exit code. The default automated suite never requests paid speech.

## Recorded run

The original parser matched four of the six text examples. It missed the split DAP name and Hindi plural bag count in the first example and the Romanized quantity in the third. After the changes all six written examples matched. One live pass with ElevenLabs eleven_multilingual_v2 and scribe_v2 produced the following results.

| Role and style | Phrase | Expected details | Live result |
| --- | --- | --- | --- |
| Kisan Hindi | डी ए पी की दो बोरियाँ बुक कर दीजिए। | Book 2 DAP bags | Matched |
| Kisan Bhojpuri | हमरा खातिर दू बोरी यूरिया बुक कर दीं। | Book 2 urea bags | Matched |
| Kisan Hinglish | Potash ki teen bori book kar do. | Book 3 potash bags | Details matched, style differed |
| Vyapari Hindi | आज यूरिया की कितनी बिक्री हुई? | Urea sales today | Matched |
| Vyapari Bhojpuri | आजु डीएपी के केतना बिक्री भइल बा? | DAP sales today | Matched |
| Vyapari Hinglish | Aaj NPK ki sales kitni hui? | NPK sales today | Details matched, style differed |

The check compares product, draft action, bag count, reporting period, a retailer sales word and the reply style inferred from the text. All six preserved the tested business details. Four matched every check. Style selection relies on Bhojpuri vocabulary and script. A transcription can represent spoken Hinglish in Devanagari. The mismatch alone cannot establish a speaker's preferred script. No raw transcripts were retained. Tool selection, word error rate and field accuracy across Bihar remain unmeasured.

## Listening review

Three additional short, synthetic replies used the same configured female voice. In a preliminary listen the introductions sounded consistent and the Hindi and Hinglish lists of stock, bookings and sales were intelligible. In “हम उर्वी हईं। खाद खोजीं कि रउआ के बुकिंग देखाईं?” the pronunciation of रउआ sounded compressed. Check that word with local speakers before treating the voice as validated for Bhojpuri. The synthetic MP3s stayed outside Git.

For a field review, obtain consent before sending any speech to a provider. Use fictional requests. Have speakers from the intended audience repeat the details they heard, then rate clarity, warmth, naturalness and consistency across roles. Include background noise, corrections, mixed scripts and nearby quantities. Record aggregate findings without identifying audio or account data. Stop a transaction for clarification if product, count or intent is unclear. Continue to require explicit review and confirmation.

## Phase 4, step 5 local backup

Run `URVI_SPEECH_FALLBACK=local-only .venv/bin/python -m scripts.evaluate_language --live` after [local setup](SPEECH_FALLBACK.md). The evaluator now respects the backend mode and flags local conversions. For an exclusively hosted comparison, set the mode to `off` with a configured backend key.

The Lekha to Whisper small run matched every check in **1 of 6** cases and returned a nonzero exit status. These were the mismatches for the fixed phrases above.

| Role | Hindi | Bhojpuri | Hinglish |
| --- | --- | --- | --- |
| Kisan | Action, bags | Style, action, bags | Style, product, action, bags |
| Vyapari | Matched | Product | Style, product |

All six conversions returned text. Recognition of the booking verb was especially unreliable. A separate synthetic control, “मुझे दो बोरी यूरिया चाहिए। खाद की दुकान कहाँ है?”, retained urea and two bags through MP3 and streamed PCM. The parser accepts both दो and दू. A longer vocabulary prompt reduced count recognition on the control, so the shorter prompt was retained. These round trips combine synthesis, recognition and parser behavior. They do not isolate microphone performance. Keep fallback results editable and ask for clarification.
