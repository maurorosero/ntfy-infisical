# Seguridad

## Credenciales

La integración guarda la URL, el proyecto, la ruta, el nombre del secreto y el
token del servicio en la entrada de configuración de Home Assistant. No lee
archivos de `.storage` ni escribe credenciales en el registro.

Si tu instalación cifra `config_entries` en reposo (por ejemplo con `safe_store`),
el token del servicio se cifra con el resto.

## Alcance del token del servicio

El token de Infisical debe ser:

- **de solo lectura**;
- **acotado por ruta** a la carpeta donde vive el secreto (p. ej. `/HA01`).

El scope del token es lo que limita el acceso: pedir otra ruta no devuelve error,
devuelve el contenido del scope. Un token con scope en la raíz del proyecto lee
las credenciales de todos los usuarios.

## Qué escribe

Solo el campo `token` del `data` de la entrada de la integración `ntfy` que se
elige en el formulario. No toca otras entradas, no publica y no revoca nada en el
servidor de ntfy.

## Cómo reportar

Abrí un issue privado en GitHub o escribí a mauro@rosero.one. No publiques tokens,
rutas internas ni capturas con datos de la bóveda.
