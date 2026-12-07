# Reorganizacion del repositorio para evolucionar el proyecto

## 1a. Evitar acoplamiento entre entregables y permitir trabajo en paralelo

El repositorio es hoy un monorepo con todos los microservicios .NET, el frontend web
(React) y la app movil (React Native) mezclados. Para separar responsabilidades sin
romper el proyecto de un dia para otro se adopta un enfoque en dos pasos:

- **Ahora (monorepo organizado por dominio):**
  - Un directorio por componente desplegable de forma independiente
    (`Services/Identity`, `Services/BookingService`, `Services/SpaceManagementService`,
    `Services/Audit`, `Services/ApiGateway`, `Shared`, `WebApp`, `MobileApp`).
  - **CODEOWNERS** por dominio: cada equipo revisa y aprueba su area, de modo que varias
    personas trabajan en paralelo sin pisarse y las PR exigen el revisor correcto.
  - **CI por rutas** (`paths-filter`): un cambio en un servicio solo dispara el build y las
    pruebas de ese servicio, no de todo el repo. Asi el acoplamiento de la CI desaparece.
  - Contratos de API y DTOs en `Shared`, versionados, para que los servicios dependan de un
    contrato estable y no del codigo interno de otro.

- **Objetivo (multi-repo por dominio):** cuando los equipos y los ciclos de vida diverjan,
  cada componente se mueve a su propio repositorio (`wsm-identity`, `wsm-booking`, ...), con
  sus permisos RBAC propios (critico para los datos sensibles) y una libreria compartida
  publicada como paquete. El paso intermedio (monorepo con CODEOWNERS + CI por rutas) permite
  llegar ahi sin un big-bang.

## 1b. Acelerar la preparacion de versiones

- **Desarrollo en linea principal (trunk):** rama `main` siempre estable; cada cambio entra
  por una rama corta y un Pull Request con la CI en verde.
- **Versionado semantico (SemVer) por componente** y **tags** `componente-vX.Y.Z`: cada
  release es una linea base coherente. Como cada componente se versiona y despliega por
  separado, preparar una version nueva de un servicio no obliga a reconstruir los demas.
- **Build once, promote:** el pipeline construye el artefacto una sola vez (imagen de
  contenedor firmada) y promociona el **mismo** artefacto por DEV / PRE / PRO, lo que elimina
  reconstrucciones y acelera la salida de versiones.
- **Ramas de release** solo para los componentes que lo necesiten (p. ej. validacion larga);
  el resto despliega desde `main`.
- **Automatizacion de la nota de version y el tag** (changelog a partir de los commits), para
  que publicar una version sea un paso del pipeline y no una tarea manual.
