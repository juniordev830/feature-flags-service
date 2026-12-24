# Histórico de versões

## 0.1.0 — candidato local

- Correção de dependências de execução: Tomcat 11.0.30 (inclui correções de segurança publicadas em dezembro de 2026), SnakeYAML 2.7 (remoção de mecanismos de construção inseguros). CI verifica versões reais dentro do JAR.
- API de leitura e administração em loopback, token administrativo e rollout determinístico.
- Snapshots paginados, validação/prévia, importação condicional e limite de catálogo.
- JAR executável, verificação de reprodução no mesmo ambiente e inventário de dependências/avisos reais.

Estado em memória, sem persistência automática, múltiplas instâncias, isolamento
multiusuário ou exposição pública. Redistribuição comercial exige revisão
dos direitos das bibliotecas e auditoria de segurança das versões exatas.
