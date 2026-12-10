# Métricas DORA — WorkSpaceManager

Definición de cómo se obtiene cada una de las cuatro métricas DORA sobre este
repositorio, apoyándose en los eventos que ya generan GitHub Actions y la API de
GitHub, más un servicio de ticketing para los incidentes.

## Modelo de datos (fuentes de eventos)

Todas las métricas se derivan de tres fuentes, sin instrumentación manual:

- **GitHub Deployments API**: cada despliegue a producción crea un objeto
  `deployment` con `environment: production`, el `sha` desplegado y su
  `created_at`. Los `deployment_status` (`success`, `failure`) marcan el
  resultado.
- **GitHub Actions / commits**: marca de tiempo del primer commit de cada cambio
  y del run que despliega ese `sha`.
- **Ticketing** (incidencias): cada caída abre un ticket con hora de alerta y hora
  de restauración.

## a. Frecuencia de despliegue (Deployment Frequency)

Número de despliegues con `deployment_status = success` y
`environment = production` por semana o por mes.

- **Obtención**: consulta a la Deployments API filtrando por entorno `production`
  y estado `success`, agrupando por semana/mes según `created_at`.
- **Origen del evento**: el job de despliegue del pipeline registra un
  `deployment` por cada liberación a producción; no hay que contar a mano.

## b. Lead Time for Changes

Tiempo desde el **primer commit** de un cambio hasta que ese código **opera en
producción**.

- **Obtención**: por cada `sha` desplegado a producción, se toma la fecha del
  primer commit del conjunto de cambios (primer commit del PR o rama) desde el
  historial de git, y la fecha del `deployment` de producción de ese `sha`. El
  lead time es la diferencia entre ambas.
- **Agregación**: mediana de los lead times de los despliegues del periodo (la
  mediana evita que un cambio muy antiguo distorsione el valor).

## c. Change Failure Rate (CFR)

Porcentaje de despliegues a producción que provocaron un fallo crítico o
requirieron corrección urgente (hotfix o rollback).

- **Mecanismo de registro**: un despliegue se marca como fallido si (1) su
  `deployment_status` es `failure`, (2) va seguido de un despliegue de
  **rollback** (etiqueta/entorno `rollback`), o (3) existe un PR o commit de
  **hotfix** asociado a ese `sha`. El pipeline etiqueta estos casos (`rollback`,
  `hotfix`) para que queden registrados.
- **Cálculo**: `despliegues_fallidos / despliegues_totales` del periodo.

## d. Mean Time to Recovery (MTTR)

Tiempo medio desde la **alerta inicial** de una caída hasta la **restauración
completa** del servicio.

- **Mecanismo**: la monitorización abre automáticamente un **ticket de
  incidencia** (servicio de ticketing) con la hora de la alerta; el ticket se
  cierra, o se registra el despliegue de recuperación, cuando el servicio vuelve
  a estar operativo.
- **Cálculo**: media de (`hora_restauración − hora_alerta`) de los incidentes del
  periodo.

## Implementación y cuadro de mando

Las cuatro métricas se recopilan de forma automática integrando:

- **GitHub** (Deployments API, Actions, commits/PR) como origen de despliegues y
  cambios.
- **Servicio de ticketing** (p. ej. incidencias de GitHub o un ticketing en el
  contenedor) como origen de los incidentes para el MTTR y como soporte de los
  hotfix/rollback del CFR.
- Un **recolector** que consulta estas fuentes y publica las cuatro métricas en un
  panel (dashboard), de modo que el seguimiento no dependa de registros manuales.
