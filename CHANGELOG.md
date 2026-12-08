<!-- SPDX-License-Identifier: MIT -->
# Changelog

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
