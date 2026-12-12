# Vendored files

These files are copied unchanged, at exact versions, so the application needs
no network and no build step. The source map comments at the end of the Preact
files point to files that are not included.

| File | Package | Version | License | Source | SHA-256 |
|---|---|---|---|---|---|
| `vendor/preact.module.js` | preact | 10.24.3 | MIT | https://cdn.jsdelivr.net/npm/preact@10.24.3/dist/preact.module.js | `9ba8bb591b0c9a72132ff65a76e69c5a4e49cf71721b47b659f3243658bde05b` |
| `vendor/hooks.module.js` | preact (hooks) | 10.24.3 | MIT | https://cdn.jsdelivr.net/npm/preact@10.24.3/hooks/dist/hooks.module.js | `896fc8e546b96c3fca29743b493293820ad4e76396fd36ff05f18a52eaf303e1` |
| `vendor/htm.module.js` | htm | 3.1.1 | Apache-2.0 | https://cdn.jsdelivr.net/npm/htm@3.1.1/dist/htm.module.js | `ab33dd3f38059b9be4d5f5350128eefb2356639c4e0bbe9d9e8b3ba75847e9e4` |
| `fonts/cinzel-latin-400-normal.woff2` | @fontsource/cinzel | 5.1.0 | SIL OFL 1.1 | https://cdn.jsdelivr.net/npm/@fontsource/cinzel@5.1.0/files/cinzel-latin-400-normal.woff2 | `29bffc887e1a255b1bd9f3f6ebf9fc4558bac2eeffa134e503bb25a29cd8b9f0` |
| `fonts/cinzel-latin-700-normal.woff2` | @fontsource/cinzel | 5.1.0 | SIL OFL 1.1 | https://cdn.jsdelivr.net/npm/@fontsource/cinzel@5.1.0/files/cinzel-latin-700-normal.woff2 | `f763485b99e209a68b3242ffd83cdf30805fec91a112c8928c4f2e08daa962e2` |
| `fonts/eb-garamond-latin-400-italic.woff2` | @fontsource/eb-garamond | 5.1.0 | SIL OFL 1.1 | https://cdn.jsdelivr.net/npm/@fontsource/eb-garamond@5.1.0/files/eb-garamond-latin-400-italic.woff2 | `fbb1d11c23b78d327b1971b49cbeb1c44aa6de01f912ccbb1017c228d2d0bb46` |
| `fonts/eb-garamond-latin-400-normal.woff2` | @fontsource/eb-garamond | 5.1.0 | SIL OFL 1.1 | https://cdn.jsdelivr.net/npm/@fontsource/eb-garamond@5.1.0/files/eb-garamond-latin-400-normal.woff2 | `562fb60b9d94f089e2e35c61b86e4c5c135bb96cb814d5e7b32b60427f10a0f6` |
| `fonts/eb-garamond-latin-600-normal.woff2` | @fontsource/eb-garamond | 5.1.0 | SIL OFL 1.1 | https://cdn.jsdelivr.net/npm/@fontsource/eb-garamond@5.1.0/files/eb-garamond-latin-600-normal.woff2 | `ef28031b8b7e57e1fe3e98080543a634eed630f2013b31a9f736aa1a4dcda6ad` |

`hooks.module.js` imports the bare name `preact`; `index.html` maps it to
`preact.module.js` with an import map. The fonts are the Latin subsets of
Cinzel (copyright 2020 The Cinzel Project Authors) and EB Garamond (copyright
the EB Garamond Project Authors), both under the SIL Open Font License,
Version 1.1.

To update a file, replace it and update its row in the same change.
