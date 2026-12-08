<!-- SPDX-License-Identifier: MIT -->
# Changelog

## 0.2.0

Cambio de concepto: el token ya no se copia desde la bóveda, se emite.

- La integración pasa a consumir un **broker de rotación**: se autentica con un
  carnet de identidad de máquina, pide un token nuevo, lo aplica a la entrada de
  `ntfy` y confirma para que el broker revoque el anterior.
- Se dispara sola: primera pasada a los 90 segundos y comprobación cada 6 horas
  que rota cuando pasaron los días configurados (7 por defecto).
- Valida el token contra `/v1/account` **antes** de escribirlo, y publica un
  mensaje de prueba después de recargar la entrada.
- Si el token no sirve, anula la rotación; si la entrada no vuelve a cargar,
  restaura el valor anterior; si la revocación falla, deja un aviso reparable.
- Un intento a la vez: dos rotaciones simultáneas dejarían dos tokens válidos.
- Servicio `ntfy_infisical.rotar` con `forzar`, y evento `ntfy_infisical_rotado`.
- Se retira el modo anterior (leer el secreto de la bóveda con un service token).

## 0.1.0

Primera versión.

- Lee un secreto de Infisical con un service token acotado por ruta y lo escribe
  en el `data` de la entrada de la integración `ntfy`, con `async_update_entry`.
- La escritura ocurre en proceso: la integración no necesita ninguna credencial
  de Home Assistant y no llama a su API.
- Escribe solo si el valor cambió; después recarga únicamente la entrada destino y
  espera a que vuelva a `LOADED`.
- Si la entrada no vuelve a cargar, restaura el valor anterior antes de fallar.
- Si la bóveda no responde, la entrada conserva su credencial y queda un aviso
  reparable en la interfaz.
- Alta y reconfiguración por interfaz, con el token del servicio como campo de
  contraseña; se puede reconfigurar por API para automatizarlo.
- Servicio `ntfy_infisical.aplicar` y evento `ntfy_infisical_aplicado`.
- Se carga después de un almacén que cifre `config_entries` (`after_dependencies`)
  y reintenta con `ConfigEntryNotReady` si la entrada todavía trae el sobre.
