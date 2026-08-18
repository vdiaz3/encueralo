# Despliegue

Dos piezas independientes: la **web/API** (DO App Platform) y el **worker de
GPU** (RunPod). Se despliegan por separado.

---

## Antes de empezar — token de DO con scope limitado

NO uses un token con todos los privilegios para automatizar. En DO:
`API -> Tokens -> Generate New Token`, con **scopes acotados**:

- `app` (read + write)   → App Platform
- `spaces` (read + write) → crear/usar el bucket
- registry si lo usas

Guárdalo como variable local solo mientras despliegas y luego rótalo.

---

## Pieza 1 — Web/API en DO App Platform

Requiere el código en un repo de GitHub (App Platform construye desde ahí).

1. Sube este proyecto a GitHub y conéctalo en `.do/app.yaml`
   (campo `github.repo`).
2. Crea el bucket de Spaces y una key (Spaces -> Manage Keys).
3. Deploy:
   ```
   doctl apps create --spec .do/app.yaml
   ```
4. En el panel de DO -> tu app -> Settings -> Environment Variables,
   pega los VALORES de los secretos (`SPACES_*`, `RUNPOD_*`). Nunca en git.
5. DO te da una URL `*.ondigitalocean.app`. Pruébala.

### ⚠️ Persistencia de la base de datos

App Platform tiene disco **efímero**: el SQLite (`/data/app.db`) se borra en
cada deploy/restart. Los jobs son transitorios (no importa), PERO el
`consent_log` es tu evidencia legal y **debe sobrevivir**. Antes de producción:

- Opción A (recomendada): DO Managed PostgreSQL para `consent_log`
  (migración pequeña, solo esa tabla).
- Opción B: escribir cada consentimiento a un bucket append-only de Spaces.

No lances a público con el consent_log en SQLite efímero.

---

## Pieza 2 — Worker de GPU en RunPod

Ver `runpod/README.md`. Resumen:

1. `python scripts/prepare_videos.py`  (sube los clips 720p a Spaces)
2. `docker build -f runpod/Dockerfile -t TU_USUARIO/cueros-worker:v1 .`
3. `docker push TU_USUARIO/cueros-worker:v1`
4. Crear el endpoint serverless en runpod.io con esa imagen.
5. Pegar `RUNPOD_ENDPOINT_ID` en las env vars de la app en DO.

---

## Pieza 3 — Dominio en Cloudflare

Dominio: **cueros.app** (registrado y con los nameservers apuntando a Cloudflare).
Una vez tengas la URL `*.ondigitalocean.app`:

1. En DO App Platform -> Settings -> Domains -> añade `cueros.app`.
   DO te dará un registro **CNAME** (o ALIAS) objetivo.
2. En Cloudflare -> DNS de cueros.app:
   - `CNAME  @    ->  <tu-app>.ondigitalocean.app`  (o el target que dé DO)
   - `CNAME  www  ->  <tu-app>.ondigitalocean.app`
   - Proxy (nube naranja) **activado** para tener SSL de Cloudflare + WAF.
3. SSL/TLS mode en Cloudflare: **Full (strict)**.

### Datos de Cloudflare que necesitaré si automatizamos el DNS
(por ahora placeholders; pásamelos cuando lleguemos a este paso)

- `CLOUDFLARE_API_TOKEN`  (token con permiso *Zone.DNS: Edit* SOLO de esta zona)
- `CLOUDFLARE_ZONE_ID`    (Overview del dominio en Cloudflare, columna derecha)
- Dominio final
