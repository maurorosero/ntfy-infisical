# ntfy Infisical

Integración de Home Assistant que mantiene al día la credencial de **ntfy** con
la que está configurada la integración oficial, leyéndola de **Infisical**.

No publica, no suscribe y no reemplaza a la integración `ntfy`: su único trabajo
es que el token de la entrada de ntfy sea siempre el que dice la bóveda.

## Qué problema resuelve

La integración `ntfy` de Home Assistant guarda su credencial en el `data` de su
entrada de configuración y no tiene forma de leerla de un gestor de secretos. Eso
deja dos opciones cuando el token cambia: pegarlo a mano por la interfaz, o
recrear la entrada.

Esta integración agrega una tercera: lee el secreto de Infisical y lo escribe en
la entrada de ntfy **en proceso**, sin pasar por la API de Home Assistant y sin
necesitar ninguna credencial de Home Assistant.

## Cómo funciona

```
arranque de HA  ─┐
servicio aplicar ─┴→  lee el secreto de la bóveda con el service token
                      compara con el token que ya tiene la entrada de ntfy
                      si cambió → async_update_entry  (se guarda cifrado si safe_store está)
                                  recarga SOLO la entrada de ntfy
                                  espera a que vuelva a LOADED
                      si no vuelve → restaura el valor anterior y deja un aviso
```

- **Si la bóveda no responde**, la entrada conserva su credencial: las
  notificaciones siguen y queda un aviso reparable en la interfaz.
- **Si el secreto no tiene forma de credencial de ntfy** (`tk_…`), no se escribe.
- **Si la entrada no vuelve a cargar** con el valor nuevo, se restaura el anterior
  antes de terminar.

## Instalación

HACS → Integraciones → repositorio personalizado →
`https://github.com/maurorosero/ntfy-infisical` → instalar → reiniciar Home Assistant.

## Configuración

Ajustes → Dispositivos y servicios → Añadir integración → **ntfy Infisical**.

| Campo | Qué es |
|---|---|
| URL de Infisical | `https://secure.rosero.one` |
| Proyecto | id del proyecto donde vive el secreto |
| Entorno | `prod` |
| Ruta del secreto | carpeta del secreto, p. ej. `/HA01` |
| Nombre del secreto | p. ej. `NTFY_HA01_TOKEN` |
| Token del servicio | token `st.…`, de **solo lectura** y acotado a esa ruta |
| Entrada de ntfy | la entrada de la integración `ntfy` que se va a alimentar |
| Verificar el certificado | dejar activo salvo certificado propio sin CA |

El token del servicio se guarda en el `data` de la entrada. Si tenés `safe_store`
instalado, se cifra con el resto.

### Rotar el token del servicio

Reconfigurar la integración y pegar el nuevo. El campo se puede dejar vacío para
conservar el actual. También se puede hacer por API:

```
POST /api/config/config_entries/flow                {handler: ntfy_infisical, entry_id: …}
POST /api/config/config_entries/flow/<flow_id>      {service_token: "st.…"}
```

## Servicio

`ntfy_infisical.aplicar` — lee la bóveda y aplica el valor aunque ya coincida.
Útil después de rotar el token en el servidor de ntfy.

Evento emitido: `ntfy_infisical_aplicado` con `entry_id` y `cambiada`.

## Seguridad

- El service token debe estar **acotado por ruta** y ser de **solo lectura**. El
  scope del token es lo que limita: pedir otra ruta no da error, devuelve el
  contenido del scope.
- La integración nunca escribe credenciales en el registro.
- El token de ntfy se escribe en la entrada destino; su cifrado en reposo depende
  de que tengas un almacén que cifre `config_entries` (por ejemplo `safe_store`).

## Límites conocidos

- Solo alimenta entradas de la integración `ntfy`. No sirve para otras.
- No revoca credenciales viejas: eso se hace en el servidor de ntfy.
- No verifica publicando: comprueba que la entrada quedó cargada. Un envío real de
  prueba es decisión de quien opera.

## Licencia

MIT.
