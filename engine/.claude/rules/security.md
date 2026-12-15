---
paths:
  - "web-server/**"
  - "web-api/**"
  - "audio-service/pipe/**"
  - "audio-service/music-io/**"
  - "audio-service/settings/**"
  - "audio-service/fuzz/**"
  - "cmake/Dependencies.cmake"
  - "package.json"
  - "**/package.json"
  - "docs/security.md"
---

# Security (docs/security.md)

- `docs/security.md` is the threat model. Check a change against it: a new way in (a route, a message, a file format, a setting that's a text or a path, a dependency) gets its threat and defence there in the same PR, or an accepted gap with its reason.
- **Deny by default, least privilege:** a small API with strict schemas and size limits; never add a file path or an upload to the web API; never run as admin; write only inside the install folder. `localhost` by default; network mode is opt-in, and every device on the network pairs first.
- Nothing from the network reaches C++ unparsed: the web server validates it against the web-api schemas first.
- **Browser protections stay on, on `localhost` too:** the `Host` check (DNS rebinding), the `Origin` check on writes and WebSocket handshakes, JSON-only bodies, and the Content-Security-Policy.
- A new parser in the audio service gets a fuzz target in `audio-service/fuzz/` (and its name in `scripts/audio/fuzzing.ts`). A new route or command is covered by `web-server/tests/fuzz.test.ts`'s generators.
- `settings.toml` is read only by the web server's settings layer; its round trip is fuzzed in `web-server/tests/fuzz.test.ts`. Never give the audio service a file reader for it again.
- A crash `npm run fuzz` finds becomes an ordinary unit test with the fix.
- Run `npm run audit` at the start of each issue's work. Upgrading a C++ dependency changes its version and SHA-256 together.

## Why and sources
piano-lab listens for connections, so it's treated as worth attacking even as a piano app: AI-assisted attacks make small targets worthwhile. Nothing it handles is private (music, device names, settings), so what it protects is the user's computer: no bug may let anyone run code on it, or read or write files outside piano-lab's folder. Most of the effort goes into keeping the attack surface small. The threat model was written (step 0.8) before the network opened (0.9), so network mode was built against it rather than reviewed after. Traffic isn't encrypted (gap G4): any later HTTPS (a self-signed certificate with an optional throwaway, name-constrained CA was the leading option; Plex-style certificates, a native phone app or a hosted UI over WebRTC need fees or a cloud service) must cost nothing and need no cloud service of ours. Moved from `engine/docs/vision.md` and the plan on 2026-12-15 (#38).
