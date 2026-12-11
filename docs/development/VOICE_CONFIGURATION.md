# Voice Configuration Reference

Updated: 11 December 2026 (Australia/Melbourne)

## Text-to-speech provider

The user specified Fish Audio for agent text-to-speech. These are user-provided Fish Audio model IDs, not API credentials:

| J.A.R.V.I.S. runtime agent | Fish Audio TTS model ID |
|---|---|
| J.A.R.V.I.S. | `14129c3e320149449d6bada6862f7338` |
| VISION | `14129c3e320149449d6bada6862f7338` |
| E.D.I.T.H. | `f6e34c10ebb942b0bd20f69ce502af6c` |
| F.R.I.D.A.Y. | `52f96bd908cd4509b3c98fd8cee40d6d` |
| K.A.R.E.N. | `3af3aace1a9e4b728ace53d0ffb67992` |
| ULTRON | `80b49b8aebaa4ada87b19ff5ac94122b` |
| SENTRY | Not provided yet |
| D.U.M.-E. | Not provided yet |

The shared J.A.R.V.I.S./VISION ID is intentional as supplied. Do not infer IDs for SENTRY or D.U.M.-E. The backslash and encoded spaces in the pasted message were formatting artifacts and are not part of any ID.

## Implementation status

The app now has a Fish Audio TTS path under Settings → AI providers & models. The user must enter the Fish API key there and explicitly enable TTS; the key is encrypted in the `jarvis_voice` setting and is never included in the settings response. Speech synthesis uses the documented Fish Audio REST endpoint and `s3-pro` header with each supplied model ID as `reference_id`; it is authenticated, limited to 5,000 characters and 20 requests per user per minute, has a 45-second timeout, and returns `Cache-Control: no-store`. [Fish Audio TTS API](https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech). The request and generated audio are not saved in NEXUS. Conversation replies have a Read aloud action; auto-speak is a separate opt-in. The hologram uses measured playback amplitude while actual audio is playing and respects reduced-motion settings.

Fish credentials are not present in source control or project documentation. The live Fish API path is not verified until a key is configured. Voice input, wake-word, interruption while synthesis is pending, and SENTRY/D.U.M-E. assignments remain unimplemented. Do not store Fish Audio API credentials in this file, source control, logs, or agent-visible prompts.
