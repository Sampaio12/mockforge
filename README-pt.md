# MockForge

**Servidor de APIs mock e ferramenta de testes de contrato em Python puro — zero dependências.**

Times de frontend e mobile esperam o backend; QA espera o ambiente de homologação. O MockForge elimina a espera: descreva a API que você *gostaria* que existisse em um único JSON, sirva respostas realistas em milissegundos, simule latência e falhas, registre cada requisição e trave o comportamento com testes de contrato que rodam no CI.

> 🇬🇧 English version: [README.md](README.md)

## Recursos

- **Roteamento** com parâmetros (`/users/{id}`), wildcard (`*`), e semântica correta de `404`/`405`
- **Templates** nas respostas: `{{params.id}}`, `{{query.q}}`, `{{headers.x_token}}`, `{{body.name}}`, `{{now}}`, `{{uuid}}`, `{{random_int}}`
- **Mocks condicionais** com `match_body`
- **Caos controlado**: `delay_ms` (latência) e `fail_rate`/`fail_status` (injeção de falhas)
- **Journal de requisições** em `GET /__mockforge/requests`, com persistência opcional em JSONL
- **Testes de contrato**: status, subconjunto do JSON e schema por caso; sai com código `1` se algo falhar
- **Validador de schema** (subconjunto de JSON Schema) sem dependências
- **CORS** ligado por padrão para o frontend chamar o mock direto do navegador

## Início rápido

```bash
python -m mockforge init
python -m mockforge validate mockforge.json
python -m mockforge serve examples/store-api.json
curl http://127.0.0.1:8080/products/7
python -m mockforge test examples/store-contract.json   # com o mock rodando
```

## Testes do projeto

```bash
python -m unittest discover -s tests -v
```

## Segurança

Ferramenta **local de desenvolvimento**: escuta em `127.0.0.1` por padrão e só traz dados de exemplo. Nunca coloque credenciais reais nem payloads de produção em configs versionadas.

## Licença

MIT — © Marcelo Sampaio. Veja [LICENSE](LICENSE).
