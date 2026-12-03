# Confirmación de correo

Estado: **preparada y apagada** (DEC-05, tarea 3.7). No se activa en el panel.

## Qué hay en el código

- `CONFIRMAR_CORREO=1` y `NEXT_PUBLIC_CONFIRMAR_CORREO=1` muestran el reenvío.
- `POST /api/auth/reenviar` llama a `auth.resend` solo si `CONFIRMAR_CORREO=1`. Si no, responde 409.
- Con las variables ausentes, crear cuenta no pide un enlace y no ofrece reenvío.

## Plantilla

Asunto: Confirma tu correo de Pluma Académica

> Hola. Para entrar a Pluma Académica confirma este correo de la Universidad del Pacífico. Si no creaste la cuenta, ignora este mensaje.

El SMTP (host, puerto, usuario y remitente) se configura en Authentication → SMTP del proyecto Supabase. Esas claves no van en git. Las casillas están vacías en `chat-ia/.env.example`.

## Cuándo hay que activarla

Antes de cualquier función nueva que dé al docente textos o datos de un alumno, más allá de la sala de la demo (DEC-16). El auditor rechaza esa función si la confirmación sigue apagada.
