# Vercel License Server

Servidor de licenca adaptado para Vercel.

## O que muda

- Nao usa `licenses.json`
- Usa Postgres
- Mantem vinculo `key -> 1 HWID`
- Continua respondendo no formato esperado pelo cliente atual

## Endpoints

- `GET /api/health`
- `POST /api/validate`

## Variaveis de ambiente

- `DATABASE_URL`
- `LICENSE_PRIVATE_KEY_PEM_B64`

Para gerar `LICENSE_PRIVATE_KEY_PEM_B64`:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("license_server\\private_key.pem"))
```

## Banco

Rode o arquivo [schema.sql](./schema.sql) no seu Postgres.

## Deploy

```bash
vercel
```

Depois, a URL de validacao fica assim:

```text
https://SEU-PROJETO.vercel.app/api/validate
```

## Cliente

Ajuste `license_backend.validate_url` para apontar para a URL acima.
