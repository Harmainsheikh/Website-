# J.A.R.V.I.S. — Personal AI Workspace

An installable, mobile-friendly, offline-first web dashboard starter.

## Included now
- Futuristic dark interface and responsive navigation
- Browser-local memory vault and study task list
- Browser speech recognition when supported and microphone permission is granted
- Research search launcher (opens Google Search; it does not verify results)
- Story scene-outline template (planning only, not video rendering)
- Basic offline shell caching through a service worker
- GitHub Actions workflow for GitHub Pages deployment

## Important current limitations
This is a frontend starter, not a full autonomous AI assistant. No LLM/API is connected. Memory is local to one browser/device and is not synchronized. Research is opened in a new tab. No YouTube/Instagram OAuth, comments, publishing, background agent, PC bridge, 3D rendering or cinematic video engine is included. No important action is published automatically.

## Deploy
The GitHub Actions workflow in `.github/workflows/pages.yml` deploys the repository root to GitHub Pages. In repository Settings → Pages, choose **GitHub Actions** as the build and deployment source if Pages is not already configured. After the workflow succeeds, GitHub shows the live Pages URL in the workflow deployment.

## Next engineering milestones
1. Add a secure backend and connect a model provider or a local model runtime.
2. Add authenticated cross-device memory and encrypted secret storage.
3. Add speech-to-text and text-to-speech services with explicit permissions.
4. Add official YouTube/Instagram OAuth integrations and approval gates.
5. Add a PC rendering worker using Blender and FFmpeg; mobile browser remains the controller.
6. Add automated tests, security review and release packaging.

Free, unlimited, high-quality generative video is not guaranteed; local rendering depends on available hardware.
