# Histórico de versões

## 0.1.0 — candidato local

- Correção de dependências de execução: Tomcat 11.0.30 (inclui correções de segurança publicadas em dezembro de 2026), SnakeYAML 2.7 (remoção de mecanismos de construção inseguros). CI verifica versões reais dentro do JAR.
- API de leitura e administração em loopback, token administrativo e rollout determinístico.
- Snapshots paginados, validação/prévia, importação condicional e limite de catálogo.
- JAR executável, verificação de reprodução no mesmo ambiente e inventário de dependências/avisos reais.

- Complementos de avisos de versões exatas JSpecify, SnakeYAML, Logback e Spring Boot loader.
- Inventário conserva avisos prefixados (Jackson), identifica o loader externo
  por hash de seus membros e inclui fontes correspondentes EPL-2.0 e schemas
  editáveis CDDL/EPL/Apache de Tomcat. Veja condições e limites de distribuição.
- Benchmark reproduzível do JAR local com dados sintéticos e 100/1.000/10.000 flags.

Estado em memória, sem persistência automática, múltiplas instâncias, isolamento
multiusuário ou exposição pública. Redistribuição exige preservar licenças, atribuições, fontes correspondentes
e demais condições da versão exata. Não há publicação externa.
