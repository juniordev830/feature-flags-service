# Engenharia reversa e estudo — Feature Flags Service

## Objetivo e fluxo

Controle de flags e seleção gradual em serviço Spring Boot. FlagController expõe as operações e mantém as flags em memória. RolloutPolicy decide a inclusão gradual, enquanto FlagAuditLog registra eventos.

**Tecnologias identificadas** · Java.

**Revisão de referência** · `3618af07d948`.

## Mapa do código

| Caminho | Papel de leitura | Símbolos selecionados |
| --- | --- | --- |
| [src/main/java/dev/juniordev/flags/FeatureFlagsApplication.java](../src/main/java/dev/juniordev/flags/FeatureFlagsApplication.java) | Implementação | `FeatureFlagsApplication`, `main` |
| [src/main/java/dev/juniordev/flags/FlagAuditLog.java](../src/main/java/dev/juniordev/flags/FlagAuditLog.java) | Implementação | `FlagAuditLog`, `Event`, `Page` |
| [src/main/java/dev/juniordev/flags/FlagController.java](../src/main/java/dev/juniordev/flags/FlagController.java) | Implementação | `FlagController`, `Configuration`, `validateName`, `requireAdminToken`, `FlagValue`, `UpdateFlag`, `UpdateRollout`, `RolloutValue`, `BatchEvaluationRequest` |
| [src/main/java/dev/juniordev/flags/RolloutPolicy.java](../src/main/java/dev/juniordev/flags/RolloutPolicy.java) | Implementação | `RolloutPolicy`, `includes` |

## Configuração e referências

Ambiente e dependências: [pom.xml](../pom.xml).

Referências existentes: [docs/GUIA_DE_VALIDACAO.md](GUIA_DE_VALIDACAO.md).

## Roteiro de estudo e desenvolvimento

1. Comece pelo fluxo descrito acima e localize seus pontos de entrada no mapa. Acompanhe uma entrada válida até a transformação ou a resposta.
2. Abra um teste relacionado ao fluxo e descreva qual regra ele protege. Compare o tratamento esperado para entradas válidas, inválidas e nos limites.
3. Ao adicionar uma regra, determine qual módulo controla o dado e cubra o caso nesse nível. Em seguida, confira o efeito no comando, na API ou na interface de entrada.

**Pergunta de entrevista**

Como garantir que o mesmo identificador receba uma decisão consistente após novas consultas?

## Testes versionados

Arquivos para começar a leitura dos cenários de teste: [src/test/java/dev/juniordev/flags/BatchEvaluationTest.java](../src/test/java/dev/juniordev/flags/BatchEvaluationTest.java), [src/test/java/dev/juniordev/flags/FlagAuditControllerTest.java](../src/test/java/dev/juniordev/flags/FlagAuditControllerTest.java), [src/test/java/dev/juniordev/flags/FlagAuditLogTest.java](../src/test/java/dev/juniordev/flags/FlagAuditLogTest.java), [src/test/java/dev/juniordev/flags/FlagControllerTest.java](../src/test/java/dev/juniordev/flags/FlagControllerTest.java), [src/test/java/dev/juniordev/flags/MatrixEvaluationTest.java](../src/test/java/dev/juniordev/flags/MatrixEvaluationTest.java), [src/test/java/dev/juniordev/flags/RolloutControllerTest.java](../src/test/java/dev/juniordev/flags/RolloutControllerTest.java), [src/test/java/dev/juniordev/flags/SnapshotControllerTest.java](../src/test/java/dev/juniordev/flags/SnapshotControllerTest.java).

Os comandos e versões de runtime usados no CI ficam em [.github/workflows/ci.yml](../.github/workflows/ci.yml).

[Voltar ao README](../README.md).
