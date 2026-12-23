# Métricas DORA — WorkSpaceManager

Cómo se obtienen las cuatro métricas DORA en este repositorio. Todo se calcula de forma
automática a partir de eventos que ya genera el proceso de entrega; no hay registros manuales.

- **Colector**: [`.github/scripts/dora.py`](../.github/scripts/dora.py), probado con
  [`test_dora.py`](../.github/scripts/test_dora.py) y ejecutado por
  [`dora.yml`](../.github/workflows/dora.yml) tras cada despliegue, cada lunes y bajo demanda.
- **Salida**: resumen del run, artefacto `dora-metrics` (`dora.json` + `dora.md`) y la issue
  **DORA dashboard**, que se actualiza en cada ejecución y hace de panel.
- **Ventana**: últimos 30 días (configurable con `window_days`).

## Fuentes de eventos

| Fuente | Quién la genera | Qué aporta |
|---|---|---|
| Deployments API (`environment=production`, `task=promote`) | `deploy.yml` | Cada despliegue, su commit (`sha`) y su estado final (`success` / `failure`) |
| Historial de git (compare API) | Commits de las PR integradas | Fecha del **primer** commit de cada cambio |
| Etiquetas `hotfix` / `rollback` en las PR | Quien abre la PR (plantilla de PR) | Correcciones urgentes de un despliegue anterior |
| Issues con etiqueta `incident` (ticketing) | `deploy.yml` (automático) o la plantilla `incident.yml` | Hora de la alerta y hora de restauración |

## a. Frecuencia de despliegue

Número de despliegues a producción con estado `success` en la ventana, y su media por semana.

- `deploy.yml` solo se ejecuta cuando la CI de `master` termina en verde y registra **un**
  deployment por ejecución (`task=promote`). El filtro por `task` excluye otros deployments
  (por ejemplo, los que GitHub crea automáticamente al usar `environment:` en un job).

## b. Lead Time for Changes

Tiempo desde el **primer commit** de un cambio hasta que **opera en producción**.

- Para cada despliegue correcto se toman los commits entre el despliegue correcto anterior y
  este (`compare/<sha anterior>...<sha>`); el inicio es la fecha del commit más antiguo de ese
  conjunto. Las PR se integran con *merge commit* para conservar los commits originales.
- El final es la hora del estado `success` del deployment, es decir, después del smoke test.
- **Agregación**: mediana en minutos (y media como referencia). La mediana evita que un cambio
  muy antiguo distorsione el valor.

## c. Change Failure Rate (CFR)

Porcentaje de despliegues a producción que fallaron o necesitaron una corrección urgente.

Un despliegue cuenta como fallido si:

1. su estado final es `failure` o `error`: el smoke test falló y `deploy.yml` hizo **rollback
   automático**; o
2. el siguiente despliegue contiene una PR con etiqueta **`hotfix`** o **`rollback`**.

**Cálculo**: `fallidos / despliegues terminados` de la ventana.

## d. Mean Time to Recovery (MTTR)

Tiempo desde la **alerta inicial** hasta la **restauración completa** del servicio.

- **Alerta**: cuando el smoke test de producción falla, `deploy.yml` abre una incidencia
  (`incident`, `auto-detected`, `rollback`) con la hora de la alerta en el cuerpo. También se
  pueden abrir a mano con la plantilla `incident.yml`, que pide la hora de la alerta.
- **Restauración**: el siguiente despliegue verificado cierra automáticamente las incidencias
  `auto-detected` abiertas. Las incidencias manuales se cierran al restaurar el servicio.
- **Cálculo**: `fecha de cierre − hora de la alerta` (campo de la plantilla; si falta, la
  apertura del ticket). Mediana y media en minutos.

## Niveles de rendimiento

El colector clasifica cada métrica según los umbrales del informe *State of DevOps* (DORA):

| Métrica | Elite | High | Medium | Low |
|---|---|---|---|---|
| Frecuencia | ≥ 7/semana | ≥ 1/semana | ≥ 1/mes | < 1/mes |
| Lead time | < 1 día | < 1 semana | < 1 mes | ≥ 1 mes |
| CFR | ≤ 5 % | ≤ 10 % | ≤ 15 % | > 15 % |
| MTTR | < 1 h | < 1 día | < 1 semana | ≥ 1 semana |
