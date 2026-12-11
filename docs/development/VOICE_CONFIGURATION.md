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

This is a configuration reference for future voice-runtime work. It does not mean Fish Audio is connected or TTS works in the application. The current app still has no verified voice runtime. Before implementation, define secure API-key storage, per-agent model selection, audio privacy/retention, interruption and mute behavior, provider failure handling, and safe text fallback. Never store Fish Audio API credentials in this file, source control, logs, or agent-visible prompts.
