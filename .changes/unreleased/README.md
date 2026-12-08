# Fragmentos sin publicar

Un archivo por cambio, con una línea en imperativo y el nombre empezando por el
tipo: `added-`, `changed-`, `deprecated-`, `removed-`, `fixed-`, `security-`.

```
.changes/unreleased/fixed-aviso-duplicado.md
```

`tools/changelog.sh prepare <version>` los junta en `CHANGELOG.md`, archiva el
expediente en `.changes/release-<version>.md` (ignorado por git) y deja la
carpeta vacía otra vez.
