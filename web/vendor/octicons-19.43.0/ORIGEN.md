# Origen del ícono de GitHub (Octicons 19.43.0)

El ícono del enlace al repositorio, en el pie del sitio, es `mark-github-16` de Octicons, el
juego de íconos de GitHub. Estos dos archivos vienen del paquete oficial de npm y se versionan
tal como vienen, sin renombrarlos ni editarlos. La licencia es MIT, en `LICENSE`.

`index.html` no carga este SVG: copia su único `<path>`, sin cambiarlo, en el `<svg>` del enlace,
para que el ícono tome el color del enlace (`currentColor`). El archivo queda aquí como la
referencia de ese trazo.

- **Paquete:** `https://registry.npmjs.org/@primer/octicons/-/octicons-19.43.0.tgz`
- **Integridad del tarball** (`dist.integrity` en `https://registry.npmjs.org/@primer/octicons/19.43.0`,
  que coincide con el sha512 calculado sobre el tarball descargado):
  `sha512-sOFYFCvZm6Nk7SgjfGk801rWIN2XzwsbDrDLzJcQi+YeeFBWMCgEX9OPJc7/9HDYAUF3LeYiAFgXFDWeiPl1kA==`
- **Descarga:** 2026-11-29T09:03:30Z, en un directorio temporal fuera del repositorio. Del tarball
  se extrajeron solo estos dos archivos, y no se ejecutó nada de lo que trae.

| Archivo | En el tarball | Bytes | SHA-256 |
|---|---|---|---|
| `mark-github-16.svg` | `package/build/svg/mark-github-16.svg` | 822 | `7421820090b50ac79d7c2bf7c951a433d7098a8a9c474809207bdd45f62d9d46` |
| `LICENSE` | `package/LICENSE` | 1068 | `da259c8bd0de62713ccdcf88910aebca810644f98c2c912bad814fc79ea778df` |

Para comprobarlo, con el tarball descargado en otra carpeta:

```
tar -xzf octicons-19.43.0.tgz package/build/svg/mark-github-16.svg package/LICENSE
sha256sum package/build/svg/mark-github-16.svg package/LICENSE
```

El logo de GitHub es una marca de GitHub, Inc.: la licencia MIT cubre el archivo, no la marca.
Aquí solo señala el enlace al repositorio del proyecto en GitHub.
