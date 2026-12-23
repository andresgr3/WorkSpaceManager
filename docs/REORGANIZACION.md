# Reorganización del repositorio para evolucionar el proyecto

## 1a. Evitar el acoplamiento entre entregables y trabajar en paralelo

El repositorio es un monorepo con cinco microservicios .NET, una capa `Shared`, una web en
React y una app móvil en React Native. Se separan responsabilidades en dos pasos.

### Ahora: monorepo organizado por dominio (implementado)

| Mecanismo | Dónde | Efecto |
|---|---|---|
| Un directorio por entregable desplegable | `src/Services/*`, `src/Shared`, `src/WebApp`, `src/MobileApp`, `tests/*` | Límites claros entre componentes |
| Propiedad por dominio | `.github/CODEOWNERS` | Cada PR pide la revisión del responsable del área |
| CI por servicio | `ci.yml` (`dorny/paths-filter`) | Un cambio en un servicio solo construye, prueba y empaqueta **ese** servicio; un cambio en `Shared` reconstruye todos |
| Imagen y versión por servicio | `Dockerfile`, `ci.yml`, `release.yml` | Cada servicio se publica y versiona por separado |
| Contratos compartidos | `src/Shared/DTOs`, `src/Shared/Common` | Los servicios dependen de contratos, no del código interno de otros |

### Objetivo: polirepo por dominio (propuesta)

Cuando los equipos y los ciclos de vida diverjan, cada servicio pasa a su propio repositorio
(`wsm-identity`, `wsm-booking`, ...) con permisos propios, y `Shared` se publica como paquete
NuGet versionado. Como la CI, las imágenes y las versiones ya son por servicio, la migración no
obliga a rehacer la automatización.

## 1b. Acelerar la preparación de versiones (implementado)

- **Trunk-based development**: `master` siempre desplegable. Los cambios entran por ramas cortas y
  PR que deben pasar la CI (`ci-ok`) y la revisión del code owner. Las PR se integran con merge
  commit para conservar la trazabilidad, que también usa el lead time de DORA.
- **Build once, promote**: la CI construye **una vez** la imagen de cada servicio afectado
  (`ghcr.io/<owner>/wsm-<servicio>:sha-<commit>`). `deploy.yml` la promociona a `production`
  retiquetando la misma imagen, sin recompilar, y guarda la anterior como `previous` para el
  rollback.
- **Versionado semántico por componente**: un tag `<servicio>-vX.Y.Z` (por ejemplo
  `bookingservice-v1.1.0`) lanza `release.yml`, que etiqueta la imagen con la versión y crea la
  GitHub Release con las notas generadas a partir de las PR desde la versión anterior **de ese
  servicio**.
- **Dependabot** (NuGet, npm y GitHub Actions) propone actualizaciones semanales como PR, que
  pasan por la misma CI.
