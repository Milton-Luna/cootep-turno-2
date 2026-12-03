# Prueba en vivo: 100 registros a la vez

Registra 100 asociados al mismo tiempo en `POST /api/v1/auth/registro` y comprueba que no haya
fugas. Sigue el mismo enfoque de la prueba ATAM del taller: peticiones concurrentes, umbral de
aceptación y gráfica.

| Criterio | Cómo se comprueba |
| --- | --- |
| Umbral: al menos 80 % de registros aceptados | Respuestas 201 sobre el total (`--umbral 80`) |
| Ninguna petición perdida | Todas reciben respuesta HTTP |
| Ningún registro perdido ni duplicado | PostgreSQL guarda un usuario por cada 201 |
| Ningún correo perdido | El buzón de pruebas recibe un correo de verificación por cada 201 |
| Sin fuga de memoria | Tras un reposo, la memoria del backend crece menos de 64 MiB |

## Correr la prueba

Desde Git Bash, en la raíz de `cootep-turno`, con el sistema levantado:

```bash
pip install -r pruebas/carga/requirements.txt
docker compose -f infra/compose.apps.yml -f infra/compose.carga.yml up -d --wait backend-principal
python pruebas/carga/prueba_registro.py --limpiar
```

El segundo comando hace que el backend envíe los correos al buzón de pruebas
(`http://localhost:8525`) y no a Gmail. Sin él, la prueba se niega a correr para no mandar 100
correos reales. Al terminar, vuelva al correo normal:

```bash
docker compose -f infra/compose.apps.yml up -d --wait backend-principal
```

Opciones útiles: `--rondas 3` repite la carga para ver si la memoria se estabiliza,
`--latencia-max-ms 3000` exige además un tiempo máximo por registro y `--limpiar` borra al final
los usuarios `carga.*@pruebas.test`.

## Resultados

Cada corrida deja en `resultados/` un JSON con cada petición y la gráfica en PNG; `ultima.png` es
la más reciente. La presentación (`docs/sustentacion`) lee `ultima.json`, así que basta volver a
generarla después de la prueba.

Corrida del 2 de diciembre de 2026, 3 rondas de 100 registros simultáneos: 100 de 100 aceptados
en cada ronda, 100 usuarios en PostgreSQL y 100 correos por ronda, y la memoria del backend
volvió a 78–82 MiB después de cada ronda. La mediana de respuesta fue de 1,0 a 2,1 s porque cada
clave se protege con Argon2id y Node.js calcula 4 hashes a la vez.
