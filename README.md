# ntfy · rotación por broker

Integración de Home Assistant que mantiene al día la credencial de **ntfy** de la
integración oficial, pidiéndole una nueva a un **broker de rotación** en vez de
guardarla en un gestor de secretos.

No publica, no suscribe y no reemplaza a la integración `ntfy`: su único trabajo
es que el token de la entrada de ntfy sea siempre uno vigente, y que el anterior
quede revocado.

## Qué problema resuelve

La integración `ntfy` guarda su credencial en el `data` de su entrada de
configuración y no puede leerla de ningún otro lado. Si la bóveda guarda una
**copia** de ese token, cualquier rotación deja a Home Assistant con un token
muerto y las notificaciones se caen sin avisar.

Esta integración invierte eso: el token no se copia, se **emite**. Home Assistant
demuestra quién es con un carnet de identidad de máquina, el broker crea un token
nuevo, la integración lo aplica y recién entonces el broker revoca el anterior.

## Cómo funciona

```
arranque + cada N días ─┐
servicio rotar ─────────┴→  login con el carnet                  → jwt
                            POST /rotar {jwt}                    → token nuevo
                            GET  {ntfy}/v1/account               → ¿sirve?
                            async_update_entry en la entrada ntfy  (se guarda cifrado si safe_store está)
                            recarga SOLO la entrada de ntfy y espera a LOADED
                            publica un mensaje de prueba al canal elegido
                            POST /confirmar {ok:true}            → el broker revoca el anterior
```

- **Si el token nuevo no sirve**, se anula la rotación y la entrada conserva el
  que tenía: las notificaciones no se interrumpen.
- **Si la entrada no vuelve a cargar**, restaura el valor anterior y anula.
- **Si la revocación falla**, el token nuevo ya está en uso y deja un aviso
  reparable: quedó una credencial vieja viva y hay que revocarla a mano.
- **Si el broker o Infisical no responden**, no se toca nada y queda un aviso.

Un intento a la vez: dos rotaciones simultáneas dejarían dos tokens válidos.

## Instalación

HACS/Marketplace → repositorio personalizado →
`https://github.com/maurorosero/ntfy-infisical` → instalar → reiniciar Home Assistant.

## Configuración

Ajustes → Dispositivos y servicios → Añadir integración → **ntfy rotación**.

| Campo | Qué es |
|---|---|
| URL de Infisical | `https://secure.rosero.one` |
| URL del broker | `http://10.8.1.3:8099` |
| Identidad de máquina | nombre de la identidad, solo para el título y los avisos |
| Client ID | el de la identidad de máquina |
| Client secret | el del carnet, campo de contraseña |
| Entrada de ntfy | la entrada de la integración `ntfy` que se alimenta |
| URL de ntfy | se propone sola desde la entrada elegida |
| Rotar cada (días) | 7 por defecto |
| Canal de la publicación de prueba | `mrhome` por defecto |
| Verificar el certificado | dejar activo salvo certificado propio sin CA |

El carnet se guarda en el `data` de la entrada. Con `safe_store` instalado se
cifra con el resto; la integración declara `after_dependencies: [safe_store]` para
que las entradas ya estén descifradas cuando las lee.

### Rotar el carnet

Reconfigurar la integración y pegar el nuevo client secret. El campo se puede
dejar vacío para conservar el actual. También se puede hacer por API:

```
POST /api/config/config_entries/flow                {handler: ntfy_infisical, entry_id: …}
POST /api/config/config_entries/flow/<flow_id>      {client_secret: "…"}
```

## Servicio

`ntfy_infisical.rotar` — rota en todas las entradas configuradas. Con
`forzar: false` respeta los días; por defecto fuerza, que es lo que se quiere
cuando una credencial se comprometió.

Evento emitido: `ntfy_infisical_rotado` con `entry_id`, `rotacion` y `revocado`.

## Seguridad

- El broker nunca devuelve el token anterior y la integración no lo pide.
- La identidad de máquina **no tiene proyectos asignados**: solo sirve para
  probar «soy este host» y pedir la rotación.
- El broker solo acepta pedidos desde las IPs de su lista.
- La integración nunca escribe credenciales en el registro (solo el prefijo).

## Límites conocidos

- Solo alimenta entradas de la integración `ntfy`.
- Necesita que el broker esté en línea; sin broker no hay rotación, pero la
  credencial vigente sigue funcionando.
- El cifrado en reposo del carnet depende de tener un almacén que cifre
  `config_entries` (por ejemplo `safe_store`).

## Licencia

MIT.
