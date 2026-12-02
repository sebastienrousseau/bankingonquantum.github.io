# worker

The Worker script deployed with the static site in `docs/`
(see `wrangler.jsonc`). Static assets serve every path except
`/404` and `/404/`, which run `notFound.js` first so the 404 page
is answered with a 404 status rather than a 200.
